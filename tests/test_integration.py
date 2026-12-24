"""Integration tests: complete workflows across services, repositories and SQLite."""
from datetime import date, datetime, timedelta, timezone

import pytest

from src.auth import auth_service, jwt_service
from src.exceptions import DependencyError, NotFoundError, TokenError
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
from src.services.priority_service import calculate_priority
from tests.conftest import PASSWORD, TODAY, day, every_day


def test_1_register_login_token_protected_workflow():
    auth_service.register("Hina", "hina@example.com", PASSWORD, PASSWORD)
    token, user = auth_service.login("hina@example.com", PASSWORD)
    assert jwt_service.decode_token(token)["sub"] == str(user.id)
    course_service.create_course(token, "Operating Systems", "CSC3201")
    assert [c["code"] for c in course_service.list_courses(token)] == ["CSC3201"]


def test_2_user_b_cannot_reach_user_a_records(alice, bob, course, add_task):
    task = add_task("Private")
    assert task_service.get_task(alice, task["id"])["title"] == "Private"
    for attempt in (lambda: course_service.get_course(bob, course["id"]),
                    lambda: task_service.get_task(bob, task["id"]),
                    lambda: task_service.update_task(bob, task["id"], title="Mine"),
                    lambda: task_service.delete_task(bob, task["id"]),
                    lambda: course_service.delete_course(bob, course["id"])):
        with pytest.raises(NotFoundError):
            attempt()
    assert task_service.get_task(alice, task["id"])["title"] == "Private"


# Every protected service function, called with a bad token.
PROTECTED = {
    "list_courses": lambda t: course_service.list_courses(t),
    "get_course": lambda t: course_service.get_course(t, 1),
    "create_course": lambda t: course_service.create_course(t, "Databases", "CSC2203"),
    "update_course": lambda t: course_service.update_course(t, 1, "Databases", "CSC2203"),
    "delete_course": lambda t: course_service.delete_course(t, 1),
    "list_tasks": lambda t: task_service.list_tasks(t),
    "get_task": lambda t: task_service.get_task(t, 1),
    "create_task": lambda t: task_service.create_task(t, 1, "Title", date.today(), 3, 1),
    "update_task": lambda t: task_service.update_task(t, 1, title="Title"),
    "complete_task": lambda t: task_service.complete_task(t, 1),
    "delete_task": lambda t: task_service.delete_task(t, 1),
    "set_prerequisites": lambda t: dependency_service.set_prerequisites(t, 1, []),
    "get_prerequisites": lambda t: dependency_service.get_prerequisites(t, 1),
    "get_dependents": lambda t: dependency_service.get_dependents(t, 1),
    "get_prerequisite_map": lambda t: dependency_service.get_prerequisite_map(t),
    "get_availability": lambda t: availability_service.get_availability(t),
    "set_availability": lambda t: availability_service.set_availability(t, {0: 1}),
    "get_preferred_session": lambda t: availability_service.get_preferred_session(t),
    "set_preferred_session": lambda t: availability_service.set_preferred_session(t, 1),
    "get_workload": lambda t: workload_service.get_workload(t, date.today(), date.today()),
    "get_conflicts": lambda t: conflict_service.get_conflicts(t),
    "generate_schedule": lambda t: schedule_service.generate_schedule(t),
    "get_saved_schedule": lambda t: schedule_service.get_saved_schedule(t),
    "get_analytics": lambda t: analytics_service.get_analytics(t),
}


@pytest.mark.parametrize("operation", PROTECTED)
def test_3_protected_operations_need_a_valid_token(operation, alice, add_task):
    add_task("Existing")
    user = auth_service.get_current_user(alice)
    old = datetime.now(timezone.utc) - timedelta(hours=2)
    expired = jwt_service.create_token(user.id, user.role, old)
    head, body, signature = alice.split(".")
    tampered = f"{head}.{body}.{'A' if signature[0] != 'A' else 'B'}{signature[1:]}"
    for token in (None, expired, tampered):
        with pytest.raises(TokenError):
            PROTECTED[operation](token)
    assert [t["title"] for t in task_service.list_tasks(alice)] == ["Existing"]


def test_4_priority_is_calculated_saved_and_retrieved(alice, course, isolated_database):
    from src.repositories import task_repo
    expected = calculate_priority(day(6), 4, 8, TODAY)
    made = task_service.create_task(alice, course["id"], "Report", day(6), 4, 8, today=TODAY)
    stored = task_repo.get(auth_service.get_current_user(alice).id, made["id"])
    assert stored["priority_score"] == expected == 72.25
    assert (stored["title"], stored["deadline"], stored["importance"], stored["effort_hours"]) == (
        "Report", day(6).isoformat(), 4, 8)


def test_5_prerequisite_completion_workflow(alice, add_task):
    first = add_task("Prerequisite")
    second = add_task("Dependent", prerequisite_ids=[first["id"]])
    with pytest.raises(DependencyError):
        task_service.complete_task(alice, second["id"])
    task_service.complete_task(alice, first["id"])
    task_service.complete_task(alice, second["id"])
    assert analytics_service.get_analytics(alice, TODAY).completed == 2


def test_6_schedule_respects_capacity_dependencies_and_reports_the_rest(alice, add_task):
    availability_service.set_availability(alice, every_day(3))
    design = add_task("Design", due=6, effort=5)
    build = add_task("Build", due=9, effort=7, prerequisite_ids=[design["id"]])
    huge = add_task("Huge", due=2, effort=40)
    schedule_service.generate_schedule(alice, TODAY)
    saved = schedule_service.get_saved_schedule(alice, TODAY)
    assert all(hours <= 3 for hours in saved.hours_by_day().values())
    days = {t["id"]: [a["date"] for a in saved.allocations if a["task_id"] == t["id"]]
            for t in (design, build)}
    assert max(days[design["id"]]) <= min(days[build["id"]])
    assert [(u["task_id"], bool(u["reason"])) for u in saved.unschedulable] == [(huge["id"], True)]
