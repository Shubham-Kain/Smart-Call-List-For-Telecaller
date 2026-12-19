from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field


class CallSuggestion(BaseModel):
    summary: str = Field(..., min_length=1, max_length=500)
    interest_level: Literal["hot", "warm", "cold"]
    next_action: str = Field(..., min_length=1, max_length=500)
    suggested_follow_up_at: datetime | None = None


class AISuggestionResponse(BaseModel):
    call_id: int
    mode: Literal["gemini", "mock"]
    suggestion: CallSuggestion


class AISuggestionReview(BaseModel):
    action: Literal["accept", "reject"]
    summary: str | None = Field(default=None, max_length=500)
    interest_level: Literal["hot", "warm", "cold"] | None = None
    next_action: str | None = Field(default=None, max_length=500)
    suggested_follow_up_at: datetime | None = None
    apply_to_lead: bool = True
