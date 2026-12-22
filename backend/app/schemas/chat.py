from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ChatRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=1000)


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    username: str
    match_id: str
    text: str
    moderation_status: str
    moderation_reason: Optional[str] = None
    created_at: datetime


class ChatListResponse(BaseModel):
    messages: List[ChatMessageOut]

