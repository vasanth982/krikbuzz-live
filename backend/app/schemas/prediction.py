from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

BucketType = Literal["0-5", "6-10", "11+"]


class PredictionRequest(BaseModel):
    innings: int = Field(..., ge=1, le=2)
    over: int = Field(..., ge=1, le=50)
    bucket: BucketType


class PredictionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    match_id: str
    match_cycle: int = 1
    innings: int
    over_number: int
    bucket: str
    actual_runs: Optional[int] = None
    points: Optional[int] = None
    status: str
    created_at: datetime


class PredictionListResponse(BaseModel):
    predictions: List[PredictionOut]
    current_cycle: int = 1
    current_innings: int
    current_over: int
    open_from_over: int
    total_points: int
    exact_predictions: int
    adjacent_predictions: int
    total_predictions: int
    accuracy: float


class LeaderboardEntry(BaseModel):
    rank: int
    user_id: int
    username: str
    total_points: int
    exact_predictions: int
    adjacent_predictions: int
    total_predictions: int
    accuracy: float


class LeaderboardResponse(BaseModel):
    match_id: str
    tie_break_rule: str
    leaderboard: List[LeaderboardEntry]

