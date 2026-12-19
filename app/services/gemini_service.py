"""Google Gemini AI integration with strict Pydantic structured output and failure handling."""

import logging
import re
from datetime import datetime, timedelta
from google import genai
from google.genai import types
from pydantic import ValidationError
from app.config import get_settings
from app.schemas.ai_schema import CallSuggestion
from app.utils_time import IST, to_ist

logger = logging.getLogger(__name__)

SYSTEM_INSTRUCTION = """You are an assistant for a lending telecaller CRM at Finequs.
Your job is to analyze ONLY the telecaller's call notes and call metadata and produce a structured JSON suggestion.

Strict rules:
1. Only use information explicitly stated in the call notes.
2. Never invent loan amounts, customer details, or customer commitments.
3. Do not assume or fabricate a callback date or time.
4. Return null for suggested_follow_up_at when a follow-up date/time cannot be reliably determined.
5. Do NOT turn vague expressions such as "sometime tomorrow", "next week", or "later" into an invented exact appointment time — return null for suggested_follow_up_at in those cases.
6. Only populate suggested_follow_up_at (ISO-8601 with +05:30 offset) when a specific date and/or time is clearly stated, interpreted relative to the provided call timestamp in Asia/Kolkata timezone.
7. Generate a concise one-line summary (max 1-2 sentences).
8. Classify interest_level strictly as one of: "hot", "warm", or "cold".
9. Provide a practical, concise next_action grounded in the notes."""


class AIServiceError(Exception):
    """Raised when Gemini AI fails, times out, or returns invalid output."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _build_user_prompt(notes: str, outcome: str, called_at: datetime) -> str:
    called_ist = to_ist(called_at) or called_at
    return (
        f"Call Timestamp (Asia/Kolkata): {called_ist.isoformat()}\n"
        f"Call Outcome: {outcome}\n"
        f"Caller Notes:\n{notes}\n"
    )


def _generate_mock_suggestion(
    notes: str, outcome: str, called_at: datetime
) -> CallSuggestion:
    """Deterministic, explicitly labelled MOCK AI response for offline/quota-restricted demos."""
    lowered = notes.lower()

    if outcome == "not_interested" or "not interested" in lowered or "opt out" in lowered:
        interest = "cold"
        next_action = "Do not schedule further follow-ups unless customer re-initiates."
    elif any(kw in lowered for kw in ("urgent", "ready", "pan", "itr", "gst", "immediately", "disbursal", "hot")):
        interest = "hot"
        next_action = "Send loan checklist and follow up promptly on the requested schedule."
    elif outcome == "no_answer" or "browsing" in lowered or "next quarter" in lowered:
        interest = "cold" if "browsing" in lowered or "next quarter" in lowered else "warm"
        next_action = "Attempt another call during business hours."
    else:
        interest = "warm"
        next_action = "Share rate/EMI options and confirm customer's preferred timeline."

    # Only extract an explicit time if clearly present (never invent from vague phrases)
    suggested_dt: datetime | None = None
    called_ist = to_ist(called_at) or datetime.now(IST)
    time_match = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", lowered)
    if time_match and ("tomorrow" in lowered or "today" in lowered):
        hour = int(time_match.group(1))
        minute = int(time_match.group(2) or 0)
        ampm = time_match.group(3)
        if ampm == "pm" and hour != 12:
            hour += 12
        elif ampm == "am" and hour == 12:
            hour = 0
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            base_day = called_ist + timedelta(days=1) if "tomorrow" in lowered else called_ist
            suggested_dt = base_day.replace(hour=hour, minute=minute, second=0, microsecond=0)

    clean_notes = " ".join(notes.strip().split())
    summary = clean_notes[:140] + ("..." if len(clean_notes) > 140 else "")

    return CallSuggestion(
        summary=f"[MOCK] {summary}",
        interest_level=interest,
        next_action=next_action,
        suggested_follow_up_at=suggested_dt,
    )


def generate_call_suggestion(
    notes: str, outcome: str, called_at: datetime
) -> tuple[CallSuggestion, str]:
    """Generate a structured CallSuggestion using Gemini or explicit MOCK mode.

    Returns (CallSuggestion, mode) where mode is 'gemini' or 'mock'.
    Raises AIServiceError on any Gemini API, timeout, or schema validation failure.
    """
    settings = get_settings()

    if settings.AI_MODE == "mock":
        return _generate_mock_suggestion(notes, outcome, called_at), "mock"

    if not settings.GEMINI_API_KEY:
        raise AIServiceError(
            "GEMINI_API_KEY is not configured. Add your key in .env or switch AI_MODE=mock for offline testing.",
            status_code=503,
        )

    prompt = _build_user_prompt(notes, outcome, called_at)

    try:
        client = genai.Client(
            api_key=settings.GEMINI_API_KEY,
            http_options=types.HttpOptions(timeout=20_000),  # 20s timeout
        )
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                response_mime_type="application/json",
                response_schema=CallSuggestion,
                temperature=0.1,
            ),
        )
    except Exception as exc:
        logger.warning("Gemini API request failed: %s", type(exc).__name__)
        raise AIServiceError(
            f"Gemini AI request failed ({type(exc).__name__}). Your call notes are safely saved—you can retry AI analysis anytime.",
            status_code=502,
        ) from exc

    raw_text = getattr(response, "text", None)
    if not raw_text:
        raise AIServiceError(
            "Gemini returned an empty response. Your call notes are safely saved—please retry.",
            status_code=502,
        )

    try:
        suggestion = CallSuggestion.model_validate_json(raw_text)
    except ValidationError as exc:
        logger.warning("Gemini returned invalid structured JSON: %s", exc)
        raise AIServiceError(
            "Gemini returned an invalid structured response. Your call notes are safely saved—please retry.",
            status_code=502,
        ) from exc

    if suggestion.suggested_follow_up_at is not None:
        suggestion.suggested_follow_up_at = to_ist(suggestion.suggested_follow_up_at)

    return suggestion, "gemini"
