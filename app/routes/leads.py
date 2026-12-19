import math
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.call_schema import CallLogOut
from app.schemas.lead_schema import LeadListResponse, LeadOut, LeadUpdate
from app.security import get_current_session, verify_csrf
from app.services import lead_service, priority_service

router = APIRouter(
    prefix="/api/leads",
    tags=["Leads"],
    dependencies=[Depends(get_current_session)],
)


@router.get("", response_model=LeadListResponse)
def get_leads(
    q: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    interest_level: str | None = Query(default=None),
    sort_by: str = Query(default="id"),
    sort_dir: str = Query(default="asc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=1, le=100),
    db: Session = Depends(get_db),
):
    items, total = lead_service.list_leads(
        db=db,
        q=q,
        status=status_filter,
        interest_level=interest_level,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )
    total_pages = max(1, math.ceil(total / page_size))
    return LeadListResponse(
        items=[LeadOut.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/{lead_id}")
def get_lead_detail(lead_id: int, db: Session = Depends(get_db)):
    lead = lead_service.get_lead_by_id(db, lead_id)
    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lead #{lead_id} not found.",
        )
    ranked = priority_service.classify_lead(lead)
    calls = lead_service.get_lead_calls(db, lead_id)
    return {
        "lead": LeadOut.model_validate(lead),
        "priority": (
            {
                "priority_tier": ranked.priority_tier,
                "priority_label": ranked.priority_label,
                "priority_reason": ranked.priority_reason,
                "is_overdue": ranked.is_overdue,
                "is_due_today": ranked.is_due_today,
                "is_upcoming": ranked.is_upcoming,
            }
            if ranked
            else {
                "priority_tier": "EXCLUDED",
                "priority_label": "Excluded",
                "priority_reason": f"Excluded from calling queue ({lead.status.replace('_', ' ')}).",
                "is_overdue": False,
                "is_due_today": False,
                "is_upcoming": False,
            }
        ),
        "calls": [CallLogOut.model_validate(c) for c in calls],
    }


@router.patch("/{lead_id}", response_model=LeadOut, dependencies=[Depends(verify_csrf)])
def patch_lead(lead_id: int, payload: LeadUpdate, db: Session = Depends(get_db)):
    lead = lead_service.get_lead_by_id(db, lead_id)
    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lead #{lead_id} not found.",
        )
    updated = lead_service.update_lead(db, lead, payload)
    return LeadOut.model_validate(updated)


@router.post("/{lead_id}/opt-out", response_model=LeadOut, dependencies=[Depends(verify_csrf)])
def post_opt_out(lead_id: int, db: Session = Depends(get_db)):
    lead = lead_service.get_lead_by_id(db, lead_id)
    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lead #{lead_id} not found.",
        )
    updated = lead_service.opt_out_lead(db, lead)
    return LeadOut.model_validate(updated)
