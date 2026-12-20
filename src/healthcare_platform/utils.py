"""Small shared utilities: ids, clocks, time arithmetic, text."""
import itertools
import re
import uuid
from datetime import datetime, timedelta, timezone

_counter = itertools.count(1)


def new_id(prefix):
    return f"{prefix}-{next(_counter):06d}-{uuid.uuid4().hex[:6]}"


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def time_to_minutes(value):
    hour, minute = (int(part) for part in value.split(":"))
    return hour * 60 + minute


def minutes_to_time(minutes):
    minutes %= 24 * 60
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def add_minutes(value, minutes):
    return minutes_to_time(time_to_minutes(value) + minutes)


def overlaps(start_a, end_a, start_b, end_b):
    """True when half-open intervals [start,end) intersect."""
    return time_to_minutes(start_a) < time_to_minutes(end_b) and \
        time_to_minutes(start_b) < time_to_minutes(end_a)


def slugify(text):
    slug = re.sub(r"[^a-z0-9]+", "-", text.strip().lower()).strip("-")
    return slug or "item"


def clamp(value, low, high):
    return max(low, min(high, value))


def paginate(items, page=1, per_page=20):
    if page < 1 or per_page < 1:
        raise ValueError("page and per_page must be positive")
    total = len(items)
    start = (page - 1) * per_page
    return {
        "items": items[start:start + per_page],
        "page": page,
        "per_page": per_page,
        "total": total,
        "pages": (total + per_page - 1) // per_page if total else 0,
    }


def date_range(start, days):
    return [(start + timedelta(days=offset)).isoformat() for offset in range(days)]


def format_money(cents, currency="USD"):
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}{currency} {cents // 100}.{cents % 100:02d}"
