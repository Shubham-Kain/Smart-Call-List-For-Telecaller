from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.lead import Lead
from app.schemas.lead_schema import LeadOut, PrioritizedLeadOut
from app.security import get_current_session
from app.services import lead_service, priority_service

router = APIRouter(
    prefix="/api/dashboard",
    tags=["Dashboard"],
    dependencies=[Depends(get_current_session)],
)


@router.get("/summary")
def get_summary(db: Session = Depends(get_db)):
    return lead_service.get_dashboard_summary(db)


@router.get("/next-calls")
def get_next_calls(
    limit: int = Query(default=10, ge=1, le=50),
    q: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    leads = db.query(Lead).all()
    due_queue, upcoming_queue = priority_service.rank_leads(leads)

    if q and q.strip():
        needle = q.strip().lower()
        id_needle = needle.lstrip("#")

        def _matches(ranked: priority_service.RankedLead) -> bool:
            lead = ranked.lead
            if id_needle.isdigit() and lead.id == int(id_needle):
                return True
            return (
                needle in lead.name.lower()
                or needle in lead.phone_masked.lower()
                or needle in lead.source.lower()
            )

        due_queue = [r for r in due_queue if _matches(r)]
        upcoming_queue = [r for r in upcoming_queue if _matches(r)]

    def _to_prioritized(ranked: priority_service.RankedLead) -> PrioritizedLeadOut:
        base = LeadOut.model_validate(ranked.lead).model_dump()
        return PrioritizedLeadOut(
            **base,
            priority_tier=ranked.priority_tier,
            priority_label=ranked.priority_label,
            priority_reason=ranked.priority_reason,
            is_overdue=ranked.is_overdue,
            is_due_today=ranked.is_due_today,
            is_upcoming=ranked.is_upcoming,
        )

    return {
        "next_calls": [_to_prioritized(r) for r in due_queue[:limit]],
        "total_eligible": len(due_queue),
        "upcoming_callbacks": [_to_prioritized(r) for r in upcoming_queue],
    }
