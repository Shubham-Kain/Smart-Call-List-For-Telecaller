from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.call_log import CallLog
from app.models.lead import Lead
from app.schemas.call_schema import CallCreate, CallLogOut
from app.schemas.lead_schema import LeadOut
from app.security import get_current_session, verify_csrf
from app.services import lead_service

router = APIRouter(
    prefix="/api",
    tags=["Calls"],
    dependencies=[Depends(get_current_session)],
)


@router.post(
    "/leads/{lead_id}/calls",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
def create_call(lead_id: int, payload: CallCreate, db: Session = Depends(get_db)):
    lead = lead_service.get_lead_by_id(db, lead_id)
    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lead #{lead_id} not found.",
        )
    if payload.outcome == "callback" and payload.follow_up_at is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Please provide a follow-up date and time when outcome is Callback.",
        )
    call_log = lead_service.log_call(db, lead, payload)
    return {
        "call": CallLogOut.model_validate(call_log),
        "lead": LeadOut.model_validate(lead),
        "message": "Call logged successfully.",
    }


@router.get("/leads/{lead_id}/calls", response_model=list[CallLogOut])
def list_lead_calls(lead_id: int, db: Session = Depends(get_db)):
    lead = lead_service.get_lead_by_id(db, lead_id)
    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lead #{lead_id} not found.",
        )
    calls = lead_service.get_lead_calls(db, lead_id)
    return [CallLogOut.model_validate(c) for c in calls]


@router.get("/calls")
def list_recent_calls(
    limit: int = Query(default=100, ge=1, le=250),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(CallLog, Lead.name, Lead.phone_masked, Lead.status)
        .join(Lead, CallLog.lead_id == Lead.id)
        .order_by(CallLog.called_at.desc(), CallLog.id.desc())
        .limit(limit)
        .all()
    )
    results = []
    for call_log, lead_name, phone_masked, lead_status in rows:
        item = CallLogOut.model_validate(call_log).model_dump()
        item["lead_name"] = lead_name
        item["lead_phone_masked"] = phone_masked
        item["lead_status"] = lead_status
        results.append(item)
    return results


@router.get("/calls/{call_id}", response_model=CallLogOut)
def get_call(call_id: int, db: Session = Depends(get_db)):
    call_log = db.query(CallLog).filter(CallLog.id == call_id).first()
    if not call_log:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Call #{call_id} not found.",
        )
    return CallLogOut.model_validate(call_log)
