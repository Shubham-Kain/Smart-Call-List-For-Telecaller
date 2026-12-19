from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.call_log import CallLog
from app.schemas.ai_schema import AISuggestionResponse, AISuggestionReview
from app.schemas.call_schema import CallLogOut
from app.schemas.lead_schema import LeadOut
from app.security import get_current_session, verify_csrf
from app.services.gemini_service import AIServiceError, generate_call_suggestion
from app.utils_time import now_ist, to_ist

router = APIRouter(
    prefix="/api/calls",
    tags=["AI Suggestions"],
    dependencies=[Depends(get_current_session)],
)


@router.post(
    "/{call_id}/ai-suggestion",
    response_model=AISuggestionResponse,
    dependencies=[Depends(verify_csrf)],
)
def request_ai_suggestion(call_id: int, db: Session = Depends(get_db)):
    call_log = db.query(CallLog).filter(CallLog.id == call_id).first()
    if not call_log:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Call #{call_id} not found.",
        )

    try:
        suggestion, mode = generate_call_suggestion(
            notes=call_log.notes,
            outcome=call_log.outcome,
            called_at=call_log.called_at,
        )
    except AIServiceError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
        ) from exc

    # Store suggestion on the call log for review; NEVER auto-apply to Lead!
    call_log.ai_summary = suggestion.summary
    call_log.ai_interest_level = suggestion.interest_level
    call_log.ai_next_action = suggestion.next_action
    call_log.ai_suggested_follow_up_at = suggestion.suggested_follow_up_at
    call_log.suggestion_reviewed = False
    call_log.suggestion_status = "pending"
    db.commit()
    db.refresh(call_log)

    return AISuggestionResponse(
        call_id=call_log.id,
        mode=mode,  # type: ignore[arg-type]
        suggestion=suggestion,
    )


@router.patch(
    "/{call_id}/ai-suggestion",
    dependencies=[Depends(verify_csrf)],
)
def review_ai_suggestion(
    call_id: int, payload: AISuggestionReview, db: Session = Depends(get_db)
):
    call_log = db.query(CallLog).filter(CallLog.id == call_id).first()
    if not call_log:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Call #{call_id} not found.",
        )

    lead = call_log.lead

    if payload.action == "reject":
        call_log.suggestion_reviewed = True
        call_log.suggestion_status = "rejected"
        db.commit()
        db.refresh(call_log)
        return {
            "call": CallLogOut.model_validate(call_log),
            "lead": LeadOut.model_validate(lead),
            "message": "AI suggestion dismissed. Original call notes preserved.",
        }

    # Caller accepted (possibly after editing fields)
    if payload.summary is not None:
        call_log.ai_summary = payload.summary.strip() or call_log.ai_summary
    if payload.interest_level is not None:
        call_log.ai_interest_level = payload.interest_level
    if payload.next_action is not None:
        call_log.ai_next_action = payload.next_action.strip() or call_log.ai_next_action
    if "suggested_follow_up_at" in payload.model_fields_set:
        call_log.ai_suggested_follow_up_at = to_ist(payload.suggested_follow_up_at)

    call_log.suggestion_reviewed = True
    call_log.suggestion_status = "accepted"

    if payload.apply_to_lead and lead is not None:
        if call_log.ai_interest_level in ("hot", "warm", "cold"):
            lead.interest_level = call_log.ai_interest_level
        if (
            "suggested_follow_up_at" in payload.model_fields_set
            and lead.status not in ("not_interested", "opted_out")
        ):
            if call_log.ai_suggested_follow_up_at is not None:
                lead.follow_up_at = call_log.ai_suggested_follow_up_at
                lead.status = "callback"
        lead.updated_at = now_ist()

    db.commit()
    db.refresh(call_log)
    db.refresh(lead)
    return {
        "call": CallLogOut.model_validate(call_log),
        "lead": LeadOut.model_validate(lead),
        "message": "Reviewed AI suggestion saved.",
    }
