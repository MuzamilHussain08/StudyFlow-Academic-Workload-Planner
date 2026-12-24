"""The saved study schedule. Every query is filtered by ``user_id``."""
from __future__ import annotations

from typing import Iterable, Mapping

from src.database.db import get_connection


def replace(user_id: int, rows: Iterable[Mapping], generated_at: str) -> None:
    """Swap the old schedule for a new one in a single transaction."""
    with get_connection() as conn:
        conn.execute("DELETE FROM scheduled_tasks WHERE user_id = ?", (user_id,))
        conn.executemany(
            """INSERT INTO scheduled_tasks (user_id, task_id, position, scheduled_date,
                   allocated_hours, remaining_after, reason, generated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            [(user_id, r["task_id"], r["position"], r["scheduled_date"], r["allocated_hours"],
              r["remaining_after"], r["reason"], generated_at) for r in rows])


def list_for_user(user_id: int) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """SELECT s.*, t.title, t.deadline, t.status, t.priority_score,
                      c.code AS course_code, c.name AS course_name
               FROM scheduled_tasks s
               JOIN tasks t ON t.id = s.task_id AND t.user_id = s.user_id
               JOIN courses c ON c.id = t.course_id AND c.user_id = t.user_id
               WHERE s.user_id = ? ORDER BY s.scheduled_date, s.position""",
            (user_id,)).fetchall()
        return [dict(r) for r in rows]
