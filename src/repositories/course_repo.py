"""Course persistence. Every query is filtered by ``user_id`` (NFR-08)."""
from __future__ import annotations

import sqlite3
from typing import Optional

from src.database.db import get_connection
from src.exceptions import DuplicateError, NotFoundError

_DUPLICATE = "You already have a course with this code."
_SELECT = """
    SELECT c.*,
           COUNT(t.id) AS task_count,
           COALESCE(SUM(t.status = 'Completed'), 0) AS completed_count
    FROM courses c
    LEFT JOIN tasks t ON t.course_id = c.id AND t.user_id = c.user_id
    WHERE c.user_id = ?
"""


def create(user_id: int, name: str, code: str) -> int:
    try:
        with get_connection() as conn:
            cur = conn.execute("INSERT INTO courses (user_id, name, code) VALUES (?, ?, ?)",
                               (user_id, name, code))
            return int(cur.lastrowid)
    except sqlite3.IntegrityError as exc:
        raise DuplicateError(_DUPLICATE) from exc


def list_for_user(user_id: int) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(_SELECT + " GROUP BY c.id ORDER BY c.code", (user_id,)).fetchall()
        return [dict(r) for r in rows]


def get(user_id: int, course_id: int) -> Optional[dict]:
    with get_connection() as conn:
        row = conn.execute(_SELECT + " AND c.id = ? GROUP BY c.id",
                           (user_id, course_id)).fetchone()
        return dict(row) if row else None


def update(user_id: int, course_id: int, name: str, code: str) -> None:
    try:
        with get_connection() as conn:
            cur = conn.execute("UPDATE courses SET name = ?, code = ? WHERE id = ? AND user_id = ?",
                               (name, code, course_id, user_id))
            if cur.rowcount == 0:
                raise NotFoundError("Course not found.")
    except sqlite3.IntegrityError as exc:
        raise DuplicateError(_DUPLICATE) from exc


def delete(user_id: int, course_id: int) -> None:
    """Delete a course. Its tasks and their links go with it (ON DELETE CASCADE)."""
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM courses WHERE id = ? AND user_id = ?", (course_id, user_id))
        if cur.rowcount == 0:
            raise NotFoundError("Course not found.")
