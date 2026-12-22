from typing import Any, Dict

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=500)


class AskResponse(BaseModel):
    answer: str
    grounded: bool = True
    provider: str = "fallback"
    facts: Dict[str, Any] = {}

