from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator
from app.schemas.lead_schema import InterestLevel

CallOutcome = Literal["answered", "no_answer", "callback", "not_interested"]


class CallCreate(BaseModel):
    outcome: CallOutcome
    notes: str = Field(..., min_length=1, max_length=4000)
    follow_up_at: datetime | None = None
    interest_level: InterestLevel | None = None

    @field_validator("notes")
    @classmethod
    def notes_must_not_be_blank(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Call notes cannot be empty.")
        return cleaned


class CallLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    lead_id: int
    outcome: str
    notes: str
    called_at: datetime
    follow_up_at: datetime | None = None
    ai_summary: str | None = None
    ai_interest_level: str | None = None
    ai_next_action: str | None = None
    ai_suggested_follow_up_at: datetime | None = None
    suggestion_reviewed: bool = False
    suggestion_status: str | None = None
