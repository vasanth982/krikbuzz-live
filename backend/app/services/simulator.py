import asyncio
import json
import logging
import random
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database import db_session
from app.models.ball import Ball
from app.models.innings_summary import InningsSummary
from app.models.match import Match
from app.services.ai_service import (
    build_fallback_commentary,
    generate_ball_commentary,
    generate_innings_highlights,
)
from app.services.match_facts import compute_innings_highlights
from app.services.prediction_service import score_completed_over
from app.services.scoring import (
    apply_delivery_to_match,
    ball_to_dict,
    compute_crease_and_scorecards,
    format_overs,
    get_current_innings_balls,
    serialize_match_state,
)
from app.websocket.manager import ws_manager

logger = logging.getLogger(__name__)

DEFAULT_TEAM_A = "Mumbai Mavericks"
DEFAULT_TEAM_B = "Bangalore Blazers"

# Realistic T20 outcome weights:
# (outcome_key, weight)
_OUTCOME_WEIGHTS = [
    ("dot", 29),
    ("single", 30),
    ("two", 11),
    ("three", 2),
    ("four", 11),
    ("six", 5),
    ("wide", 4),
    ("no_ball", 2),
    ("bye", 1),
    ("leg_bye", 1.5),
    ("wicket", 4.5),
]
_WICKET_TYPES = ["bowled", "caught", "lbw", "stumped", "run_out"]
_WICKET_WEIGHTS = [24, 48, 16, 5, 7]


def ensure_demo_match(db: Session) -> Match:
    settings = get_settings()
    match_id = settings.demo_match_id
    match = db.query(Match).filter(Match.id == match_id).first()
    if match is None:
        match = Match(
            id=match_id,
            match_name="Krikbuzz Premier League — Live Demo T20",
            team_a=DEFAULT_TEAM_A,
            team_b=DEFAULT_TEAM_B,
            status="live",
            current_innings=1,
            batting_team=DEFAULT_TEAM_A,
            bowling_team=DEFAULT_TEAM_B,
            total_runs=0,
            wickets=0,
            legal_balls=0,
            overs_limit=settings.demo_overs_limit,
            target=None,
            match_cycle=1,
        )
        db.add(match)
        db.commit()
        db.refresh(match)
    return match


def _pick_delivery_outcome(rng: random.Random) -> Dict[str, Any]:
    outcomes = [o for o, _ in _OUTCOME_WEIGHTS]
    weights = [w for _, w in _OUTCOME_WEIGHTS]
    choice = rng.choices(outcomes, weights=weights, k=1)[0]

    if choice == "dot":
        return {"batter_runs": 0, "extras": 0, "extra_type": None, "is_legal": True, "wicket": False, "wicket_type": None}
    if choice == "single":
        return {"batter_runs": 1, "extras": 0, "extra_type": None, "is_legal": True, "wicket": False, "wicket_type": None}
    if choice == "two":
        return {"batter_runs": 2, "extras": 0, "extra_type": None, "is_legal": True, "wicket": False, "wicket_type": None}
    if choice == "three":
        return {"batter_runs": 3, "extras": 0, "extra_type": None, "is_legal": True, "wicket": False, "wicket_type": None}
    if choice == "four":
        return {"batter_runs": 4, "extras": 0, "extra_type": None, "is_legal": True, "wicket": False, "wicket_type": None}
    if choice == "six":
        return {"batter_runs": 6, "extras": 0, "extra_type": None, "is_legal": True, "wicket": False, "wicket_type": None}
    if choice == "wide":
        extra_runs = rng.choices([1, 2], weights=[90, 10], k=1)[0]
        return {"batter_runs": 0, "extras": extra_runs, "extra_type": "wide", "is_legal": False, "wicket": False, "wicket_type": None}
    if choice == "no_ball":
        bat_runs = rng.choices([0, 1, 2, 4, 6], weights=[40, 25, 10, 15, 10], k=1)[0]
        return {"batter_runs": bat_runs, "extras": 1, "extra_type": "no_ball", "is_legal": False, "wicket": False, "wicket_type": None}
    if choice == "bye":
        extra_runs = rng.choices([1, 2, 4], weights=[70, 20, 10], k=1)[0]
        return {"batter_runs": 0, "extras": extra_runs, "extra_type": "bye", "is_legal": True, "wicket": False, "wicket_type": None}
    if choice == "leg_bye":
        extra_runs = rng.choices([1, 2], weights=[80, 20], k=1)[0]
        return {"batter_runs": 0, "extras": extra_runs, "extra_type": "leg_bye", "is_legal": True, "wicket": False, "wicket_type": None}

    w_type = rng.choices(_WICKET_TYPES, weights=_WICKET_WEIGHTS, k=1)[0]
    return {"batter_runs": 0, "extras": 0, "extra_type": None, "is_legal": True, "wicket": True, "wicket_type": w_type}


class MatchSimulator:
    """
    Single reliable background simulator for the demo match.
    Prevents duplicate background tasks, persists every delivery before broadcasting,
    and runs AI commentary asynchronously so live WebSocket delivery is never blocked.
    """

    def __init__(self) -> None:
        self._task: Optional[asyncio.Task] = None
        self._step_lock = asyncio.Lock()
        self._paused = False
        self._running = False
        self._break_ticks = 0
        self._rng = random.Random()
        self._pending_ai_tasks: set[asyncio.Task] = set()

    @property
    def is_running(self) -> bool:
        return self._running and self._task is not None and not self._task.done()

    @property
    def is_paused(self) -> bool:
        return self._paused

    async def start(self) -> None:
        if self.is_running:
            return
        self._running = True
        self._paused = False
        self._task = asyncio.create_task(self._run_loop(), name="krikbuzz-demo-simulator")
        logger.info("Automatic match simulator started.")

    async def stop(self) -> None:
        self._running = False
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        self._task = None
        for t in list(self._pending_ai_tasks):
            t.cancel()
        self._pending_ai_tasks.clear()
        logger.info("Automatic match simulator stopped.")

    def pause(self) -> None:
        self._paused = True

    def resume(self) -> None:
        self._paused = False

    async def _run_loop(self) -> None:
        settings = get_settings()
        interval = max(1.0, float(settings.simulator_interval_seconds))
        while self._running:
            try:
                if not self._paused:
                    await self.step_match(settings.demo_match_id)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.exception("Simulator tick error: %s", exc)
            await asyncio.sleep(interval)

    def _spawn_ai_task(self, coro) -> None:
        task = asyncio.create_task(coro)
        self._pending_ai_tasks.add(task)
        task.add_done_callback(self._pending_ai_tasks.discard)

    async def _enrich_ball_commentary(
        self,
        match_id: str,
        ball_id: int,
        seq: int,
        ball_data: Dict[str, Any],
        score_str: str,
    ) -> None:
        commentary, provider = await generate_ball_commentary(ball_data, score_str)
        if provider != "gemini":
            return
        try:
            with db_session() as db:
                row = db.query(Ball).filter(Ball.id == ball_id).first()
                if row:
                    row.commentary = commentary
                    row.commentary_source = provider
                    db.commit()
            await ws_manager.broadcast(match_id, {
                "type": "commentary_update",
                "seq": seq,
                "commentary": commentary,
                "commentary_source": provider,
            })
        except Exception as exc:
            logger.warning("Failed to persist/broadcast AI commentary: %s", exc)

    async def _enrich_innings_summary(
        self,
        match_id: str,
        match_cycle: int,
        innings: int,
        fallback_highlights: list[str],
        batting_team: str,
        total_runs: int,
        wickets: int,
        overs_str: str,
    ) -> None:
        highlights, provider = await generate_innings_highlights(
            fallback_highlights, batting_team, total_runs, wickets, overs_str
        )
        if provider == "gemini":
            try:
                with db_session() as db:
                    summary = (
                        db.query(InningsSummary)
                        .filter(
                            InningsSummary.match_id == match_id,
                            InningsSummary.match_cycle == match_cycle,
                            InningsSummary.innings == innings,
                        )
                        .first()
                    )
                    if summary:
                        summary.highlights_json = json.dumps(highlights)
                        summary.provider = provider
                        db.commit()
            except Exception as exc:
                logger.warning("Failed updating AI innings summary: %s", exc)
        await ws_manager.broadcast(match_id, {
            "type": "innings_summary",
            "match_id": match_id,
            "innings": innings,
            "highlights": highlights,
            "provider": provider,
        })

    async def reset_cycle(self, match_id: str) -> Dict[str, Any]:
        """Start a fresh match cycle while keeping all historical balls and increasing seq intact."""
        async with self._step_lock:
            with db_session() as db:
                match = db.query(Match).filter(Match.id == match_id).first()
                if match is None:
                    match = ensure_demo_match(db)
                match.match_cycle += 1
                match.current_innings = 1
                match.batting_team = match.team_a
                match.bowling_team = match.team_b
                match.total_runs = 0
                match.wickets = 0
                match.legal_balls = 0
                match.target = None
                match.first_innings_runs = None
                match.first_innings_wickets = None
                match.first_innings_legal_balls = None
                match.result_text = None
                match.status = "live"
                match.updated_at = datetime.now(timezone.utc)
                db.commit()
                db.refresh(match)
                state = serialize_match_state(
                    db, match, simulator_running=self.is_running, simulator_paused=self._paused
                )
            self._break_ticks = 0
            await ws_manager.broadcast(match_id, {"type": "match_state", "match": state})
            return state

    async def step_match(self, match_id: str) -> Optional[Dict[str, Any]]:
        """
        Advance match simulation by one atomic event (either a ball, innings transition, or loop reset).
        Saves to DB strictly before broadcasting over WebSockets.
        """
        async with self._step_lock:
            ball_event: Optional[Dict[str, Any]] = None
            wicket_event: Optional[Dict[str, Any]] = None
            leaderboard_event: Optional[Dict[str, Any]] = None
            summary_payload: Optional[Dict[str, Any]] = None
            ai_commentary_args: Optional[tuple] = None
            state: Optional[Dict[str, Any]] = None

            with db_session() as db:
                match = db.query(Match).filter(Match.id == match_id).first()
                if match is None:
                    match = ensure_demo_match(db)

                # Handle brief pause between innings or between completed match cycles
                if match.status == "innings_break":
                    self._break_ticks += 1
                    if self._break_ticks >= 2:
                        self._break_ticks = 0
                        match.current_innings = 2
                        match.batting_team = match.team_b
                        match.bowling_team = match.team_a
                        match.total_runs = 0
                        match.wickets = 0
                        match.legal_balls = 0
                        match.status = "live"
                        match.updated_at = datetime.now(timezone.utc)
                        db.commit()
                        db.refresh(match)
                    state = serialize_match_state(
                        db, match, simulator_running=self.is_running, simulator_paused=self._paused
                    )
                elif match.status == "completed":
                    self._break_ticks += 1
                    if self._break_ticks >= 3:
                        self._break_ticks = 0
                        match.match_cycle += 1
                        match.current_innings = 1
                        match.batting_team = match.team_a
                        match.bowling_team = match.team_b
                        match.total_runs = 0
                        match.wickets = 0
                        match.legal_balls = 0
                        match.target = None
                        match.first_innings_runs = None
                        match.first_innings_wickets = None
                        match.first_innings_legal_balls = None
                        match.result_text = None
                        match.status = "live"
                        match.updated_at = datetime.now(timezone.utc)
                        db.commit()
                        db.refresh(match)
                    state = serialize_match_state(
                        db, match, simulator_running=self.is_running, simulator_paused=self._paused
                    )
                else:
                    # Normal live delivery
                    innings_balls = get_current_innings_balls(db, match)
                    crease = compute_crease_and_scorecards(
                        match.batting_team,
                        match.bowling_team,
                        innings_balls,
                        legal_balls_override=match.legal_balls,
                    )
                    outcome = _pick_delivery_outcome(self._rng)
                    predicted_runs = match.total_runs + outcome["batter_runs"] + outcome["extras"]
                    predicted_wkts = min(10, match.wickets + (1 if outcome["wicket"] else 0))
                    predicted_legal = match.legal_balls + (1 if outcome["is_legal"] else 0)
                    score_str = f"{predicted_runs}/{predicted_wkts} ({format_overs(predicted_legal)})"

                    over_num_preview = (match.legal_balls // 6) + 1
                    ball_num_preview = (match.legal_balls % 6) + 1 if outcome["is_legal"] else (match.legal_balls % 6)
                    preview_data = {
                        "over_number": over_num_preview,
                        "ball_number": ball_num_preview,
                        "batter": crease["striker"],
                        "bowler": crease["current_bowler_name"],
                        "batter_runs": outcome["batter_runs"],
                        "extras": outcome["extras"],
                        "total_runs": outcome["batter_runs"] + outcome["extras"],
                        "extra_type": outcome["extra_type"],
                        "wicket": outcome["wicket"],
                        "wicket_type": outcome["wicket_type"],
                    }
                    fallback_text = build_fallback_commentary(preview_data, score_str)

                    ball = apply_delivery_to_match(
                        db=db,
                        match=match,
                        batter=crease["striker"],
                        bowler=crease["current_bowler_name"],
                        batter_runs=outcome["batter_runs"],
                        extras=outcome["extras"],
                        extra_type=outcome["extra_type"],
                        is_legal=outcome["is_legal"],
                        wicket=outcome["wicket"],
                        wicket_type=outcome["wicket_type"],
                        commentary=fallback_text,
                        commentary_source="fallback",
                    )

                    # Score predictions when an over completes
                    over_completed = ball.is_legal and match.legal_balls % 6 == 0
                    if over_completed:
                        scored_count = score_completed_over(db, match, ball.innings, ball.over_number)
                        if scored_count > 0:
                            leaderboard_event = {
                                "type": "leaderboard_update",
                                "match_id": match.id,
                                "innings": ball.innings,
                                "over": ball.over_number,
                                "scored_predictions": scored_count,
                            }

                    # Check innings end conditions
                    max_balls = match.overs_limit * 6
                    if match.current_innings == 1 and (match.wickets >= 10 or match.legal_balls >= max_balls):
                        # Save 1st innings highlights
                        all_inn_balls = get_current_innings_balls(db, match)
                        highlights = compute_innings_highlights(
                            all_inn_balls, match.batting_team, match.total_runs, match.wickets, match.legal_balls
                        )
                        existing_summary = (
                            db.query(InningsSummary)
                            .filter(
                                InningsSummary.match_id == match.id,
                                InningsSummary.match_cycle == match.match_cycle,
                                InningsSummary.innings == 1,
                            )
                            .first()
                        )
                        if existing_summary is None:
                            db.add(InningsSummary(
                                match_id=match.id,
                                match_cycle=match.match_cycle,
                                innings=1,
                                highlights_json=json.dumps(highlights),
                                provider="fallback",
                            ))
                        summary_payload = {
                            "match_id": match.id,
                            "match_cycle": match.match_cycle,
                            "innings": 1,
                            "fallback_highlights": highlights,
                            "batting_team": match.batting_team,
                            "total_runs": match.total_runs,
                            "wickets": match.wickets,
                            "overs_str": format_overs(match.legal_balls),
                        }

                        match.first_innings_runs = match.total_runs
                        match.first_innings_wickets = match.wickets
                        match.first_innings_legal_balls = match.legal_balls
                        match.target = match.total_runs + 1
                        match.status = "innings_break"
                        self._break_ticks = 0

                    elif match.current_innings == 2:
                        target_chased = match.target is not None and match.total_runs >= match.target
                        all_out_or_overs = match.wickets >= 10 or match.legal_balls >= max_balls
                        if target_chased or all_out_or_overs:
                            if target_chased:
                                wkts_left = max(0, 10 - match.wickets)
                                match.result_text = f"{match.batting_team} won by {wkts_left} wicket(s)!"
                            elif match.target is not None and match.total_runs == match.target - 1:
                                match.result_text = "Match Tied!"
                            else:
                                runs_short = max(0, (match.target or 0) - 1 - match.total_runs)
                                match.result_text = f"{match.bowling_team} won by {runs_short} run(s)!"

                            all_inn_balls = get_current_innings_balls(db, match)
                            highlights = compute_innings_highlights(
                                all_inn_balls, match.batting_team, match.total_runs, match.wickets, match.legal_balls
                            )
                            existing_summary = (
                                db.query(InningsSummary)
                                .filter(
                                    InningsSummary.match_id == match.id,
                                    InningsSummary.match_cycle == match.match_cycle,
                                    InningsSummary.innings == 2,
                                )
                                .first()
                            )
                            if existing_summary is None:
                                db.add(InningsSummary(
                                    match_id=match.id,
                                    match_cycle=match.match_cycle,
                                    innings=2,
                                    highlights_json=json.dumps(highlights),
                                    provider="fallback",
                                ))
                            summary_payload = {
                                "match_id": match.id,
                                "match_cycle": match.match_cycle,
                                "innings": 2,
                                "fallback_highlights": highlights,
                                "batting_team": match.batting_team,
                                "total_runs": match.total_runs,
                                "wickets": match.wickets,
                                "overs_str": format_overs(match.legal_balls),
                            }
                            match.status = "completed"
                            self._break_ticks = 0

                    match.updated_at = datetime.now(timezone.utc)
                    # Commit BEFORE broadcasting!
                    db.commit()
                    db.refresh(ball)
                    db.refresh(match)

                    b_dict = ball_to_dict(ball)
                    ball_event = {
                        "type": "ball",
                        "seq": ball.seq,
                        "ball": b_dict,
                    }
                    state = serialize_match_state(
                        db, match, simulator_running=self.is_running, simulator_paused=self._paused
                    )
                    if ball.wicket:
                        wicket_event = {
                            "type": "wicket",
                            "seq": ball.seq,
                            "ball": b_dict,
                            "score": f"{match.total_runs}/{match.wickets}",
                            "overs": format_overs(match.legal_balls),
                        }
                    ai_commentary_args = (match.id, ball.id, ball.seq, preview_data, score_str)

            # Broadcast strictly AFTER commit, without waiting for AI!
            if ball_event:
                await ws_manager.broadcast(match_id, ball_event)
            if state:
                await ws_manager.broadcast(match_id, {"type": "match_state", "match": state})
            if wicket_event:
                await ws_manager.broadcast(match_id, wicket_event)
            if leaderboard_event:
                await ws_manager.broadcast(match_id, leaderboard_event)

            # Fire-and-forget async AI commentary and innings summary enrichment
            if ai_commentary_args:
                settings = get_settings()
                if settings.is_gemini_configured:
                    self._spawn_ai_task(self._enrich_ball_commentary(*ai_commentary_args))
            if summary_payload:
                self._spawn_ai_task(self._enrich_innings_summary(**summary_payload))

            return state


simulator = MatchSimulator()
