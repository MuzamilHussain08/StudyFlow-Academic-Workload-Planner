"""FR-09, FR-10 and NFR-08: roles, ownership and data isolation."""
import sqlite3

import pytest

from src.auth import authorization
from src.auth.auth_service import get_current_user
from src.database.db import get_connection
from src.exceptions import NotFoundError, PermissionDeniedError
from src.repositories import course_repo, dependency_repo, task_repo
from src.services import (
    analytics_service,
    availability_service,
    conflict_service,
    course_service,
    dependency_service,
    schedule_service,
    task_service,
    workload_service,
)
from tests.conftest import TODAY, day, every_day


@pytest.fixture
def task(add_task):
    return add_task("Alice's task", effort=6)


def test_student_can_use_every_student_feature(alice, task):
    assert course_service.list_courses(alice) and task_service.list_tasks(alice)
    assert availability_service.get_availability(alice)
    assert workload_service.get_workload(alice, TODAY, day(6), TODAY).days
    assert schedule_service.generate_schedule(alice, TODAY).allocations
    assert analytics_service.get_analytics(alice, TODAY).total == 1


def test_action_outside_the_role_is_denied(alice, monkeypatch):
    monkeypatch.setitem(authorization.PERMISSIONS, "student", frozenset({"courses"}))
    assert course_service.list_courses(alice) == []
    with pytest.raises(PermissionDeniedError):
        task_service.list_tasks(alice)


def test_other_user_cannot_read_courses(bob, course):
    assert course_service.list_courses(bob) == []
    with pytest.raises(NotFoundError):
        course_service.get_course(bob, course["id"])


def test_other_user_cannot_change_or_delete_courses(alice, bob, course):
    with pytest.raises(NotFoundError):
        course_service.update_course(bob, course["id"], "Hacked", "X1")
    with pytest.raises(NotFoundError):
        course_service.delete_course(bob, course["id"])
    assert course_service.get_course(alice, course["id"])["name"] == course["name"]


def test_other_user_cannot_read_tasks(bob, task):
    assert task_service.list_tasks(bob) == []
    for read in (task_service.get_task, dependency_service.get_prerequisites,
                 dependency_service.get_dependents):
        with pytest.raises(NotFoundError):
            read(bob, task["id"])


def test_other_user_cannot_change_or_delete_tasks(alice, bob, task):
    with pytest.raises(NotFoundError):
        task_service.update_task(bob, task["id"], title="Hacked")
    with pytest.raises(NotFoundError):
        task_service.complete_task(bob, task["id"])
    with pytest.raises(NotFoundError):
        task_service.delete_task(bob, task["id"])
    assert task_service.get_task(alice, task["id"], TODAY) == task


def test_task_cannot_be_put_in_another_users_course(alice, bob, course, task):
    with pytest.raises(NotFoundError):
        task_service.create_task(bob, course["id"], "Intruder", day(3), 3, 2)
    own = course_service.create_course(bob, "Databases", "CSC2203")
    with pytest.raises(NotFoundError):
        task_service.update_task(alice, task["id"], course_id=own["id"])


def test_cross_user_dependency_is_rejected(alice, bob, task):
    own = course_service.create_course(bob, "Databases", "CSC2203")
    with pytest.raises(NotFoundError):
        task_service.create_task(bob, own["id"], "Bob's task", day(3), 3, 2,
                                 prerequisite_ids=[task["id"]])
    bobs = task_service.create_task(bob, own["id"], "Bob's task", day(3), 3, 2)
    for token, task_id, other in ((bob, bobs["id"], task["id"]), (alice, task["id"], bobs["id"])):
        with pytest.raises(NotFoundError):
            dependency_service.set_prerequisites(token, task_id, [other])


def test_errors_do_not_reveal_other_users_records(bob, course):
    messages = []
    for course_id in (course["id"], 9999):
        with pytest.raises(NotFoundError) as error:
            course_service.get_course(bob, course_id)
        messages.append(str(error.value))
    assert messages[0] == messages[1]


def test_calculated_data_is_isolated(alice, bob, task):
    schedule_service.generate_schedule(alice, TODAY)
    availability_service.set_availability(alice, every_day(9))
    assert schedule_service.get_saved_schedule(bob, TODAY) is None
    assert availability_service.get_availability(bob) == every_day(3)
    assert workload_service.get_workload(bob, TODAY, day(6), TODAY).total_planned == 0
    assert conflict_service.get_conflicts(bob, TODAY) == []
    assert analytics_service.get_analytics(bob, TODAY).total == 0


def test_generating_a_schedule_keeps_the_other_users_schedule(alice, bob, task):
    schedule_service.generate_schedule(alice, TODAY)
    schedule_service.generate_schedule(bob, TODAY)
    assert schedule_service.get_saved_schedule(alice, TODAY).allocations


def test_both_users_can_use_the_same_course_code(bob, course):
    assert course_service.create_course(bob, "Software Engineering", course["code"])["id"] != course["id"]


def test_repositories_check_ownership_without_the_services(bob, course, task):
    bob_id = get_current_user(bob).id
    assert course_repo.get(bob_id, course["id"]) is None
    assert task_repo.get(bob_id, task["id"]) is None
    for action in (lambda: course_repo.update(bob_id, course["id"], "X", "X"),
                   lambda: course_repo.delete(bob_id, course["id"]),
                   lambda: task_repo.update(bob_id, task["id"], {"title": "X"}),
                   lambda: task_repo.delete(bob_id, task["id"]),
                   lambda: dependency_repo.set_prerequisites(bob_id, task["id"], [task["id"] + 1])):
        with pytest.raises(NotFoundError):
            action()


def test_database_itself_refuses_cross_user_links(bob, course, task):
    bob_id = get_current_user(bob).id
    for sql, values in (
        ("INSERT INTO tasks (user_id, course_id, title, deadline, importance, effort_hours, "
         "priority_score) VALUES (?, ?, 'x', '2027-01-01', 3, 1, 0)", (bob_id, course["id"])),
        ("INSERT INTO scheduled_tasks (user_id, task_id, position, scheduled_date, allocated_hours, "
         "remaining_after, generated_at) VALUES (?, ?, 0, '2027-01-01', 1, 0, 'now')",
         (bob_id, task["id"])),
    ):
        with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
            with get_connection() as conn:
                conn.execute(sql, values)
