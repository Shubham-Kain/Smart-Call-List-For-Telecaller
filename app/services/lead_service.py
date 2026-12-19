"""Business logic for lead management, call logging, and dashboard summaries."""

from datetime import datetime
from sqlalchemy import asc, desc, or_
from sqlalchemy.orm import Session
from app.models.call_log import CallLog
from app.models.lead import Lead
from app.schemas.call_schema import CallCreate
from app.schemas.lead_schema import LeadUpdate
from app.services.priority_service import rank_leads
from app.utils_time import now_ist, to_ist


def list_leads(
    db: Session,
    q: str | None = None,
    status: str | None = None,
    interest_level: str | None = None,
    sort_by: str = "id",
    sort_dir: str = "asc",
    page: int = 1,
    page_size: int = 15,
) -> tuple[list[Lead], int]:
    """Query leads with search, filters, sorting, and pagination."""
    query = db.query(Lead)

    if q:
        search = q.strip()
        id_candidate = search.lstrip("#")
        conditions = [
            Lead.name.ilike(f"%{search}%"),
            Lead.phone_masked.ilike(f"%{search}%"),
            Lead.source.ilike(f"%{search}%"),
        ]
        if id_candidate.isdigit():
            conditions.append(Lead.id == int(id_candidate))
        query = query.filter(or_(*conditions))

    if status and status != "all":
        query = query.filter(Lead.status == status)

    if interest_level and interest_level != "all":
        query = query.filter(Lead.interest_level == interest_level)

    sort_columns = {
        "id": Lead.id,
        "name": Lead.name,
        "loan_amount": Lead.loan_amount,
        "status": Lead.status,
        "interest_level": Lead.interest_level,
        "follow_up_at": Lead.follow_up_at,
        "last_contacted_at": Lead.last_contacted_at,
        "created_at": Lead.created_at,
    }
    sort_col = sort_columns.get(sort_by, Lead.id)
    order_fn = desc if sort_dir.lower() == "desc" else asc
    query = query.order_by(order_fn(sort_col), asc(Lead.id))

    total = query.count()
    offset = (max(1, page) - 1) * page_size
    items = query.offset(offset).limit(page_size).all()
    return items, total


def get_lead_by_id(db: Session, lead_id: int) -> Lead | None:
    return db.query(Lead).filter(Lead.id == lead_id).first()


def update_lead(db: Session, lead: Lead, payload: LeadUpdate) -> Lead:
    if payload.status is not None:
        lead.status = payload.status
        if payload.status in ("not_interested", "opted_out"):
            lead.follow_up_at = None
    if payload.interest_level is not None:
        lead.interest_level = payload.interest_level
    if "follow_up_at" in payload.model_fields_set:
        lead.follow_up_at = to_ist(payload.follow_up_at)

    lead.updated_at = now_ist()
    db.commit()
    db.refresh(lead)
    return lead


def opt_out_lead(db: Session, lead: Lead) -> Lead:
    lead.status = "opted_out"
    lead.follow_up_at = None
    lead.updated_at = now_ist()
    db.commit()
    db.refresh(lead)
    return lead


def log_call(db: Session, lead: Lead, payload: CallCreate) -> CallLog:
    """Persist a new CallLog and update Lead status/follow-up atomically."""
    called_at = now_ist()
    follow_up_ist = to_ist(payload.follow_up_at)

    call_log = CallLog(
        lead_id=lead.id,
        outcome=payload.outcome,
        notes=payload.notes,
        called_at=called_at,
        follow_up_at=follow_up_ist,
    )
    db.add(call_log)

    lead.last_contacted_at = called_at
    lead.updated_at = called_at

    if payload.interest_level is not None:
        lead.interest_level = payload.interest_level

    if payload.outcome == "callback":
        if lead.status != "opted_out":
            lead.status = "callback"
            lead.follow_up_at = follow_up_ist
    elif payload.outcome == "not_interested":
        if lead.status != "opted_out":
            lead.status = "not_interested"
        lead.follow_up_at = None
    elif payload.outcome == "answered":
        if lead.status not in ("opted_out", "not_interested"):
            if follow_up_ist is not None:
                lead.status = "callback"
                lead.follow_up_at = follow_up_ist
            else:
                lead.status = "interested"
                lead.follow_up_at = None
    elif payload.outcome == "no_answer":
        if lead.status not in ("opted_out", "not_interested") and follow_up_ist is not None:
            lead.status = "callback"
            lead.follow_up_at = follow_up_ist

    db.commit()
    db.refresh(call_log)
    db.refresh(lead)
    return call_log


def get_lead_calls(db: Session, lead_id: int) -> list[CallLog]:
    return (
        db.query(CallLog)
        .filter(CallLog.lead_id == lead_id)
        .order_by(CallLog.called_at.desc(), CallLog.id.desc())
        .all()
    )


def get_all_calls(db: Session, limit: int = 100) -> list[CallLog]:
    return (
        db.query(CallLog)
        .order_by(CallLog.called_at.desc(), CallLog.id.desc())
        .limit(limit)
        .all()
    )


def get_dashboard_summary(db: Session, now: datetime | None = None) -> dict:
    leads = db.query(Lead).all()
    due_queue, upcoming_queue = rank_leads(leads, now=now)

    overdue_count = sum(1 for item in due_queue if item.is_overdue)
    today_count = sum(1 for item in due_queue if item.is_due_today)
    interested_count = sum(1 for lead in leads if lead.status == "interested")

    return {
        "total_leads": len(leads),
        "overdue_callbacks": overdue_count,
        "follow_ups_today": today_count,
        "interested_leads": interested_count,
        "upcoming_callbacks": len(upcoming_queue),
        "eligible_queue_count": len(due_queue),
    }
