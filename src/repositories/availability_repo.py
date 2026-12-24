"""Study hours per weekday. Every query is filtered by ``user_id``."""
from __future__ import annotations

from typing import Mapping

from src.database.db import get_connection


def get(user_id: int) -> dict[int, float]:
    with get_connection() as conn:
        rows = conn.execute("SELECT weekday, hours FROM study_availability WHERE user_id = ?",
                            (user_id,)).fetchall()
        return {r["weekday"]: float(r["hours"]) for r in rows}


def save(user_id: int, hours_by_weekday: Mapping[int, float]) -> None:
    with get_connection() as conn:
        conn.executemany(
            """INSERT INTO study_availability (user_id, weekday, hours) VALUES (?, ?, ?)
               ON CONFLICT (user_id, weekday) DO UPDATE SET hours = excluded.hours""",
            [(user_id, day, hours) for day, hours in hours_by_weekday.items()])
