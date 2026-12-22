from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class BallOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    match_id: str
    match_cycle: int = 1
    seq: int
    innings: int
    over_number: int
    ball_number: int
    batter: str
    bowler: str
    batter_runs: int
    extras: int
    total_runs: int
    extra_type: Optional[str] = None
    is_legal: bool
    wicket: bool
    wicket_type: Optional[str] = None
    commentary: str
    commentary_source: str = "fallback"
    created_at: datetime


class BatterStat(BaseModel):
    name: str
    runs: int = 0
    balls: int = 0
    fours: int = 0
    sixes: int = 0
    strike_rate: float = 0.0
    is_out: bool = False
    is_on_strike: bool = False


class BowlerStat(BaseModel):
    name: str
    legal_balls: int = 0
    overs: str = "0.0"
    runs_conceded: int = 0
    wickets: int = 0
    economy: float = 0.0
    is_current: bool = False


class InningsSummaryOut(BaseModel):
    innings: int
    match_cycle: int
    highlights: List[str]
    provider: str


class MatchOut(BaseModel):
    id: str
    match_name: str
    team_a: str
    team_b: str
    team_a_short: str
    team_b_short: str
    status: str
    current_innings: int
    batting_team: str
    bowling_team: str
    total_runs: int
    wickets: int
    legal_balls: int
    overs: str
    overs_limit: int
    run_rate: float
    target: Optional[int] = None
    runs_required: Optional[int] = None
    balls_remaining: Optional[int] = None
    required_run_rate: Optional[float] = None
    first_innings_runs: Optional[int] = None
    first_innings_wickets: Optional[int] = None
    first_innings_overs: Optional[str] = None
    result_text: Optional[str] = None
    match_cycle: int = 1
    last_seq: int = 0
    open_over_for_prediction: int = 1
    simulator_running: bool = False
    simulator_paused: bool = False
    current_batters: List[BatterStat] = []
    current_bowler: Optional[BowlerStat] = None
    last_six: List[BallOut] = []
    recent_events: List[Dict[str, Any]] = []
    batting_scorecard: List[BatterStat] = []
    bowling_scorecard: List[BowlerStat] = []
    innings_summaries: List[InningsSummaryOut] = []
    extras_total: int = 0
    updated_at: Optional[datetime] = None


class MatchListResponse(BaseModel):
    matches: List[MatchOut]


class BallsResponse(BaseModel):
    balls: List[BallOut]


class SimulateRequest(BaseModel):
    action: str = Field(
        default="step",
        description="One of: step, start, pause, resume, reset",
    )
    count: int = Field(default=1, ge=1, le=12)

