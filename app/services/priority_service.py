"""Deterministic, rule-based lead prioritisation engine (no AI/ML)."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from app.models.lead import Lead
from app.utils_time import IST, now_ist, to_ist

EXCLUDED_STATUSES = {"not_interested", "opted_out"}

INTEREST_RANK = {
    "hot": 0,
    "warm": 1,
    "unknown": 2,
    "cold": 3,
}

PRIORITY_LABELS = {
    "P0": "Overdue Callback",
    "P1": "Due Today",
    "P2": "Hot Lead",
    "P3": "Warm Lead",
    "P4": "New Lead",
    "P5": "Cold Lead",
    "UPCOMING": "Upcoming Callback",
}


@dataclass(frozen=True)
class RankedLead:
    lead: Lead
    priority_tier: str
    priority_label: str
    priority_reason: str
    is_overdue: bool
    is_due_today: bool
    is_upcoming: bool
    sort_key: tuple


def _format_overdue_duration(delta: timedelta) -> str:
    total_minutes = max(1, int(delta.total_seconds() // 60))
    days = total_minutes // (24 * 60)
    if days >= 1:
        unit = "day" if days == 1 else "days"
        return f"{days} {unit}"
    hours = total_minutes // 60
    if hours >= 1:
        unit = "hour" if hours == 1 else "hours"
        return f"{hours} {unit}"
    unit = "minute" if total_minutes == 1 else "minutes"
    return f"{total_minutes} {unit}"


def _format_time_ist(dt: datetime) -> str:
    return dt.strftime("%I:%M %p").lstrip("0")


def _format_date_time_ist(dt: datetime) -> str:
    return f"{dt.strftime('%d %b')} at {_format_time_ist(dt)}"


def is_eligible(lead: Lead) -> bool:
    """Return True if lead is eligible for calling recommendations."""
    return lead.status not in EXCLUDED_STATUSES


def classify_lead(lead: Lead, now: datetime | None = None) -> RankedLead | None:
    """Classify a single lead into its deterministic priority tier and sort key.

    Returns None if the lead is excluded (not_interested or opted_out).
    """
    if not is_eligible(lead):
        return None

    ref_now = to_ist(now) if now is not None else now_ist()
    assert ref_now is not None
    today_end = ref_now.replace(hour=23, minute=59, second=59, microsecond=999999)

    follow_up = to_ist(lead.follow_up_at)
    last_contacted = to_ist(lead.last_contacted_at)
    created_at = to_ist(lead.created_at) or ref_now

    interest_rank = INTEREST_RANK.get(lead.interest_level, 2)
    never_contacted_flag = 0 if last_contacted is None else 1
    contact_ts = last_contacted if last_contacted is not None else datetime.min.replace(tzinfo=IST)

    base_tie_breaker = (
        interest_rank,
        never_contacted_flag,
        contact_ts,
        created_at,
        lead.id,
    )

    # P0: Overdue Callback
    if follow_up is not None and follow_up < ref_now:
        overdue_str = _format_overdue_duration(ref_now - follow_up)
        return RankedLead(
            lead=lead,
            priority_tier="P0",
            priority_label=PRIORITY_LABELS["P0"],
            priority_reason=f"Callback overdue by {overdue_str}.",
            is_overdue=True,
            is_due_today=False,
            is_upcoming=False,
            sort_key=(0, follow_up, *base_tie_breaker),
        )

    # P1: Callback Due Today
    if follow_up is not None and ref_now <= follow_up <= today_end:
        return RankedLead(
            lead=lead,
            priority_tier="P1",
            priority_label=PRIORITY_LABELS["P1"],
            priority_reason=f"Callback scheduled for today at {_format_time_ist(follow_up)}.",
            is_overdue=False,
            is_due_today=True,
            is_upcoming=False,
            sort_key=(1, follow_up, *base_tie_breaker),
        )

    # Upcoming Callback (scheduled for a future date beyond today)
    if follow_up is not None and follow_up > today_end:
        return RankedLead(
            lead=lead,
            priority_tier="UPCOMING",
            priority_label=PRIORITY_LABELS["UPCOMING"],
            priority_reason=f"Upcoming callback scheduled for {_format_date_time_ist(follow_up)}.",
            is_overdue=False,
            is_due_today=False,
            is_upcoming=True,
            sort_key=(99, follow_up, *base_tie_breaker),
        )

    far_future = datetime.max.replace(tzinfo=IST)

    # P2: Hot Interested Leads
    if lead.interest_level == "hot":
        return RankedLead(
            lead=lead,
            priority_tier="P2",
            priority_label=PRIORITY_LABELS["P2"],
            priority_reason="High-interest lead with hot customer intent.",
            is_overdue=False,
            is_due_today=False,
            is_upcoming=False,
            sort_key=(2, far_future, *base_tie_breaker),
        )

    # P3: Warm Interested Leads
    if lead.interest_level == "warm":
        return RankedLead(
            lead=lead,
            priority_tier="P3",
            priority_label=PRIORITY_LABELS["P3"],
            priority_reason="Interested lead with warm customer intent.",
            is_overdue=False,
            is_due_today=False,
            is_upcoming=False,
            sort_key=(3, far_future, *base_tie_breaker),
        )

    # P4: New Leads (not contacted or unknown interest without callback)
    if lead.status == "new" and lead.interest_level != "cold":
        reason = (
            "New lead that has not been contacted yet."
            if last_contacted is None
            else "New lead awaiting initial qualification."
        )
        return RankedLead(
            lead=lead,
            priority_tier="P4",
            priority_label=PRIORITY_LABELS["P4"],
            priority_reason=reason,
            is_overdue=False,
            is_due_today=False,
            is_upcoming=False,
            sort_key=(4, far_future, *base_tie_breaker),
        )

    # P5: Cold Leads (or remaining eligible leads without due callback)
    return RankedLead(
        lead=lead,
        priority_tier="P5",
        priority_label=PRIORITY_LABELS["P5"],
        priority_reason="Cold lead with no currently due callback.",
        is_overdue=False,
        is_due_today=False,
        is_upcoming=False,
        sort_key=(5, far_future, *base_tie_breaker),
    )


def rank_leads(
    leads: list[Lead], now: datetime | None = None
) -> tuple[list[RankedLead], list[RankedLead]]:
    """Rank leads into (due_queue, upcoming_queue).

    - due_queue contains P0..P5 sorted deterministically.
    - upcoming_queue contains future-day callbacks sorted by earliest follow_up_at.
    - not_interested and opted_out leads are excluded from both.
    """
    ref_now = to_ist(now) if now is not None else now_ist()
    due_queue: list[RankedLead] = []
    upcoming_queue: list[RankedLead] = []

    for lead in leads:
        ranked = classify_lead(lead, now=ref_now)
        if ranked is None:
            continue
        if ranked.is_upcoming:
            upcoming_queue.append(ranked)
        else:
            due_queue.append(ranked)

    due_queue.sort(key=lambda item: item.sort_key)
    upcoming_queue.sort(key=lambda item: item.sort_key)
    return due_queue, upcoming_queue
