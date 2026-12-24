"""Prerequisite links. Every query is filtered by ``user_id`` (NFR-08).

A link ``(task_id, prerequisite_id)`` means: the task needs the prerequisite.
"""
from __future__ import annotations

import sqlite3
from typing import Iterable

from src.database.db import get_connection
from src.exceptions import NotFoundError


def replace(conn: sqlite3.Connection, user_id: int, task_id: int,
            prerequisite_ids: Iterable[int]) -> None:
    """Set a task's prerequisites inside an already open transaction.

    ``task_repo`` calls this so a task and its links are saved together or not
    at all. The composite foreign keys reject a task owned by another user.
    """
    conn.execute("DELETE FROM task_dependencies WHERE task_id = ? AND user_id = ?",
                 (task_id, user_id))
    try:
        conn.executemany(
            "INSERT INTO task_dependencies (user_id, task_id, prerequisite_id) VALUES (?, ?, ?)",
            [(user_id, task_id, pid) for pid in prerequisite_ids])
    except sqlite3.IntegrityError as exc:
        raise NotFoundError("Task not found.") from exc


def set_prerequisites(user_id: int, task_id: int, prerequisite_ids: Iterable[int]) -> None:
    with get_connection() as conn:
        replace(conn, user_id, task_id, prerequisite_ids)


def list_edges(user_id: int) -> list[tuple[int, int]]:
    with get_connection() as conn:
        rows = conn.execute("SELECT task_id, prerequisite_id FROM task_dependencies "
                            "WHERE user_id = ? ORDER BY task_id, prerequisite_id",
                            (user_id,)).fetchall()
        return [(r["task_id"], r["prerequisite_id"]) for r in rows]


def _linked(user_id: int, task_id: int, match: str, other: str) -> list[dict]:
    # match/other are the two fixed column names below, never user input
    with get_connection() as conn:
        rows = conn.execute(
            f"""SELECT t.id, t.title, t.status, t.deadline
                FROM task_dependencies d
                JOIN tasks t ON t.id = d.{other} AND t.user_id = d.user_id
                WHERE d.user_id = ? AND d.{match} = ? ORDER BY t.deadline, t.id""",
            (user_id, task_id)).fetchall()
        return [dict(r) for r in rows]


def list_prerequisites(user_id: int, task_id: int) -> list[dict]:
    return _linked(user_id, task_id, "task_id", "prerequisite_id")


def list_dependents(user_id: int, task_id: int) -> list[dict]:
    return _linked(user_id, task_id, "prerequisite_id", "task_id")
