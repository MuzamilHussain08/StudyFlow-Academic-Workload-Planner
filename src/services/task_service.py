"""FR-01 Task management, using FR-02 priority and the FR-06 completion rules."""
from __future__ import annotations

from datetime import date
from typing import Any, Iterable, Optional

from src.auth.authorization import require_permission
from src.config import COMPLETED, PENDING, TASK_STATUSES
from src.exceptions import NotFoundError, ValidationError
from src.repositories import dependency_repo, task_repo
from src.services import dependency_service
from src.services.priority_service import (
    calculate_priority,
    rank_tasks,
    validate_effort,
    validate_importance,
)
from src.utils import is_open, to_date

DUE_FILTERS = ("Any time", "Overdue", "Next 7 days", "Next 30 days")
SORT_OPTIONS = ("Priority", "Deadline", "Importance", "Effort", "Course")

EDITABLE = {"course_id", "title", "deadline", "importance", "effort_hours", "hours_spent", "status"}


def _validate(values: dict[str, Any], today: Optional[date]) -> dict[str, Any]:
    """Validate a complete set of task fields and add the priority score."""
    title = (values["title"] or "").strip()
    if not 2 <= len(title) <= 150:
        raise ValidationError("Enter a task title (2 to 150 characters).")
    deadline = to_date(values["deadline"])
    if not 2000 <= deadline.year <= 2100:
        raise ValidationError("Enter a deadline between the years 2000 and 2100.")
    importance = validate_importance(values["importance"])
    effort = validate_effort(values["effort_hours"])
    try:
        spent = round(float(values["hours_spent"] or 0), 2)
    except (TypeError, ValueError) as exc:
        raise ValidationError("Hours already spent must be a number.") from exc
    if not 0 <= spent <= effort:
        raise ValidationError("Hours already spent must be between 0 and the estimated effort.")
    if values["status"] not in TASK_STATUSES:
        raise ValidationError(f"Status must be one of: {', '.join(TASK_STATUSES)}.")
    return {"course_id": values["course_id"], "title": title, "deadline": deadline.isoformat(),
            "importance": importance, "effort_hours": effort, "hours_spent": spent,
            "status": values["status"],
            "priority_score": calculate_priority(deadline, importance, effort, today)}


def create_task(token: Optional[str], course_id: int, title: str, deadline: Any, importance: Any,
                effort_hours: Any, status: str = PENDING, hours_spent: Any = 0,
                prerequisite_ids: Iterable[int] = (), today: Optional[date] = None) -> dict:
    user = require_permission(token, "tasks")
    fields = _validate({"course_id": course_id, "title": title, "deadline": deadline,
                        "importance": importance, "effort_hours": effort_hours,
                        "hours_spent": hours_spent, "status": status}, today)
    wanted = list(dict.fromkeys(prerequisite_ids))
    # A new task has no dependents yet, so it cannot be part of a circle.
    dependency_service.check_status_rules(
        status, dependency_service.resolve_owned(user.id, wanted), [])
    task_id = task_repo.create(user.id, fields, wanted)  # also rejects a foreign course
    return get_task(token, task_id, today)


def get_task(token: Optional[str], task_id: int, today: Optional[date] = None) -> dict:
    user = require_permission(token, "tasks")
    task = task_repo.get(user.id, task_id)
    if not task:
        raise NotFoundError("Task not found.")
    return rank_tasks([task], today)[0]


def list_tasks(token: Optional[str], today: Optional[date] = None) -> list[dict]:
    """All tasks in priority order. Stored scores are refreshed when they are out of date."""
    user = require_permission(token, "tasks")
    stored = task_repo.list_for_user(user.id)
    ranked = rank_tasks(stored, today)
    old_scores = {t["id"]: t["priority_score"] for t in stored}
    changed = {t["id"]: t["priority_score"] for t in ranked
               if t["priority_score"] != old_scores[t["id"]]}
    if changed:
        task_repo.save_priorities(user.id, changed)
    return ranked


def filter_tasks(tasks: Iterable[dict], text: str = "", course_id: Optional[int] = None,
                 status: Optional[str] = None, level: Optional[str] = None, due: str = "Any time",
                 sort_by: str = "Priority", today: Optional[date] = None) -> list[dict]:
    """Search, filter and sort tasks that were already loaded for the signed-in user."""
    today = today or date.today()
    words = (text or "").lower().split()

    def matches(t: dict) -> bool:
        days = (to_date(t["deadline"]) - today).days
        haystack = f"{t['title']} {t['course_code']} {t['course_name']}".lower()
        return (all(w in haystack for w in words)
                and course_id in (None, t["course_id"])
                and status in (None, t["status"])
                and level in (None, t["priority_level"])
                and (due == "Any time"
                     or (due == "Overdue" and days < 0 and is_open(t))
                     or (due == "Next 7 days" and 0 <= days <= 7)
                     or (due == "Next 30 days" and 0 <= days <= 30)))

    keys = {
        "Priority": lambda t: (not is_open(t), -t["priority_score"], t["deadline"]),
        "Deadline": lambda t: t["deadline"],
        "Importance": lambda t: -t["importance"],
        "Effort": lambda t: -t["effort_hours"],
        "Course": lambda t: (t["course_code"], t["deadline"]),
    }
    return sorted(filter(matches, tasks), key=keys[sort_by])


def update_task(token: Optional[str], task_id: int, today: Optional[date] = None,
                prerequisite_ids: Optional[Iterable[int]] = None, **changes: Any) -> dict:
    """Change any of the editable fields and, optionally, the prerequisites."""
    user = require_permission(token, "tasks")
    current = task_repo.get(user.id, task_id)
    if not current:
        raise NotFoundError("Task not found.")
    unknown = set(changes) - EDITABLE
    if unknown:
        raise ValidationError(f"Unknown field: {', '.join(sorted(unknown))}.")
    fields = _validate({**{k: current[k] for k in EDITABLE}, **changes}, today)

    if prerequisite_ids is None:
        wanted = None
        prerequisites = dependency_repo.list_prerequisites(user.id, task_id)
    else:
        wanted = dependency_service.validate_prerequisites(
            dependency_repo.list_edges(user.id), task_id, prerequisite_ids)
        prerequisites = dependency_service.resolve_owned(user.id, wanted)
    dependency_service.check_status_rules(
        fields["status"], prerequisites, dependency_repo.list_dependents(user.id, task_id))

    task_repo.update(user.id, task_id, fields, wanted)
    return get_task(token, task_id, today)


def complete_task(token: Optional[str], task_id: int) -> dict:
    return update_task(token, task_id, status=COMPLETED)


def delete_task(token: Optional[str], task_id: int) -> None:
    user = require_permission(token, "tasks")
    task_repo.delete(user.id, task_id)
