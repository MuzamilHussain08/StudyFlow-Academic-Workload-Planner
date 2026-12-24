"""Small shared helpers for dates, capacity and remaining effort."""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta
from typing import Iterator, Mapping, Union

from src.config import COMPLETED, DEFAULT_DAILY_HOURS
from src.exceptions import ValidationError

DateLike = Union[str, date, datetime]
WEEKDAY_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def to_date(value: DateLike) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except ValueError as exc:
        raise ValidationError("Enter a valid date in the form YYYY-MM-DD.") from exc


def date_range(start: date, end: date) -> Iterator[date]:
    day = start
    while day <= end:
        yield day
        day += timedelta(days=1)


def week_bounds(any_day: date) -> tuple[date, date]:
    """Monday and Sunday of the week that contains ``any_day``."""
    monday = any_day - timedelta(days=any_day.weekday())
    return monday, monday + timedelta(days=6)


def capacity_for(day: date, availability: Mapping[int, float]) -> float:
    """Study hours available on ``day`` (0 = Monday ... 6 = Sunday)."""
    return float(availability.get(day.weekday(), DEFAULT_DAILY_HOURS))


def capacity_between(start: date, end: date, availability: Mapping[int, float]) -> float:
    return round(sum(capacity_for(d, availability) for d in date_range(start, end)), 2)


def is_open(task: Mapping) -> bool:
    return task["status"] != COMPLETED


def remaining_effort(task: Mapping) -> float:
    """Hours still needed: estimate minus hours already spent, 0 once completed."""
    if not is_open(task):
        return 0.0
    return round(max(float(task["effort_hours"]) - float(task.get("hours_spent") or 0), 0.0), 2)


def fmt_day(day: date) -> str:
    """'Thu 24 Dec' without platform-specific strftime codes (Windows safe)."""
    return f"{day:%a} {day.day} {day:%b}"


def fmt_hours(hours: float) -> str:
    """One decimal, halves rounded up: 2.25 becomes '2.3 h'."""
    return f"{math.floor(hours * 10 + 0.5 + 1e-6) / 10:g} h"
