from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict

LeadStatus = Literal["new", "interested", "callback", "not_interested", "opted_out"]
InterestLevel = Literal["hot", "warm", "cold", "unknown"]


class LeadOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    phone_masked: str
    loan_amount: int
    source: str
    status: str
    interest_level: str
    follow_up_at: datetime | None = None
    last_contacted_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class PrioritizedLeadOut(LeadOut):
    priority_tier: str  # P0, P1, P2, P3, P4, P5, UPCOMING
    priority_label: str
    priority_reason: str
    is_overdue: bool = False
    is_due_today: bool = False
    is_upcoming: bool = False


class LeadUpdate(BaseModel):
    status: LeadStatus | None = None
    interest_level: InterestLevel | None = None
    follow_up_at: datetime | None = None


class LeadListResponse(BaseModel):
    items: list[LeadOut]
    total: int
    page: int
    page_size: int
    total_pages: int
