"""Task persistence. Every query is filtered by ``user_id`` (NFR-08)."""
from __future__ import annotations

import sqlite3
from typing import Any, Mapping, Optional, Sequence

from src.database.db import get_connection
from src.exceptions import NotFoundError
from src.repositories import dependency_repo

_SELECT = """
    SELECT t.*, c.name AS course_name, c.code AS course_code
    FROM tasks t JOIN courses c ON c.id = t.course_id AND c.user_id = t.user_id
    WHERE t.user_id = ?
"""
FIELDS = ("course_id", "title", "deadline", "importance", "effort_hours",
          "hours_spent", "status", "priority_score")


def create(user_id: int, fields: Mapping[str, Any], prerequisite_ids: Sequence[int] = ()) -> int:
    """Insert a task and its prerequisite links in one transaction."""
    columns = ", ".join(FIELDS)
    marks = ", ".join("?" for _ in FIELDS)
    try:
        with get_connection() as conn:
            cur = conn.execute(f"INSERT INTO tasks (user_id, {columns}) VALUES (?, {marks})",
                               [user_id, *(fields[f] for f in FIELDS)])
            task_id = int(cur.lastrowid)
            dependency_repo.replace(conn, user_id, task_id, prerequisite_ids)
            return task_id
    except sqlite3.IntegrityError as exc:
        if "FOREIGN KEY" not in str(exc):
            raise
        raise NotFoundError("Course not found.") from exc


def list_for_user(user_id: int) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(_SELECT + " ORDER BY t.deadline, t.id", (user_id,)).fetchall()
        return [dict(r) for r in rows]


def get(user_id: int, task_id: int) -> Optional[dict]:
    with get_connection() as conn:
        row = conn.execute(_SELECT + " AND t.id = ?", (user_id, task_id)).fetchone()
        return dict(row) if row else None


def update(user_id: int, task_id: int, fields: Mapping[str, Any],
           prerequisite_ids: Optional[Sequence[int]] = None) -> None:
    """Update the given columns and, if supplied, replace the prerequisites."""
    names = [f for f in FIELDS if f in fields]   # only known column names reach the SQL
    assignments = "".join(f"{n} = ?, " for n in names)
    try:
        with get_connection() as conn:
            cur = conn.execute(
                f"UPDATE tasks SET {assignments}updated_at = datetime('now') "
                "WHERE id = ? AND user_id = ?",
                [*(fields[n] for n in names), task_id, user_id])
            if cur.rowcount == 0:
                raise NotFoundError("Task not found.")
            if prerequisite_ids is not None:
                dependency_repo.replace(conn, user_id, task_id, prerequisite_ids)
    except sqlite3.IntegrityError as exc:
        if "FOREIGN KEY" not in str(exc):
            raise
        raise NotFoundError("Course not found.") from exc


def save_priorities(user_id: int, scores: Mapping[int, float]) -> None:
    """Store refreshed priority scores (urgency changes as days pass)."""
    with get_connection() as conn:
        conn.executemany("UPDATE tasks SET priority_score = ? WHERE id = ? AND user_id = ?",
                         [(score, task_id, user_id) for task_id, score in scores.items()])


def delete(user_id: int, task_id: int) -> None:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM tasks WHERE id = ? AND user_id = ?", (task_id, user_id))
        if cur.rowcount == 0:
            raise NotFoundError("Task not found.")
