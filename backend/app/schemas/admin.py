from typing import Any, Dict, List

from pydantic import BaseModel


class AdminOverviewOut(BaseModel):
    demo_match_id: str
    match_status: str
    current_score: str
    current_innings: int
    overs: str
    match_cycle: int
    simulator_running: bool
    simulator_paused: bool
    simulator_interval_seconds: float
    total_users: int
    connected_ws_clients: int
    total_deliveries: int
    total_predictions: int
    scored_predictions: int
    chat_approved_count: int
    chat_rejected_count: int
    gemini_configured: bool
    redis_configured: bool
    redis_connected: bool
    health_status: str
    recent_users: List[Dict[str, Any]]
    recent_chat: List[Dict[str, Any]]

