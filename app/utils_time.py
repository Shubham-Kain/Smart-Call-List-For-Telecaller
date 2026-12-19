from datetime import datetime
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def now_ist() -> datetime:
    """Return current timezone-aware datetime in Asia/Kolkata."""
    return datetime.now(IST)


def to_ist(dt: datetime | None) -> datetime | None:
    """Ensure a datetime is timezone-aware in Asia/Kolkata.

    SQLite strips timezone info on read; naive datetimes are assumed to be IST.
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=IST)
    return dt.astimezone(IST)
