"""SQLite connection handling and schema creation."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from src.config import get_settings

SCHEMA_FILE = Path(__file__).with_name("schema.sql")


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    """One transaction: commit on success, roll back on any error, always close."""
    path = get_settings().database_path
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")   # off by default in SQLite
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> Path:
    """Create any missing tables. Safe to call on every start."""
    with get_connection() as conn:
        conn.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))
    return get_settings().database_path
