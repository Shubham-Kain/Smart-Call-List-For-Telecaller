from datetime import datetime, timedelta
from app.models.lead import Lead
from app.services.priority_service import classify_lead, rank_leads
from app.utils_time import IST


def _make_lead(
    lead_id: int,
    name: str = "Test Lead",
    status: str = "new",
    interest_level: str = "unknown",
    follow_up_at: datetime | None = None,
    last_contacted_at: datetime | None = None,
    created_at: datetime | None = None,
) -> Lead:
    now = datetime(2026, 12, 19, 12, 0, tzinfo=IST)
    return Lead(
        id=lead_id,
        name=name,
        phone_masked=f"+91 9000X XX{lead_id:03d}",
        loan_amount=500000,
        source="Website",
        status=status,
        interest_level=interest_level,
        follow_up_at=follow_up_at,
        last_contacted_at=last_contacted_at,
        created_at=created_at or now - timedelta(days=5),
        updated_at=now,
    )


def test_overdue_callbacks_rank_first_oldest_first():
    now = datetime(2026, 12, 19, 14, 0, tzinfo=IST)
    hot_lead = _make_lead(1, status="interested", interest_level="hot")
    overdue_recent = _make_lead(
        2, status="callback", interest_level="warm", follow_up_at=now - timedelta(hours=1)
    )
    overdue_oldest = _make_lead(
        3, status="callback", interest_level="cold", follow_up_at=now - timedelta(days=2)
    )
    due_today = _make_lead(
        4, status="callback", interest_level="hot", follow_up_at=now + timedelta(hours=2)
    )

    due_queue, upcoming = rank_leads([hot_lead, overdue_recent, overdue_oldest, due_today], now=now)
    assert [r.lead.id for r in due_queue] == [3, 2, 4, 1]
    assert due_queue[0].priority_tier == "P0"
    assert "overdue" in due_queue[0].priority_reason.lower()
    assert due_queue[2].priority_tier == "P1"
    assert due_queue[3].priority_tier == "P2"
    assert upcoming == []


def test_not_interested_and_opted_out_excluded():
    now = datetime(2026, 12, 19, 14, 0, tzinfo=IST)
    not_int = _make_lead(1, status="not_interested", interest_level="hot", follow_up_at=now - timedelta(hours=3))
    opted_out = _make_lead(2, status="opted_out", interest_level="hot", follow_up_at=now - timedelta(hours=5))
    eligible = _make_lead(3, status="new", interest_level="unknown")

    due_queue, upcoming = rank_leads([not_int, opted_out, eligible], now=now)
    assert [r.lead.id for r in due_queue] == [3]
    assert upcoming == []
    assert classify_lead(not_int, now=now) is None
    assert classify_lead(opted_out, now=now) is None


def test_hot_ranks_above_warm_above_new_above_cold():
    now = datetime(2026, 12, 19, 14, 0, tzinfo=IST)
    cold = _make_lead(1, status="interested", interest_level="cold")
    new_lead = _make_lead(2, status="new", interest_level="unknown")
    warm = _make_lead(3, status="interested", interest_level="warm")
    hot = _make_lead(4, status="interested", interest_level="hot")

    due_queue, _ = rank_leads([cold, new_lead, warm, hot], now=now)
    assert [r.lead.id for r in due_queue] == [4, 3, 2, 1]
    assert [r.priority_tier for r in due_queue] == ["P2", "P3", "P4", "P5"]


def test_tie_breaking_is_deterministic():
    now = datetime(2026, 12, 19, 14, 0, tzinfo=IST)
    # All P2 hot leads with no follow-up:
    # Rule 5: never contacted first; Rule 4: longest since last contact;
    # Rule 6: older created_at first; Rule 7: lower ID first.
    l_recent = _make_lead(10, status="interested", interest_level="hot", last_contacted_at=now - timedelta(hours=2), created_at=now - timedelta(days=10))
    l_older_contact = _make_lead(11, status="interested", interest_level="hot", last_contacted_at=now - timedelta(days=3), created_at=now - timedelta(days=4))
    l_never_newer = _make_lead(12, status="interested", interest_level="hot", last_contacted_at=None, created_at=now - timedelta(days=1))
    l_never_older_b = _make_lead(14, status="interested", interest_level="hot", last_contacted_at=None, created_at=now - timedelta(days=5))
    l_never_older_a = _make_lead(13, status="interested", interest_level="hot", last_contacted_at=None, created_at=now - timedelta(days=5))

    due_queue, _ = rank_leads(
        [l_recent, l_older_contact, l_never_newer, l_never_older_b, l_never_older_a],
        now=now,
    )
    assert [r.lead.id for r in due_queue] == [13, 14, 12, 11, 10]


def test_ist_timezone_boundary_due_today_vs_upcoming():
    # 11:30 PM IST on Dec 19
    now_ist = datetime(2026, 12, 19, 23, 30, tzinfo=IST)
    due_tonight = _make_lead(1, status="callback", follow_up_at=datetime(2026, 12, 19, 23, 55, tzinfo=IST))
    tomorrow_early = _make_lead(2, status="callback", follow_up_at=datetime(2026, 12, 20, 0, 15, tzinfo=IST))

    due_queue, upcoming = rank_leads([due_tonight, tomorrow_early], now=now_ist)
    assert [r.lead.id for r in due_queue] == [1]
    assert due_queue[0].priority_tier == "P1"
    assert [r.lead.id for r in upcoming] == [2]
    assert upcoming[0].is_upcoming is True
