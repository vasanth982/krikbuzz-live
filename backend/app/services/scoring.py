from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.ball import Ball
from app.models.innings_summary import InningsSummary
from app.models.match import Match
from app.services.teams import get_bowlers, get_squad, get_team_short


def format_overs(legal_balls: int) -> str:
    """Format integer legal balls as cricket overs string (e.g. 34 -> '5.4')."""
    if legal_balls < 0:
        legal_balls = 0
    return f"{legal_balls // 6}.{legal_balls % 6}"


def calculate_run_rate(total_runs: int, legal_balls: int) -> float:
    """Run rate = total_runs / (legal_balls / 6)."""
    if legal_balls <= 0:
        return 0.0
    return round(total_runs / (legal_balls / 6.0), 2)


def calculate_required_run_rate(
    target: Optional[int],
    total_runs: int,
    legal_balls: int,
    overs_limit: int,
) -> Tuple[Optional[int], Optional[int], Optional[float]]:
    if target is None:
        return None, None, None
    runs_required = max(0, target - total_runs)
    balls_remaining = max(0, overs_limit * 6 - legal_balls)
    if runs_required == 0:
        return 0, balls_remaining, 0.0
    if balls_remaining == 0:
        return runs_required, 0, None
    rrr = round(runs_required / (balls_remaining / 6.0), 2)
    return runs_required, balls_remaining, rrr


def get_next_seq(db: Session, match_id: str) -> int:
    max_seq = (
        db.query(func.max(Ball.seq))
        .filter(Ball.match_id == match_id)
        .scalar()
    )
    return int(max_seq or 0) + 1


def get_current_innings_balls(db: Session, match: Match) -> List[Ball]:
    return (
        db.query(Ball)
        .filter(
            Ball.match_id == match.id,
            Ball.match_cycle == match.match_cycle,
            Ball.innings == match.current_innings,
        )
        .order_by(Ball.seq.asc())
        .all()
    )


def get_all_cycle_balls(db: Session, match: Match, innings: Optional[int] = None) -> List[Ball]:
    query = db.query(Ball).filter(
        Ball.match_id == match.id,
        Ball.match_cycle == match.match_cycle,
    )
    if innings is not None:
        query = query.filter(Ball.innings == innings)
    return query.order_by(Ball.seq.asc()).all()


def compute_crease_and_scorecards(
    batting_team: str,
    bowling_team: str,
    innings_balls: List[Ball],
    legal_balls_override: Optional[int] = None,
) -> Dict[str, Any]:
    """Deterministically reconstruct batters, bowler, strike, and scorecards from stored balls."""
    squad = get_squad(batting_team)
    bowlers = get_bowlers(bowling_team)

    striker = squad[0]
    non_striker = squad[1]
    next_batter_idx = 2

    batter_stats: Dict[str, Dict[str, Any]] = {}
    bowler_stats: Dict[str, Dict[str, Any]] = {}
    extras_total = 0

    def ensure_batter(name: str) -> Dict[str, Any]:
        if name not in batter_stats:
            batter_stats[name] = {
                "name": name,
                "runs": 0,
                "balls": 0,
                "fours": 0,
                "sixes": 0,
                "strike_rate": 0.0,
                "is_out": False,
                "is_on_strike": False,
            }
        return batter_stats[name]

    def ensure_bowler(name: str) -> Dict[str, Any]:
        if name not in bowler_stats:
            bowler_stats[name] = {
                "name": name,
                "legal_balls": 0,
                "overs": "0.0",
                "runs_conceded": 0,
                "wickets": 0,
                "economy": 0.0,
                "is_current": False,
            }
        return bowler_stats[name]

    ensure_batter(striker)
    ensure_batter(non_striker)

    legal_count = 0
    for b in innings_balls:
        st = ensure_batter(b.batter)
        bw = ensure_bowler(b.bowler)

        if b.batter != striker and b.batter != non_striker:
            striker = b.batter

        # Balls faced: wides do not count as ball faced; no-balls/legal balls do
        if b.extra_type != "wide":
            st["balls"] += 1
        st["runs"] += b.batter_runs
        if b.batter_runs == 4:
            st["fours"] += 1
        elif b.batter_runs == 6:
            st["sixes"] += 1

        extras_total += b.extras

        # Bowler conceded runs: byes and leg-byes are not charged to bowler
        if b.extra_type in ("bye", "leg_bye"):
            bowler_runs = b.batter_runs
        else:
            bowler_runs = b.total_runs
        bw["runs_conceded"] += bowler_runs

        if b.is_legal:
            bw["legal_balls"] += 1
            legal_count += 1

        if b.wicket:
            st["is_out"] = True
            if b.wicket_type != "run_out":
                bw["wickets"] += 1
            if next_batter_idx < len(squad):
                striker = squad[next_batter_idx]
                next_batter_idx += 1
                ensure_batter(striker)
            else:
                striker = ""

        # Rotate strike on odd running runs (batter_runs, bye/leg_bye, or extra runs run on a wide)
        if b.extra_type in ("bye", "leg_bye"):
            running_runs = b.batter_runs + b.extras
        elif b.extra_type == "wide":
            running_runs = max(0, b.extras - 1)
        else:
            running_runs = b.batter_runs
        if not b.wicket and running_runs % 2 == 1:
            striker, non_striker = non_striker, striker

        # End of over strike swap
        if b.is_legal and legal_count % 6 == 0:
            striker, non_striker = non_striker, striker

    effective_legal = legal_balls_override if legal_balls_override is not None else legal_count
    current_over_index = effective_legal // 6
    current_bowler_name = bowlers[current_over_index % len(bowlers)]
    ensure_bowler(current_bowler_name)

    for name, s in batter_stats.items():
        s["strike_rate"] = round((s["runs"] / s["balls"]) * 100.0, 1) if s["balls"] > 0 else 0.0
        s["is_on_strike"] = name == striker and not s["is_out"]

    for name, bw in bowler_stats.items():
        bw["overs"] = format_overs(bw["legal_balls"])
        bw["economy"] = calculate_run_rate(bw["runs_conceded"], bw["legal_balls"])
        bw["is_current"] = name == current_bowler_name

    current_batters = []
    for candidate in (striker, non_striker):
        if candidate and candidate in batter_stats and not batter_stats[candidate]["is_out"]:
            current_batters.append(batter_stats[candidate])

    return {
        "striker": striker or squad[0],
        "non_striker": non_striker or squad[1],
        "current_bowler_name": current_bowler_name,
        "current_batters": current_batters,
        "current_bowler": bowler_stats[current_bowler_name],
        "batting_scorecard": list(batter_stats.values()),
        "bowling_scorecard": list(bowler_stats.values()),
        "extras_total": extras_total,
        "legal_count": legal_count,
    }


def ball_to_dict(ball: Ball) -> Dict[str, Any]:
    return {
        "id": ball.id,
        "match_id": ball.match_id,
        "match_cycle": ball.match_cycle,
        "seq": ball.seq,
        "innings": ball.innings,
        "over_number": ball.over_number,
        "ball_number": ball.ball_number,
        "batter": ball.batter,
        "bowler": ball.bowler,
        "batter_runs": ball.batter_runs,
        "extras": ball.extras,
        "total_runs": ball.total_runs,
        "extra_type": ball.extra_type,
        "is_legal": ball.is_legal,
        "wicket": ball.wicket,
        "wicket_type": ball.wicket_type,
        "commentary": ball.commentary,
        "commentary_source": ball.commentary_source,
        "created_at": ball.created_at.isoformat() if ball.created_at else None,
    }


def get_open_over_for_prediction(db: Session, match: Match) -> int:
    """
    Returns the lowest 1-indexed over number in the current innings that has NOT started yet.
    Once any delivery (including wide/no-ball) is recorded for over k, over k is locked.
    """
    completed_overs = match.legal_balls // 6
    candidate = completed_overs + 1
    existing_in_candidate = (
        db.query(Ball.id)
        .filter(
            Ball.match_id == match.id,
            Ball.match_cycle == match.match_cycle,
            Ball.innings == match.current_innings,
            Ball.over_number == candidate,
        )
        .first()
    )
    if existing_in_candidate:
        return candidate + 1
    return candidate


def is_over_started(db: Session, match: Match, innings: int, over_number: int) -> bool:
    if innings < match.current_innings:
        return True
    if innings > match.current_innings:
        return False
    if match.legal_balls >= over_number * 6:
        return True
    if match.legal_balls > (over_number - 1) * 6:
        return True
    # Check if an extra ball has already started this over
    exists = (
        db.query(Ball.id)
        .filter(
            Ball.match_id == match.id,
            Ball.match_cycle == match.match_cycle,
            Ball.innings == innings,
            Ball.over_number == over_number,
        )
        .first()
    )
    return exists is not None


def serialize_match_state(
    db: Session,
    match: Match,
    simulator_running: bool = False,
    simulator_paused: bool = False,
) -> Dict[str, Any]:
    innings_balls = get_current_innings_balls(db, match)
    crease = compute_crease_and_scorecards(
        match.batting_team,
        match.bowling_team,
        innings_balls,
        legal_balls_override=match.legal_balls,
    )

    last_seq = (
        db.query(func.max(Ball.seq))
        .filter(Ball.match_id == match.id)
        .scalar()
        or 0
    )

    last_six_balls = innings_balls[-6:] if innings_balls else []

    recent_events: List[Dict[str, Any]] = []
    for b in reversed(innings_balls[-30:]):
        if b.wicket:
            recent_events.append({
                "seq": b.seq,
                "over": f"{b.over_number - 1}.{b.ball_number}",
                "kind": "wicket",
                "label": f"WICKET! {b.batter} ({b.wicket_type or 'out'})",
                "batter": b.batter,
                "bowler": b.bowler,
            })
        elif b.batter_runs == 6:
            recent_events.append({
                "seq": b.seq,
                "over": f"{b.over_number - 1}.{b.ball_number}",
                "kind": "six",
                "label": f"SIX! {b.batter} launches {b.bowler}",
                "batter": b.batter,
                "bowler": b.bowler,
            })
        elif b.batter_runs == 4:
            recent_events.append({
                "seq": b.seq,
                "over": f"{b.over_number - 1}.{b.ball_number}",
                "kind": "four",
                "label": f"FOUR! {b.batter} finds the boundary",
                "batter": b.batter,
                "bowler": b.bowler,
            })
        if len(recent_events) >= 8:
            break

    runs_req, balls_rem, rrr = calculate_required_run_rate(
        match.target,
        match.total_runs,
        match.legal_balls,
        match.overs_limit,
    )

    import json
    summaries = (
        db.query(InningsSummary)
        .filter(
            InningsSummary.match_id == match.id,
            InningsSummary.match_cycle == match.match_cycle,
        )
        .order_by(InningsSummary.innings.asc())
        .all()
    )
    summary_list = []
    for s in summaries:
        try:
            highlights = json.loads(s.highlights_json)
        except Exception:
            highlights = []
        summary_list.append({
            "innings": s.innings,
            "match_cycle": s.match_cycle,
            "highlights": highlights,
            "provider": s.provider,
        })

    return {
        "id": match.id,
        "match_name": match.match_name,
        "team_a": match.team_a,
        "team_b": match.team_b,
        "team_a_short": get_team_short(match.team_a),
        "team_b_short": get_team_short(match.team_b),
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
        "first_innings_overs": (
            format_overs(match.first_innings_legal_balls)
            if match.first_innings_legal_balls is not None
            else None
        ),
        "result_text": match.result_text,
        "match_cycle": match.match_cycle,
        "last_seq": int(last_seq),
        "open_over_for_prediction": get_open_over_for_prediction(db, match),
        "simulator_running": simulator_running,
        "simulator_paused": simulator_paused,
        "current_batters": crease["current_batters"],
        "current_bowler": crease["current_bowler"],
        "last_six": [ball_to_dict(b) for b in last_six_balls],
        "recent_events": recent_events,
        "batting_scorecard": crease["batting_scorecard"],
        "bowling_scorecard": crease["bowling_scorecard"],
        "innings_summaries": summary_list,
        "extras_total": crease["extras_total"],
        "updated_at": match.updated_at.isoformat() if match.updated_at else None,
    }


def apply_delivery_to_match(
    db: Session,
    match: Match,
    batter: str,
    bowler: str,
    batter_runs: int,
    extras: int,
    extra_type: Optional[str],
    is_legal: bool,
    wicket: bool,
    wicket_type: Optional[str],
    commentary: str,
    commentary_source: str = "fallback",
) -> Ball:
    """
    Persist a single cricket delivery with strictly increasing seq and update match totals atomically.
    Enforces cricket scoring rules:
      - Only legal balls advance legal_balls / overs.
      - Wides and no-balls do not count as legal deliveries.
      - Total runs = batter_runs + extras.
      - Wickets increment by 1 when wicket=True (capped at 10).
    """
    if extra_type in ("wide", "no_ball"):
        is_legal = False

    total_runs = batter_runs + extras
    over_number = (match.legal_balls // 6) + 1
    current_ball_in_over = match.legal_balls % 6
    ball_number = current_ball_in_over + 1 if is_legal else current_ball_in_over

    next_seq = get_next_seq(db, match.id)

    ball = Ball(
        match_id=match.id,
        match_cycle=match.match_cycle,
        seq=next_seq,
        innings=match.current_innings,
        over_number=over_number,
        ball_number=ball_number,
        batter=batter,
        bowler=bowler,
        batter_runs=batter_runs,
        extras=extras,
        total_runs=total_runs,
        extra_type=extra_type,
        is_legal=is_legal,
        wicket=wicket,
        wicket_type=wicket_type if wicket else None,
        commentary=commentary,
        commentary_source=commentary_source,
    )
    db.add(ball)

    match.total_runs += total_runs
    if is_legal:
        match.legal_balls += 1
    if wicket and match.wickets < 10:
        match.wickets += 1

    db.flush()
    return ball

