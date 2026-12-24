"""FR-06 Task dependencies.

* A task may have any number of prerequisites, all owned by the same user.
* A task cannot depend on itself.
* Circular chains are rejected with a depth-first search (DFS).
* A task cannot be completed while a prerequisite is incomplete.
* A completed prerequisite cannot be reopened while a completed task needs it.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Iterable, Mapping, Optional

from src.auth.authorization import require_permission
from src.config import COMPLETED
from src.exceptions import DependencyError, NotFoundError
from src.repositories import dependency_repo, task_repo

Edge = tuple[int, int]  # (task_id, prerequisite_id)


# ---------------------------------------------------------------- pure logic

def find_path(edges: Iterable[Edge], start: int, target: int) -> bool:
    """DFS along prerequisite links: can ``target`` be reached from ``start``?"""
    graph: dict[int, set[int]] = defaultdict(set)
    for task_id, prerequisite_id in edges:
        graph[task_id].add(prerequisite_id)
    stack, visited = [start], set()
    while stack:
        node = stack.pop()
        if node == target:
            return True
        if node not in visited:
            visited.add(node)
            stack.extend(graph[node] - visited)
    return False


def validate_prerequisites(edges: Iterable[Edge], task_id: int,
                           prerequisite_ids: Iterable[int]) -> list[int]:
    """Check a full set of prerequisites for ``task_id`` and return it without repeats.

    Adding "task needs P" closes a circle exactly when P already needs the task,
    directly or through other tasks. The DFS looks for that path.
    """
    wanted = list(dict.fromkeys(int(p) for p in prerequisite_ids))
    if task_id in wanted:
        raise DependencyError("A task cannot be its own prerequisite.")
    other_edges = [e for e in edges if e[0] != task_id]
    for prerequisite_id in wanted:
        if find_path(other_edges, prerequisite_id, task_id):
            raise DependencyError(
                "This prerequisite would create a circular chain, so neither task could be finished.")
    return wanted


def incomplete(prerequisites: Iterable[Mapping]) -> list[Mapping]:
    return [p for p in prerequisites if p["status"] != COMPLETED]


def check_status_rules(status: str, prerequisites: Iterable[Mapping],
                       dependents: Iterable[Mapping]) -> None:
    """Raise if ``status`` conflicts with the tasks before or after this one."""
    if status == COMPLETED:
        blocking = incomplete(prerequisites)
        if blocking:
            raise DependencyError("Complete the prerequisites first: " + _titles(blocking) + ".")
    else:
        done = [d for d in dependents if d["status"] == COMPLETED]
        if done:
            raise DependencyError(
                "This task cannot be reopened because completed work depends on it: "
                + _titles(done) + ".")


def _titles(tasks: Iterable[Mapping]) -> str:
    return ", ".join(f"“{t['title']}”" for t in tasks)


def all_prerequisites(edges: Iterable[Edge], task_id: int) -> set[int]:
    """Direct and indirect prerequisites of a task."""
    graph: dict[int, set[int]] = defaultdict(set)
    for task, prerequisite in edges:
        graph[task].add(prerequisite)
    found: set[int] = set()
    stack = list(graph[task_id])
    while stack:
        node = stack.pop()
        if node not in found:
            found.add(node)
            stack.extend(graph[node])
    return found - {task_id}


# --------------------------------------------------------- protected service

def resolve_owned(user_id: int, task_ids: Iterable[int]) -> list[dict]:
    """Load the prerequisite tasks. Another user's task counts as not found."""
    tasks = []
    for task_id in task_ids:
        task = task_repo.get(user_id, int(task_id))
        if not task:
            raise NotFoundError("Task not found.")
        tasks.append(task)
    return tasks


def set_prerequisites(token: Optional[str], task_id: int, prerequisite_ids: Iterable[int]) -> None:
    """Replace the prerequisites of a task."""
    user = require_permission(token, "tasks")
    task = task_repo.get(user.id, task_id)
    if not task:
        raise NotFoundError("Task not found.")
    wanted = validate_prerequisites(dependency_repo.list_edges(user.id), task_id, prerequisite_ids)
    prerequisites = resolve_owned(user.id, wanted)
    if task["status"] == COMPLETED:
        check_status_rules(COMPLETED, prerequisites, [])
    dependency_repo.set_prerequisites(user.id, task_id, wanted)


def get_prerequisites(token: Optional[str], task_id: int) -> list[dict]:
    user = require_permission(token, "tasks")
    resolve_owned(user.id, [task_id])
    return dependency_repo.list_prerequisites(user.id, task_id)


def get_dependents(token: Optional[str], task_id: int) -> list[dict]:
    user = require_permission(token, "tasks")
    resolve_owned(user.id, [task_id])
    return dependency_repo.list_dependents(user.id, task_id)


def get_prerequisite_map(token: Optional[str]) -> dict[int, list[int]]:
    """``{task_id: [prerequisite_id, ...]}`` for all of the user's tasks."""
    user = require_permission(token, "tasks")
    result: dict[int, list[int]] = defaultdict(list)
    for task_id, prerequisite_id in dependency_repo.list_edges(user.id):
        result[task_id].append(prerequisite_id)
    return dict(result)
