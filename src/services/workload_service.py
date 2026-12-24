"""FR-03 Workload analysis.

A task due on Friday is not all done on Friday, so its remaining effort is
spread evenly over the days from today to its deadline:

    share per day = remaining effort / number of days from today to the deadline
                                       (both days included)

Work on overdue tasks is added to today. The planned hours of a day are the sum
of the shares that fall on it, and are compared with that day's study hours:

    Overloaded    planned > available                     red
    Approaching   planned >= 80 % of available            amber
    Safe          planned < 80 % of available             green

Days before today carry no remaining work and no usable capacity, so they are
shown as "Past" and left out of the totals.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from typing import Iterable, Mapping, Optional

from src.auth.authorization import require_permission
from src.config import APPROACHING_RATIO
from src.exceptions import ValidationError
from src.repositories import task_repo
from src.services import availability_service
from src.utils import capacity_for, date_range, remaining_effort, to_date

OVERLOADED, APPROACHING, SAFE, PAST = "Overloaded", "Approaching", "Safe", "Past"
MAX_RANGE_DAYS = 366
EPS = 0.005  # hours are shown to two decimals


@dataclass(frozen=True)
class DayWorkload:
    day: date
    planned: float
    available: float
    due_count: int            # open tasks whose deadline is this day
    level: str

    @property
    def remaining_capacity(self) -> float:
        return 0.0 if self.level == PAST else round(self.available - self.planned, 2)


@dataclass(frozen=True)
class WorkloadReport:
    days: list[DayWorkload] = field(default_factory=list)

    def _with_level(self, level: str) -> list[DayWorkload]:
        return [d for d in self.days if d.level == level]

    @property
    def total_planned(self) -> float:
        return round(sum(d.planned for d in self.days), 2)

    @property
    def total_available(self) -> float:
        return round(sum(d.available for d in self.days if d.level != PAST), 2)

    @property
    def remaining_capacity(self) -> float:
        return round(self.total_available - self.total_planned, 2)

    @property
    def overloaded_days(self) -> list[DayWorkload]:
        return self._with_level(OVERLOADED)

    @property
    def approaching_days(self) -> list[DayWorkload]:
        return self._with_level(APPROACHING)

    @property
    def safe_days(self) -> list[DayWorkload]:
        return self._with_level(SAFE)


def classify(planned: float, available: float) -> str:
    """Compare planned work with capacity. With no study hours, any work is an overload."""
    if planned < 0 or available < 0:
        raise ValidationError("Hours cannot be negative.")
    if planned > available + EPS:
        return OVERLOADED
    if planned > 0 and planned >= APPROACHING_RATIO * available:
        return APPROACHING
    return SAFE


def daily_shares(tasks: Iterable[Mapping], today: date) -> dict[date, dict[int, float]]:
    """``{day: {task_id: planned hours}}`` for all open tasks."""
    shares: dict[date, dict[int, float]] = defaultdict(dict)
    for task in tasks:
        remaining = remaining_effort(task)
        if remaining <= 0:
            continue
        last_day = max(to_date(task["deadline"]), today)
        share = remaining / ((last_day - today).days + 1)
        for day in date_range(today, last_day):
            shares[day][task["id"]] = share
    return shares


def analyse(tasks: Iterable[Mapping], availability: Mapping[int, float],
            start: date, end: date, today: Optional[date] = None) -> WorkloadReport:
    today = today or date.today()
    if end < start:
        raise ValidationError("The end date must be on or after the start date.")
    if (end - start).days >= MAX_RANGE_DAYS:
        raise ValidationError("Choose a range of one year or less.")
    tasks = list(tasks)
    shares = daily_shares(tasks, today)
    due: dict[date, int] = defaultdict(int)
    for task in tasks:
        if remaining_effort(task) > 0:
            due[to_date(task["deadline"])] += 1
    days = []
    for day in date_range(start, end):
        planned = round(sum(shares.get(day, {}).values()), 2)
        available = capacity_for(day, availability)
        level = PAST if day < today else classify(planned, available)
        days.append(DayWorkload(day, planned, available, due.get(day, 0), level))
    return WorkloadReport(days)


def get_workload(token: Optional[str], start: date, end: date,
                 today: Optional[date] = None) -> WorkloadReport:
    user = require_permission(token, "workload")
    return analyse(task_repo.list_for_user(user.id), availability_service.load(user.id),
                   start, end, today)
