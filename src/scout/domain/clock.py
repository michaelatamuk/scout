"""UTC clock helpers. All persisted timestamps are ISO-8601 UTC seconds."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta


def utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    text = value.replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def day_key(value: datetime | None = None) -> str:
    current = value or datetime.now(UTC)
    return current.astimezone(UTC).date().isoformat()


def plus_days(value: str | None, days: int) -> str:
    base = parse_time(value) or datetime.now(UTC)
    return (base + timedelta(days=days)).replace(microsecond=0).isoformat()


def week_key(value: str | None = None) -> str:
    base = parse_time(value) or datetime.now(UTC)
    monday = base - timedelta(days=base.weekday())
    return monday.date().isoformat()


def is_due(due_at: str | None, now: str | None = None) -> bool:
    target = parse_time(due_at)
    if target is None:
        return False
    current = parse_time(now) or datetime.now(UTC)
    return target <= current


def human_date(value: str | None) -> str:
    parsed = parse_time(value)
    if parsed is None:
        return ""
    return parsed.date().isoformat()


def date_range_years(start: str | None, end: str | None) -> float:
    """Approximate whole years between two ISO-ish dates (month precision)."""

    def to_date(text: str | None) -> date | None:
        if not text:
            return None
        raw = str(text).strip()
        for fmt in ("%Y-%m-%d", "%Y-%m", "%Y"):
            try:
                parsed = datetime.strptime(raw[: len(fmt)], fmt)
                return parsed.date()
            except ValueError:
                continue
        return None

    first = to_date(start)
    last = to_date(end) or date.today()
    if first is None:
        return 0.0
    return max(0.0, (last - first).days / 365.25)
