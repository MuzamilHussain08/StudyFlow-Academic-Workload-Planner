"""Study hours per weekday and the preferred session length.

These are the user-provided capacity figures used by FR-03, FR-04 and FR-05.
"""
from __future__ import annotations

from typing import Any, Mapping, Optional

from src.auth.authorization import require_permission
from src.config import DEFAULT_DAILY_HOURS, MAX_DAILY_HOURS
from src.exceptions import ValidationError
from src.repositories import availability_repo, user_repo


def _hours(value: Any) -> float:
    try:
        hours = float(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError("Study hours must be a number.") from exc
    if not 0 <= hours <= MAX_DAILY_HOURS:
        raise ValidationError(f"Study hours must be between 0 and {MAX_DAILY_HOURS:g}.")
    return round(hours, 2)


def load(user_id: int) -> dict[int, float]:
    """Hours for all seven weekdays, using the default for any day not set yet."""
    return {**dict.fromkeys(range(7), DEFAULT_DAILY_HOURS), **availability_repo.get(user_id)}


def get_availability(token: Optional[str]) -> dict[int, float]:
    return load(require_permission(token, "availability").id)


def set_availability(token: Optional[str], hours_by_weekday: Mapping[int, Any]) -> dict[int, float]:
    user = require_permission(token, "availability")
    if not set(hours_by_weekday) <= set(range(7)):
        raise ValidationError("Weekdays run from 0 (Monday) to 6 (Sunday).")
    availability_repo.save(user.id, {d: _hours(h) for d, h in hours_by_weekday.items()})
    return load(user.id)


def get_preferred_session(token: Optional[str]) -> Optional[float]:
    user = require_permission(token, "availability")
    return user_repo.get_by_id(user.id)["preferred_session_hours"]


def set_preferred_session(token: Optional[str], hours: Any) -> None:
    """The most time to spend on one task in one day. ``None`` or 0 means no limit."""
    user = require_permission(token, "availability")
    user_repo.set_preferred_session(user.id, (_hours(hours) or None) if hours else None)
