"""Demonstration data. Uses the temporary database like every other test."""
from collections import Counter

from src.auth import auth_service
from src.database import seed
from src.database.db import get_connection
from src.services import (
    conflict_service,
    course_service,
    dependency_service,
    schedule_service,
    task_service,
)
from tests.conftest import TODAY


def login(number):
    return auth_service.login(f"demo{number}@test.com", "Demo1234")[0]


def count(table):
    with get_connection() as conn:
        return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def test_seed_matches_the_brief():
    seed.seed(TODAY)
    assert count("users") == 2
    for number in (1, 2):
        token = login(number)
        courses = course_service.list_courses(token)
        assert 6 <= len(courses) <= 7
        assert all(8 <= c["task_count"] <= 12 for c in courses)
        tasks = task_service.list_tasks(token, TODAY)
        assert set(Counter(t["status"] for t in tasks)) == {"Pending", "In-Progress", "Completed"}
        assert len({t["deadline"] for t in tasks}) > 20
        assert len(dependency_service.get_prerequisite_map(token)) >= 5


def test_seed_demonstrates_every_conflict_and_unschedulable_work():
    seed.seed(TODAY)
    token = login(1)
    found = {c.type for c in conflict_service.get_conflicts(token, TODAY)}
    assert found == set(conflict_service.CONFLICT_TYPES)
    schedule = schedule_service.generate_schedule(token, TODAY)
    assert schedule.allocations and len(schedule.unschedulable) >= 3


def test_seed_twice_adds_nothing_and_keeps_user_changes(alice, course):
    seed.seed(TODAY)
    course_service.create_course(login(1), "My own course", "OWN1")
    before = {t: count(t) for t in ("users", "courses", "tasks", "task_dependencies")}
    assert set(seed.seed(TODAY).values()) == {None}
    assert before == {t: count(t) for t in before}


def test_refresh_replaces_only_the_demo_accounts(alice, course):
    seed.seed(TODAY)
    course_service.create_course(login(1), "My own course", "OWN1")
    seed.seed(TODAY, refresh_demo=True)
    assert count("users") == 3
    assert "OWN1" not in {c["code"] for c in course_service.list_courses(login(1))}
    assert [c["id"] for c in course_service.list_courses(alice)] == [course["id"]]
