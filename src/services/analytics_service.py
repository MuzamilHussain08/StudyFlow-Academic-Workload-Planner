"""FR-07 Progress analytics. Every figure is calculated from the stored tasks."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable, Mapping, Optional

from src.auth.authorization import require_permission
from src.config import COMPLETED, IN_PROGRESS, PENDING, TASK_STATUSES
from src.repositories import course_repo, task_repo
from src.services import availability_service
from src.services.workload_service import analyse
from src.utils import is_open, remaining_effort, to_date, week_bounds


@dataclass(frozen=True)
class Analytics:
    total: int
    by_status: dict[str, int]
    overdue: list[dict]           # open tasks past their deadline, oldest first
    remaining_hours: float
    completion_pct: float         # completed tasks / all tasks x 100
    by_course: list[dict]
    weekly: list[dict]            # planned and available hours, this week and the next five

    @property
    def completed(self) -> int:
        return self.by_status[COMPLETED]

    @property
    def pending(self) -> int:
        return self.by_status[PENDING]

    @property
    def in_progress(self) -> int:
        return self.by_status[IN_PROGRESS]


def percent(part: int, whole: int) -> float:
    return round(100 * part / whole, 1) if whole else 0.0


def compute(tasks: Iterable[Mapping], courses: Iterable[Mapping],
            availability: Mapping[int, float], today: Optional[date] = None,
            weeks: int = 6) -> Analytics:
    today = today or date.today()
    tasks = [dict(t) for t in tasks]
    by_status = {s: sum(t["status"] == s for t in tasks) for s in TASK_STATUSES}
    overdue = [t for t in tasks if is_open(t) and to_date(t["deadline"]) < today]

    by_course = []
    for course in courses:
        own = [t for t in tasks if t["course_id"] == course["id"]]
        done = sum(not is_open(t) for t in own)
        by_course.append({
            "id": course["id"], "code": course["code"], "name": course["name"],
            "total": len(own), "completed": done, "open": len(own) - done,
            "overdue": sum(t["course_id"] == course["id"] for t in overdue),
            "remaining_hours": round(sum(remaining_effort(t) for t in own), 2),
            "completion_pct": percent(done, len(own))})

    weekly = []
    monday, _ = week_bounds(today)
    for n in range(weeks):
        start = monday + timedelta(weeks=n)
        report = analyse(tasks, availability, start, start + timedelta(days=6), today)
        weekly.append({"start": start, "planned": report.total_planned,
                       "available": report.total_available})

    return Analytics(
        total=len(tasks), by_status=by_status,
        overdue=sorted(overdue, key=lambda t: t["deadline"]),
        remaining_hours=round(sum(remaining_effort(t) for t in tasks), 2),
        completion_pct=percent(by_status[COMPLETED], len(tasks)),
        by_course=by_course, weekly=weekly)


def get_analytics(token: Optional[str], today: Optional[date] = None) -> Analytics:
    user = require_permission(token, "analytics")
    return compute(task_repo.list_for_user(user.id), course_repo.list_for_user(user.id),
                   availability_service.load(user.id), today)
