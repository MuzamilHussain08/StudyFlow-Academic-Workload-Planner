"""FR-04 Deadline and conflict detection. Completed tasks are ignored.

1. Overloaded day          a day in the next 14 has more planned work (FR-03)
                           than study hours.
                           High when over 150 % of capacity, otherwise Medium.
2. Deadlines close together three or more tasks due within two days of each other.
                           High when they need more hours than are left before
                           the last of those deadlines, Medium when they need
                           more than half of those hours, otherwise Low.
3. Not enough time         a task needs more hours than are left before its
                           deadline, or is already overdue. Always High.
4. Prerequisite conflict   a prerequisite is due after the task that needs it
                           (Medium), or the task and all its unfinished
                           prerequisites need more hours than are left before the
                           task's deadline (High).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable, Mapping, Optional

from src.auth.authorization import require_permission
from src.config import CLUSTER_MIN_TASKS, CLUSTER_WINDOW_DAYS, CONFLICT_LOOKAHEAD_DAYS
from src.repositories import dependency_repo, task_repo
from src.services import availability_service
from src.services.dependency_service import all_prerequisites
from src.services.workload_service import analyse, daily_shares
from src.utils import capacity_between, fmt_day, fmt_hours, is_open, remaining_effort, to_date

OVERLOADED_DAY = "Overloaded day"
DEADLINE_CLUSTER = "Deadlines close together"
NOT_ENOUGH_TIME = "Not enough time"
PREREQUISITE_CONFLICT = "Prerequisite conflict"
CONFLICT_TYPES = (OVERLOADED_DAY, DEADLINE_CLUSTER, NOT_ENOUGH_TIME, PREREQUISITE_CONFLICT)
HIGH, MEDIUM, LOW = SEVERITIES = ("High", "Medium", "Low")


@dataclass(frozen=True)
class Conflict:
    type: str
    severity: str
    day: date
    explanation: str
    suggestion: str
    task_ids: tuple[int, ...]
    task_titles: tuple[str, ...]


def _conflict(kind: str, severity: str, day: date, tasks: Iterable[Mapping],
              explanation: str, suggestion: str) -> Conflict:
    tasks = list(tasks)
    return Conflict(kind, severity, day, explanation, suggestion,
                    tuple(t["id"] for t in tasks), tuple(t["title"] for t in tasks))


def overloaded_days(tasks: list[Mapping], availability: Mapping[int, float],
                    today: date) -> list[Conflict]:
    end = today + timedelta(days=CONFLICT_LOOKAHEAD_DAYS - 1)
    by_id = {t["id"]: t for t in tasks}
    shares = daily_shares(tasks, today)
    found = []
    for d in analyse(tasks, availability, today, end, today).overloaded_days:
        largest_first = sorted(shares[d.day], key=lambda i: -shares[d.day][i])
        found.append(_conflict(
            OVERLOADED_DAY, HIGH if d.planned > 1.5 * d.available else MEDIUM, d.day,
            [by_id[i] for i in largest_first],
            f"{fmt_day(d.day)} has {fmt_hours(d.planned)} of planned work but only "
            f"{fmt_hours(d.available)} of study time.",
            f"Move at least {fmt_hours(d.planned - d.available)} to another day, starting with "
            f"“{by_id[largest_first[0]]['title']}”, or add study hours."))
    return found


def deadline_clusters(tasks: list[Mapping], availability: Mapping[int, float],
                      today: date) -> list[Conflict]:
    upcoming = sorted((t for t in tasks if to_date(t["deadline"]) >= today),
                      key=lambda t: (t["deadline"], t["id"]))
    found, start = [], 0
    while start < len(upcoming):
        first = to_date(upcoming[start]["deadline"])
        group = [t for t in upcoming[start:]
                 if (to_date(t["deadline"]) - first).days <= CLUSTER_WINDOW_DAYS]
        if len(group) < CLUSTER_MIN_TASKS:
            start += 1
            continue
        start += len(group)
        last = to_date(group[-1]["deadline"])
        needed = sum(remaining_effort(t) for t in group)
        available = capacity_between(today, last, availability)
        when = f"on {fmt_day(first)}" if first == last else (
            f"between {fmt_day(first)} and {fmt_day(last)}")
        found.append(_conflict(
            DEADLINE_CLUSTER,
            HIGH if needed > available else MEDIUM if needed > available / 2 else LOW, first, group,
            f"{len(group)} tasks are due {when}. Together they need {fmt_hours(needed)}; "
            f"{fmt_hours(available)} of study time is left before then.",
            "Start the longest task early so the work does not all land on the last days."))
    return found


def not_enough_time(tasks: list[Mapping], availability: Mapping[int, float],
                    today: date) -> list[Conflict]:
    found = []
    for t in tasks:
        needed, deadline = remaining_effort(t), to_date(t["deadline"])
        if deadline < today:
            days = (today - deadline).days
            found.append(_conflict(
                NOT_ENOUGH_TIME, HIGH, deadline, [t],
                f"“{t['title']}” is {days} day{'s' if days != 1 else ''} overdue with "
                f"{fmt_hours(needed)} of work left.",
                "Ask for an extension and set the new deadline, or finish it now and mark it "
                "completed."))
            continue
        available = capacity_between(today, deadline, availability)
        if needed > available:
            found.append(_conflict(
                NOT_ENOUGH_TIME, HIGH, deadline, [t],
                f"“{t['title']}” needs {fmt_hours(needed)} but only {fmt_hours(available)} of "
                f"study time is left before {fmt_day(deadline)}.",
                f"Add {fmt_hours(needed - available)} of study time before the deadline, or reduce "
                "the scope of the task."))
    return found


def prerequisite_conflicts(tasks: list[Mapping], edges: list[tuple[int, int]],
                           availability: Mapping[int, float], today: date) -> list[Conflict]:
    by_id = {t["id"]: t for t in tasks}  # open tasks only
    found = []
    for task in tasks:
        deadline = to_date(task["deadline"])
        chain = [by_id[i] for i in sorted(all_prerequisites(edges, task["id"])) if i in by_id]
        if not chain or deadline < today:
            continue  # an overdue task is already reported as "Not enough time"
        needed = remaining_effort(task) + sum(remaining_effort(p) for p in chain)
        available = capacity_between(today, deadline, availability)
        late = [p for p in chain if to_date(p["deadline"]) > deadline]
        if needed > available:
            found.append(_conflict(
                PREREQUISITE_CONFLICT, HIGH, deadline, [task, *chain],
                f"“{task['title']}” and its unfinished prerequisites need {fmt_hours(needed)}, but "
                f"only {fmt_hours(available)} of study time is left before {fmt_day(deadline)}.",
                "Work on the prerequisites first and postpone less important tasks, or ask for "
                "more time."))
        elif late:
            names = ", ".join(f"“{p['title']}” (due {fmt_day(to_date(p['deadline']))})"
                              for p in late)
            found.append(_conflict(
                PREREQUISITE_CONFLICT, MEDIUM, deadline, [task, *late],
                f"“{task['title']}” is due {fmt_day(deadline)}, but it needs {names} first.",
                f"Finish the prerequisite before {fmt_day(deadline)}, even though its own deadline "
                "is later."))
    return found


def detect(tasks: Iterable[Mapping], edges: Iterable[tuple[int, int]],
           availability: Mapping[int, float], today: Optional[date] = None) -> list[Conflict]:
    """All conflicts, most severe first, then by date."""
    today = today or date.today()
    open_tasks = [t for t in tasks if is_open(t)]
    found = (overloaded_days(open_tasks, availability, today)
             + deadline_clusters(open_tasks, availability, today)
             + not_enough_time(open_tasks, availability, today)
             + prerequisite_conflicts(open_tasks, list(edges), availability, today))
    return sorted(found, key=lambda c: (SEVERITIES.index(c.severity), c.day, CONFLICT_TYPES.index(c.type)))


def get_conflicts(token: Optional[str], today: Optional[date] = None) -> list[Conflict]:
    user = require_permission(token, "workload")
    return detect(task_repo.list_for_user(user.id), dependency_repo.list_edges(user.id),
                  availability_service.load(user.id), today)
