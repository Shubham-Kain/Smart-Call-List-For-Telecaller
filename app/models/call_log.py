from datetime import datetime
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base
from app.utils_time import now_ist


class CallLog(Base):
    __tablename__ = "call_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    lead_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True
    )
    outcome: Mapped[str] = mapped_column(String(30), nullable=False)
    notes: Mapped[str] = mapped_column(Text, nullable=False)
    called_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=now_ist, index=True
    )
    follow_up_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # AI-generated suggestion fields (kept separate from caller-confirmed lead fields)
    ai_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_interest_level: Mapped[str | None] = mapped_column(String(20), nullable=True)
    ai_next_action: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_suggested_follow_up_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    suggestion_reviewed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    suggestion_status: Mapped[str | None] = mapped_column(String(20), nullable=True)

    lead = relationship("Lead", back_populates="call_logs")
