"""Shared fixtures.

Every test gets its own empty SQLite file inside pytest's ``tmp_path``. The
demonstration database is never opened, and a session-wide check proves that
its content did not change.
"""
from __future__ import annotations

import hashlib
import os
import secrets
from datetime import date, timedelta

import bcrypt
import pytest

from src.config import BASE_DIR, DEFAULT_DATABASE_NAME, get_settings
from src.database.db import init_db

DEMO_DATABASE = BASE_DIR / DEFAULT_DATABASE_NAME
# CI supplies a test-only value through JWT_SECRET. Locally a throwaway one is made.
TEST_SECRET = os.environ.get("CI_JWT_SECRET") or secrets.token_hex(32)
PASSWORD = "Passw0rd123"
TODAY = date(2027, 3, 1)  # a Monday; the logic tests never depend on the real date
_real_gensalt = bcrypt.gensalt


def day(offset: int) -> date:
    return TODAY + timedelta(days=offset)


def _fingerprint() -> str | None:
    if not DEMO_DATABASE.exists():
        return None
    return hashlib.sha256(DEMO_DATABASE.read_bytes()).hexdigest()


@pytest.fixture(scope="session", autouse=True)
def demo_database_untouched():
    before = _fingerprint()
    yield
    assert _fingerprint() == before, "The tests changed the demonstration database"


@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_PATH", str(path))
    monkeypatch.setenv("JWT_SECRET", TEST_SECRET)
    monkeypatch.setenv("JWT_ALGORITHM", "HS256")
    monkeypatch.setenv("JWT_EXPIRATION_HOURS", "1")
    # Four rounds instead of twelve: still real bcrypt, only faster.
    monkeypatch.setattr(bcrypt, "gensalt", lambda: _real_gensalt(rounds=4))
    assert get_settings().database_path == path != DEMO_DATABASE
    init_db()
    return path


@pytest.fixture
def sign_up():
    """Register and log in a student. Returns the token."""
    from src.auth import auth_service

    def _sign_up(name: str) -> str:
        email = f"{name.lower()}@example.com"
        auth_service.register(name, email, PASSWORD, PASSWORD)
        return auth_service.login(email, PASSWORD)[0]
    return _sign_up


@pytest.fixture
def alice(sign_up) -> str:
    return sign_up("Alice")


@pytest.fixture
def bob(sign_up) -> str:
    return sign_up("Bob")


@pytest.fixture
def course(alice) -> dict:
    from src.services import course_service
    return course_service.create_course(alice, "Software Engineering", "CSC3109")


@pytest.fixture
def add_task(alice, course):
    """Create a task for Alice with sensible defaults."""
    from src.services import task_service

    def _add(title: str = "Task", due: int = 10, importance: int = 3, effort: float = 4, **more):
        return task_service.create_task(alice, course["id"], title, day(due), importance, effort,
                                        today=TODAY, **more)
    return _add


def make_task(task_id: int, due: int = 10, effort: float = 4, status: str = "Pending",
              spent: float = 0, importance: int = 3) -> dict:
    """A plain dictionary shaped like a task row, for testing pure functions."""
    return {"id": task_id, "title": f"Task {task_id}", "course_id": 1, "course_code": "CSC1",
            "course_name": "Course", "deadline": day(due).isoformat(), "importance": importance,
            "effort_hours": effort, "hours_spent": spent, "status": status, "priority_score": 0.0}


def every_day(hours: float) -> dict[int, float]:
    return dict.fromkeys(range(7), hours)
