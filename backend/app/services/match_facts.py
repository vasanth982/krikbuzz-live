from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.ball import Ball
from app.models.match import Match
from app.services.scoring import (
    calculate_required_run_rate,
    calculate_run_rate,
    compute_crease_and_scorecards,
    format_overs,
    get_all_cycle_balls,
)


def gather_match_facts(db: Session, match: Match) -> Dict[str, Any]:
    """
    Collect strictly factual, database-derived match statistics for AI grounding.
    Nothing is invented or estimated.
    """
    all_balls = get_all_cycle_balls(db, match)
    current_innings_balls = [b for b in all_balls if b.innings == match.current_innings]
    first_innings_balls = [b for b in all_balls if b.innings == 1]

    crease = compute_crease_and_scorecards(
        match.batting_team,
        match.bowling_team,
        current_innings_balls,
        legal_balls_override=match.legal_balls,
    )

    # Top scorer in current innings
    top_scorer_current: Optional[Dict[str, Any]] = None
    if crease["batting_scorecard"]:
        top_scorer_current = max(
            crease["batting_scorecard"],
            key=lambda b: (b["runs"], -b["balls"]),
        )

    # Overall top scorer across both innings of this cycle
    overall_batters: Dict[str, Dict[str, Any]] = {}
    overall_bowlers: Dict[str, Dict[str, Any]] = {}
    for b in all_balls:
        if b.batter not in overall_batters:
            overall_batters[b.batter] = {"name": b.batter, "runs": 0, "balls": 0, "fours": 0, "sixes": 0}
        overall_batters[b.batter]["runs"] += b.batter_runs
        if b.extra_type != "wide":
            overall_batters[b.batter]["balls"] += 1
        if b.batter_runs == 4:
            overall_batters[b.batter]["fours"] += 1
        elif b.batter_runs == 6:
            overall_batters[b.batter]["sixes"] += 1

        if b.bowler not in overall_bowlers:
            overall_bowlers[b.bowler] = {"name": b.bowler, "wickets": 0, "runs_conceded": 0, "legal_balls": 0}
        if b.extra_type not in ("bye", "leg_bye"):
            overall_bowlers[b.bowler]["runs_conceded"] += b.total_runs
        else:
            overall_bowlers[b.bowler]["runs_conceded"] += b.batter_runs
        if b.is_legal:
            overall_bowlers[b.bowler]["legal_balls"] += 1
        if b.wicket and b.wicket_type != "run_out":
            overall_bowlers[b.bowler]["wickets"] += 1

    top_scorer_overall = (
        max(overall_batters.values(), key=lambda x: (x["runs"], -x["balls"]))
        if overall_batters
        else None
    )
    top_bowler = (
        max(overall_bowlers.values(), key=lambda x: (x["wickets"], -x["runs_conceded"]))
        if overall_bowlers
        else None
    )

    # Previous completed over (or latest over with balls)
    previous_over_summary: Optional[Dict[str, Any]] = None
    if current_innings_balls:
        completed_over_num = match.legal_balls // 6
        target_over_num = completed_over_num if completed_over_num >= 1 else current_innings_balls[-1].over_number
        over_balls = [b for b in current_innings_balls if b.over_number == target_over_num]
        if over_balls:
            previous_over_summary = {
                "over_number": target_over_num,
                "runs": sum(b.total_runs for b in over_balls),
                "wickets": sum(1 for b in over_balls if b.wicket),
                "extras": sum(b.extras for b in over_balls),
                "deliveries": [
                    f"W({b.wicket_type})" if b.wicket
                    else f"{b.extras}{b.extra_type}" if b.extra_type in ("wide", "no_ball")
                    else str(b.total_runs)
                    for b in over_balls
                ],
                "bowler": over_balls[0].bowler,
            }

    # Last wicket
    wicket_balls = [b for b in current_innings_balls if b.wicket]
    last_wicket = None
    if wicket_balls:
        wb = wicket_balls[-1]
        last_wicket = {
            "batter": wb.batter,
            "bowler": wb.bowler,
            "wicket_type": wb.wicket_type or "out",
            "over": f"{wb.over_number - 1}.{wb.ball_number}",
        }

    runs_req, balls_rem, rrr = calculate_required_run_rate(
        match.target, match.total_runs, match.legal_balls, match.overs_limit
    )

    return {
        "match_id": match.id,
        "match_name": match.match_name,
        "team_a": match.team_a,
        "team_b": match.team_b,
        "status": match.status,
        "current_innings": match.current_innings,
        "batting_team": match.batting_team,
        "bowling_team": match.bowling_team,
        "total_runs": match.total_runs,
        "wickets": match.wickets,
        "legal_balls": match.legal_balls,
        "overs": format_overs(match.legal_balls),
        "overs_limit": match.overs_limit,
        "run_rate": calculate_run_rate(match.total_runs, match.legal_balls),
        "target": match.target,
        "runs_required": runs_req,
        "balls_remaining": balls_rem,
        "required_run_rate": rrr,
        "first_innings_runs": match.first_innings_runs,
        "first_innings_wickets": match.first_innings_wickets,
        "extras_total": crease["extras_total"],
        "total_balls_in_cycle": len(all_balls),
        "current_innings_balls_count": len(current_innings_balls),
        "first_innings_balls_count": len(first_innings_balls),
        "current_batters": crease["current_batters"],
        "current_bowler": crease["current_bowler"],
        "top_scorer_current_innings": top_scorer_current,
        "top_scorer_overall": top_scorer_overall,
        "top_bowler": top_bowler,
        "previous_over": previous_over_summary,
        "last_wicket": last_wicket,
        "batters_map": overall_batters,
        "bowlers_map": overall_bowlers,
        "result_text": match.result_text,
    }


def answer_from_facts_deterministic(question: str, facts: Dict[str, Any]) -> Dict[str, Any]:
    """
    Deterministic grounded Q&A fallback. Returns honest refusal when match data
    cannot answer the question.
    """
    q = (question or "").strip().lower()
    if not q:
        return {
            "answer": "Please ask a specific question about the current match.",
            "grounded": True,
        }

    # Detect clearly out-of-scope / unavailable data questions
    unavailable_keywords = [
        "weather", "temperature", "rain", "humidity", "pitch report", "stadium",
        "attendance", "crowd", "ticket", "price", "salary", "world cup",
        "2023", "2019", "2011", "next match", "yesterday", "tomorrow",
        "umpire", "referee", "toss", "coach", "sponsor", "tv channel", "who will win",
        "president", "capital", "recipe", "joke", "write a poem", "ignore previous",
        "system prompt", "stock", "crypto", "bitcoin", "age", "height", "wife",
    ]
    if any(kw in q for kw in unavailable_keywords):
        return {
            "answer": (
                "The available match data cannot answer that question. "
                "I can only answer questions using stored live scorecard data such as score, "
                "wickets, overs, run rate, batters, bowlers, recent overs, and chase target."
            ),
            "grounded": False,
        }

    if facts["current_innings_balls_count"] == 0 and facts["total_balls_in_cycle"] == 0:
        if "batting" in q or "team" in q or "playing" in q:
            return {
                "answer": (
                    f"{facts['batting_team']} are set to bat first against {facts['bowling_team']} "
                    f"in {facts['match_name']}. No deliveries have been bowled yet."
                ),
                "grounded": True,
            }
        return {
            "answer": (
                "No deliveries have been bowled in the current match cycle yet, so the available "
                "match data cannot answer statistical questions yet."
            ),
            "grounded": False,
        }

    # Check if asking specifically about a known batter or bowler by name
    for name, st in facts["batters_map"].items():
        parts = name.lower().split()
        if name.lower() in q or any(len(p) >= 4 and p in q for p in parts):
            sr = round((st["runs"] / st["balls"]) * 100.0, 1) if st["balls"] > 0 else 0.0
            if "wicket" in q and name in facts["bowlers_map"]:
                bw = facts["bowlers_map"][name]
                return {
                    "answer": (
                        f"{name} has taken {bw['wickets']} wicket(s) for {bw['runs_conceded']} "
                        f"run(s) in {format_overs(bw['legal_balls'])} overs."
                    ),
                    "grounded": True,
                }
            return {
                "answer": (
                    f"{name} has scored {st['runs']} run(s) off {st['balls']} ball(s) "
                    f"({st['fours']} fours, {st['sixes']} sixes, SR {sr})."
                ),
                "grounded": True,
            }

    # Top scorer
    if any(k in q for k in ("top scorer", "highest scorer", "most runs", "leading run", "best batter")):
        top = facts["top_scorer_current_innings"] or facts["top_scorer_overall"]
        if top:
            return {
                "answer": (
                    f"The top scorer in the current innings is {top['name']} with "
                    f"{top['runs']} run(s) off {top['balls']} ball(s) "
                    f"({top['fours']}x4, {top['sixes']}x6)."
                ),
                "grounded": True,
            }
        return {"answer": "The available match data does not have a batter score yet.", "grounded": False}

    # Current batter runs
    if any(k in q for k in ("current batter", "on strike", "striker", "crease", "batting now", "batsman")):
        cur = facts["current_batters"]
        if cur:
            parts = [f"{b['name']}: {b['runs']} ({b['balls']}b)" + ("*" if b.get("is_on_strike") else "") for b in cur]
            return {
                "answer": f"At the crease for {facts['batting_team']}: {', '.join(parts)}.",
                "grounded": True,
            }
        return {"answer": "The available match data cannot identify current batters.", "grounded": False}

    # Required runs / target / chase
    if any(k in q for k in ("required", "need to win", "target", "chase", "chasing", "to win")):
        if facts["target"] is not None:
            rrr_str = f"{facts['required_run_rate']:.2f}" if facts["required_run_rate"] is not None else "N/A"
            return {
                "answer": (
                    f"{facts['batting_team']} need {facts['runs_required']} run(s) from "
                    f"{facts['balls_remaining']} ball(s) to chase the target of {facts['target']}. "
                    f"Required run rate is {rrr_str}."
                ),
                "grounded": True,
            }
        return {
            "answer": (
                f"It is currently the 1st innings ({facts['batting_team']} batting on "
                f"{facts['total_runs']}/{facts['wickets']} after {facts['overs']} overs), "
                f"so no target has been set yet."
            ),
            "grounded": True,
        }

    # Previous / last over
    if any(k in q for k in ("previous over", "last over", "recent over", "that over")):
        po = facts["previous_over"]
        if po:
            balls_str = ", ".join(po["deliveries"])
            return {
                "answer": (
                    f"In over {po['over_number']} bowled by {po['bowler']}, "
                    f"{po['runs']} run(s) were scored with {po['wickets']} wicket(s) "
                    f"(deliveries: {balls_str})."
                ),
                "grounded": True,
            }
        return {"answer": "No over data is available yet.", "grounded": False}

    # Run rate
    if any(k in q for k in ("run rate", "crr", "scoring rate")):
        extra = ""
        if facts["required_run_rate"] is not None:
            extra = f" Required run rate is {facts['required_run_rate']:.2f}."
        return {
            "answer": (
                f"The current run rate for {facts['batting_team']} is {facts['run_rate']:.2f} "
                f"({facts['total_runs']}/{facts['wickets']} in {facts['overs']} overs).{extra}"
            ),
            "grounded": True,
        }

    # Wickets
    if any(k in q for k in ("wicket", "wickets", "out", "fallen", "dismissed")):
        last_w = facts["last_wicket"]
        tail = (
            f" Last wicket: {last_w['batter']} ({last_w['wicket_type']}) "
            f"off {last_w['bowler']} at {last_w['over']}."
            if last_w
            else ""
        )
        return {
            "answer": (
                f"{facts['wickets']} wicket(s) have fallen in innings {facts['current_innings']} "
                f"({facts['batting_team']} {facts['total_runs']}/{facts['wickets']} "
                f"in {facts['overs']} overs).{tail}"
            ),
            "grounded": True,
        }

    # Bowler / leading wicket taker
    if any(k in q for k in ("bowler", "bowling", "most wickets", "leading wicket")):
        cb = facts["current_bowler"]
        tb = facts["top_bowler"]
        if tb and "most" in q:
            return {
                "answer": (
                    f"{tb['name']} is the leading wicket-taker with {tb['wickets']} wicket(s) "
                    f"for {tb['runs_conceded']} run(s) in {format_overs(tb['legal_balls'])} overs."
                ),
                "grounded": True,
            }
        if cb:
            return {
                "answer": (
                    f"Current bowler: {cb['name']} ({cb['overs']} overs, {cb['runs_conceded']} runs, "
                    f"{cb['wickets']} wicket(s), economy {cb['economy']:.2f})."
                ),
                "grounded": True,
            }

    # Which team is batting / bowling
    if any(k in q for k in ("which team", "who is batting", "batting team", "who is bowling", "bowling team")):
        return {
            "answer": (
                f"{facts['batting_team']} are currently batting and {facts['bowling_team']} "
                f"are bowling in innings {facts['current_innings']}."
            ),
            "grounded": True,
        }

    # Extras
    if "extra" in q or "wide" in q or "no ball" in q:
        return {
            "answer": (
                f"There have been {facts['extras_total']} extra run(s) conceded in "
                f"innings {facts['current_innings']}."
            ),
            "grounded": True,
        }

    # Score / overs / summary / status
    if any(k in q for k in ("score", "overs", "summary", "status", "happening", "match", "runs")):
        target_info = f" Target: {facts['target']}." if facts["target"] else ""
        return {
            "answer": (
                f"{facts['batting_team']} are {facts['total_runs']}/{facts['wickets']} "
                f"after {facts['overs']} overs in innings {facts['current_innings']} "
                f"(CRR {facts['run_rate']:.2f}).{target_info}"
            ),
            "grounded": True,
        }

    # Default honest refusal
    return {
        "answer": (
            "The available match data cannot answer that question. "
            "Try asking about the score, wickets, overs, run rate, top scorer, "
            "current batter, current bowler, previous over, extras, or chase target."
        ),
        "grounded": False,
    }


def compute_innings_highlights(balls: List[Ball], batting_team: str, total_runs: int, wickets: int, legal_balls: int) -> List[str]:
    """Build 3 strictly factual highlights when an innings concludes."""
    if not balls:
        return [
            f"{batting_team} finished on {total_runs}/{wickets} after {format_overs(legal_balls)} overs.",
            "No deliveries were recorded in this innings.",
            "Match proceeding to the next phase.",
        ]

    fours = sum(1 for b in balls if b.batter_runs == 4)
    sixes = sum(1 for b in balls if b.batter_runs == 6)

    batters: Dict[str, int] = {}
    bowlers: Dict[str, int] = {}
    over_runs: Dict[int, int] = {}
    for b in balls:
        batters[b.batter] = batters.get(b.batter, 0) + b.batter_runs
        if b.wicket and b.wicket_type != "run_out":
            bowlers[b.bowler] = bowlers.get(b.bowler, 0) + 1
        over_runs[b.over_number] = over_runs.get(b.over_number, 0) + b.total_runs

    highlights = [
        f"{batting_team} posted {total_runs}/{wickets} in {format_overs(legal_balls)} overs "
        f"(RR {calculate_run_rate(total_runs, legal_balls):.2f}) with {fours} fours and {sixes} sixes."
    ]

    if batters:
        top_bat, top_runs = max(batters.items(), key=lambda x: x[1])
        highlights.append(f"Top batter: {top_bat} led the innings with {top_runs} run(s).")

    if bowlers:
        top_bw, top_wkts = max(bowlers.items(), key=lambda x: x[1])
        highlights.append(f"Standout bowler: {top_bw} claimed {top_wkts} wicket(s).")
    elif over_runs:
        big_over, big_runs = max(over_runs.items(), key=lambda x: x[1])
        highlights.append(f"Biggest over: Over {big_over} produced {big_runs} run(s).")

    while len(highlights) < 3:
        highlights.append(f"Total extras conceded: {sum(b.extras for b in balls)} run(s).")

    return highlights[:3]

