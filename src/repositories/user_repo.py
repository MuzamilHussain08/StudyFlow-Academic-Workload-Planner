"""User persistence. Rows are looked up by the user's own ID or email only."""
from __future__ import annotations

import sqlite3
from typing import Optional

from src.database.db import get_connection
from src.exceptions import DuplicateError


def create(name: str, email: str, password_hash: str, role: str) -> int:
    try:
        with get_connection() as conn:
            cur = conn.execute(
                "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
                (name, email, password_hash, role))
            return int(cur.lastrowid)
    except sqlite3.IntegrityError as exc:
        if "UNIQUE" not in str(exc):
            raise
        raise DuplicateError("An account with this email already exists. Log in instead.") from exc


def get_by_email(email: str) -> Optional[dict]:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        return dict(row) if row else None


def get_by_id(user_id: int) -> Optional[dict]:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return dict(row) if row else None


def set_preferred_session(user_id: int, hours: Optional[float]) -> None:
    with get_connection() as conn:
        conn.execute("UPDATE users SET preferred_session_hours = ? WHERE id = ?", (hours, user_id))


def delete(user_id: int) -> None:
    """Remove a user and, through ON DELETE CASCADE, everything they own."""
    with get_connection() as conn:
        conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
