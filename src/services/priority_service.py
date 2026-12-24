"""FR-02 Smart priority.

    Priority = 0.50 x U + 0.35 x I + 0.15 x E          (all on a 0-100 scale)

    U (urgency)     100                    when the task is due today or overdue
                    100 x (1 - days / 30)  when it is due in 1 to 29 days
                    0                      when it is due in 30 days or more
    I (importance)  100 x (importance - 1) / 4         importance is 1 to 5
    E (effort)      100 x min(hours, 20) / 20          capped at 20 hours

Urgency has the largest weight because a missed deadline cannot be recovered.
Effort has the smallest: a large task should start earlier, but size alone must
not push it above something urgent or important. The cap keeps E bounded.

Overdue tasks and tasks due today both get U = 100. Equal scores are ordered by
deadline, so the overdue task comes first.
"""
from __future__ import annotations

import math
from datetime import date
from typing import Any, Iterable, Mapping, Optional

from src.config import (
    EFFORT_CAP_HOURS,
    EFFORT_MAX_HOURS,
    IMPORTANCE_MAX,
    IMPORTANCE_MIN,
    URGENCY_HORIZON_DAYS,
    WEIGHT_EFFORT,
    WEIGHT_IMPORTANCE,
    WEIGHT_URGENCY,
)
from src.exceptions import ValidationError
from src.utils import DateLike, is_open, to_date

# (minimum score, label), highest first
PRIORITY_LEVELS = ((75, "Critical"), (55, "High"), (35, "Medium"), (0, "Low"))


def validate_importance(importance: Any) -> int:
    message = "Importance must be a whole number from 1 to 5."
    if isinstance(importance, bool):
        raise ValidationError(message)
    try:
        value = float(importance)
    except (TypeError, ValueError) as exc:
        raise ValidationError(message) from exc
    if not value.is_integer() or not IMPORTANCE_MIN <= value <= IMPORTANCE_MAX:
        raise ValidationError(message)
    return int(value)


def validate_effort(effort: Any) -> float:
    message = "Estimated effort must be more than 0 hours."
    if isinstance(effort, bool):
        raise ValidationError(message)
    try:
        value = float(effort)
    except (TypeError, ValueError) as exc:
        raise ValidationError(message) from exc
    if math.isnan(value) or round(value, 2) <= 0:
        raise ValidationError(message)
    if value > EFFORT_MAX_HOURS:
        raise ValidationError(f"Estimated effort cannot be more than {EFFORT_MAX_HOURS:g} hours.")
    return round(value, 2)


def urgency_score(deadline: DateLike, today: Optional[date] = None) -> float:
    days_left = (to_date(deadline) - (today or date.today())).days
    return 100.0 * min(max(1 - days_left / URGENCY_HORIZON_DAYS, 0.0), 1.0)


def importance_score(importance: Any) -> float:
    return 100.0 * (validate_importance(importance) - IMPORTANCE_MIN) / (
        IMPORTANCE_MAX - IMPORTANCE_MIN)


def effort_score(effort_hours: Any) -> float:
    return 100.0 * min(validate_effort(effort_hours), EFFORT_CAP_HOURS) / EFFORT_CAP_HOURS


def calculate_priority(deadline: DateLike, importance: Any, effort_hours: Any,
                       today: Optional[date] = None) -> float:
    """Return the priority score, 0 to 100, rounded to two decimals."""
    return round(WEIGHT_URGENCY * urgency_score(deadline, today)
                 + WEIGHT_IMPORTANCE * importance_score(importance)
                 + WEIGHT_EFFORT * effort_score(effort_hours), 2)


def explain_priority(task: Mapping, today: Optional[date] = None) -> dict[str, float]:
    """The three parts of a score, as points out of 100, for display."""
    return {
        "Urgency": round(WEIGHT_URGENCY * urgency_score(task["deadline"], today), 1),
        "Importance": round(WEIGHT_IMPORTANCE * importance_score(task["importance"]), 1),
        "Effort": round(WEIGHT_EFFORT * effort_score(task["effort_hours"]), 1),
    }


def priority_level(score: float) -> str:
    return next(label for minimum, label in PRIORITY_LEVELS if score >= minimum)


def rank_tasks(tasks: Iterable[Mapping], today: Optional[date] = None) -> list[dict]:
    """Copies of the tasks with today's score, open tasks first, highest score first."""
    ranked = []
    for task in tasks:
        score = calculate_priority(task["deadline"], task["importance"], task["effort_hours"], today)
        ranked.append({**task, "priority_score": score, "priority_level": priority_level(score)})
    ranked.sort(key=lambda t: (not is_open(t), -t["priority_score"], t["deadline"], t["id"]))
    return ranked
