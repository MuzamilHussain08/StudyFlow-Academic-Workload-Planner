"""FR-05 Study schedule generation.

Heuristic: earliest deadline first, prerequisites before the tasks that need
them, and never more than the day's study hours.

1. Take every open task with work left (estimate minus hours spent).
2. Put prerequisites before dependent tasks (Kahn's topological sort). Among the
   tasks that are ready, take the earliest deadline, then the higher priority
   score, then the lower ID, so the result is always the same.
3. For each task, start on the later of today and the day its last prerequisite
   finishes. Fill each day up to the deadline with the smallest of: free study
   time that day, work left, and the preferred session length.
4. If the task does not fit before its deadline, give its hours back and report
   the task with the reason. The hours are then free for later tasks.
5. A task whose prerequisite could not be scheduled is reported as well.

Every open task therefore ends up in the schedule or in the "could not be
scheduled" list. A dependent task may start on the day its prerequisite
finishes; ``position`` records the order of work within that day.
"""
from __future__ import annotations

import heapq
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Iterable, Mapping, Optional

from src.auth.authorization import require_permission
from src.repositories import dependency_repo, schedule_repo, task_repo, user_repo
from src.services import availability_service
from src.services.priority_service import calculate_priority
from src.utils import capacity_for, fmt_day, fmt_hours, is_open, remaining_effort, to_date

EPS = 0.005


@dataclass
class Schedule:
    allocations: list[dict] = field(default_factory=list)    # one row per task and day
    unschedulable: list[dict] = field(default_factory=list)  # one row per task, with a reason
    generated_at: Optional[str] = None
    is_current: bool = True      # False when the data changed after it was generated

    def hours_by_day(self) -> dict[date, float]:
        totals: dict[date, float] = defaultdict(float)
        for a in self.allocations:
            totals[a["date"]] += a["hours"]
        return {day: round(hours, 2) for day, hours in totals.items()}

    def signature(self) -> set[tuple]:
        """What makes two schedules the same, ignoring when they were generated."""
        return ({(a["task_id"], a["date"], a["hours"]) for a in self.allocations}
                | {(u["task_id"], u["reason"], u["remaining"]) for u in self.unschedulable})


def work_order(tasks: Mapping[int, Mapping], needs: Mapping[int, set[int]]) -> list[int]:
    """Kahn's algorithm with a heap ordered by (deadline, -priority, id)."""
    def key(task_id: int):
        t = tasks[task_id]
        return t["deadline"], -t["priority_score"], task_id

    waiting = {i: len(needs[i]) for i in tasks}
    unlocks: dict[int, list[int]] = defaultdict(list)
    for task_id, prerequisites in needs.items():
        for p in prerequisites:
            unlocks[p].append(task_id)
    ready = [key(i) for i, count in waiting.items() if count == 0]
    heapq.heapify(ready)
    order = []
    while ready:
        task_id = heapq.heappop(ready)[-1]
        order.append(task_id)
        for nxt in unlocks[task_id]:
            waiting[nxt] -= 1
            if waiting[nxt] == 0:
                heapq.heappush(ready, key(nxt))
    return order


def build_schedule(tasks: Iterable[Mapping], edges: Iterable[tuple[int, int]],
                   availability: Mapping[int, float], today: Optional[date] = None,
                   session_hours: Optional[float] = None) -> Schedule:
    """Pure function: the same input always gives the same schedule."""
    today = today or date.today()
    result = Schedule()
    pending: dict[int, dict] = {}

    def report(task: Mapping, reason: str, remaining: float) -> None:
        result.unschedulable.append({
            "task_id": task["id"], "title": task["title"], "course_code": task["course_code"],
            "deadline": to_date(task["deadline"]), "remaining": remaining, "reason": reason})

    for t in tasks:
        if not is_open(t):
            continue
        if remaining_effort(t) <= EPS:
            report(t, "All estimated hours are already spent. Mark the task completed, or raise "
                      "its estimate.", 0.0)
            continue
        pending[t["id"]] = {**t, "priority_score": calculate_priority(
            t["deadline"], t["importance"], t["effort_hours"], today)}

    needs: dict[int, set[int]] = {i: set() for i in pending}
    for task_id, prerequisite_id in edges:
        if task_id in pending and prerequisite_id in pending:
            needs[task_id].add(prerequisite_id)

    free: dict[date, float] = {}
    finish: dict[int, date] = {}
    order = work_order(pending, needs)
    for position, task_id in enumerate(order):
        task = pending[task_id]
        deadline, total = to_date(task["deadline"]), remaining_effort(task)
        blocked_by = [pending[p]["title"] for p in sorted(needs[task_id]) if p not in finish]
        if deadline < today:
            report(task, f"The deadline ({fmt_day(deadline)}) has passed.", total)
            continue
        if blocked_by:
            report(task, "A prerequisite could not be scheduled: "
                   + ", ".join(f"“{b}”" for b in blocked_by) + ".", total)
            continue
        day = max([today, *(finish[p] for p in needs[task_id])])
        if day > deadline:
            report(task, f"Its prerequisites finish on {fmt_day(day)}, after this task's deadline "
                         f"({fmt_day(deadline)}).", total)
            continue

        left, plan = total, []
        while day <= deadline and left > EPS:
            room = free.setdefault(day, capacity_for(day, availability))
            hours = round(min(room, left, session_hours or room), 2)
            if hours > EPS:
                left = round(left - hours, 2)
                plan.append((day, hours, left))
            day += timedelta(days=1)
        if left > EPS:
            report(task, f"It needs {fmt_hours(total)}, but only {fmt_hours(total - left)} is free "
                         f"before the deadline ({fmt_day(deadline)}).", total)
            continue

        for day, hours, left_after in plan:
            free[day] = round(free[day] - hours, 2)
            result.allocations.append({
                "date": day, "task_id": task_id, "title": task["title"],
                "course_code": task["course_code"], "hours": hours, "remaining": left_after,
                "deadline": deadline, "priority_score": task["priority_score"],
                "position": position})
        finish[task_id] = plan[-1][0]

    for task_id in sorted(set(pending) - set(order)):  # impossible while FR-06 is enforced
        report(pending[task_id], "It is part of a circular chain of prerequisites.",
               remaining_effort(pending[task_id]))
    result.allocations.sort(key=lambda a: (a["date"], a["position"]))
    return result


# --------------------------------------------------------- protected service

def _build_for(user_id: int, today: Optional[date]) -> Schedule:
    return build_schedule(task_repo.list_for_user(user_id), dependency_repo.list_edges(user_id),
                          availability_service.load(user_id), today,
                          user_repo.get_by_id(user_id)["preferred_session_hours"])


def generate_schedule(token: Optional[str], today: Optional[date] = None) -> Schedule:
    """Build a schedule from the current data and save it, replacing the old one."""
    user = require_permission(token, "schedule")
    schedule = _build_for(user.id, today)
    schedule.generated_at = datetime.now().isoformat(timespec="seconds")
    rows = [{"task_id": a["task_id"], "position": a["position"],
             "scheduled_date": a["date"].isoformat(), "allocated_hours": a["hours"],
             "remaining_after": a["remaining"], "reason": None} for a in schedule.allocations]
    rows += [{"task_id": u["task_id"], "position": n, "scheduled_date": None,
              "allocated_hours": 0, "remaining_after": u["remaining"], "reason": u["reason"]}
             for n, u in enumerate(schedule.unschedulable)]
    schedule_repo.replace(user.id, rows, schedule.generated_at)
    return schedule


def get_saved_schedule(token: Optional[str], today: Optional[date] = None) -> Optional[Schedule]:
    """The last generated schedule, or ``None`` if there is none.

    ``is_current`` is worked out by building the schedule again in memory and
    comparing, so any change to tasks, prerequisites or study hours is noticed.
    """
    user = require_permission(token, "schedule")
    rows = schedule_repo.list_for_user(user.id)
    if not rows:
        return None
    schedule = Schedule(generated_at=rows[0]["generated_at"])
    for r in rows:
        common = {"task_id": r["task_id"], "title": r["title"], "course_code": r["course_code"],
                  "deadline": to_date(r["deadline"]), "remaining": r["remaining_after"]}
        if r["scheduled_date"] is None:
            schedule.unschedulable.append({**common, "reason": r["reason"]})
        else:
            schedule.allocations.append({**common, "date": to_date(r["scheduled_date"]),
                                         "hours": r["allocated_hours"], "position": r["position"],
                                         "priority_score": r["priority_score"]})
    schedule.is_current = schedule.signature() == _build_for(user.id, today).signature()
    return schedule
