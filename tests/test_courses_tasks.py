"""FR-01 Course and task management, and database integrity."""
import sqlite3

import pytest

from src.database.db import get_connection, init_db
from src.exceptions import DuplicateError, NotFoundError, ValidationError
from src.services import course_service, task_service
from tests.conftest import TODAY, day


def test_course_crud(alice):
    made = course_service.create_course(alice, "  Databases ", " csc 2203 ")
    assert (made["name"], made["code"]) == ("Databases", "CSC 2203")
    changed = course_service.update_course(alice, made["id"], "Database Systems", "CSC2203")
    assert course_service.list_courses(alice) == [changed]
    course_service.delete_course(alice, made["id"])
    assert course_service.list_courses(alice) == []


@pytest.mark.parametrize("name, code", [("", "CSC1"), ("A", "CSC1"), ("Databases", ""),
                                        ("Databases", "CSC@1"), ("x" * 101, "CSC1"), ("Databases", "C" * 21)])
def test_invalid_course_is_rejected(alice, name, code):
    with pytest.raises(ValidationError):
        course_service.create_course(alice, name, code)


def test_duplicate_course_code_is_rejected(alice, course):
    with pytest.raises(DuplicateError):
        course_service.create_course(alice, "Another", course["code"].lower())
    other = course_service.create_course(alice, "Databases", "CSC2203")
    with pytest.raises(DuplicateError):
        course_service.update_course(alice, other["id"], "Databases", course["code"])


def test_task_crud(alice, course, add_task):
    made = add_task("Assignment 1", due=4, importance=4, effort=3.5)
    assert (made["title"], made["deadline"], made["importance"], made["effort_hours"], made["status"],
            made["course_code"]) == ("Assignment 1", day(4).isoformat(), 4, 3.5, "Pending", "CSC3109")
    changed = task_service.update_task(alice, made["id"], title="Assignment 1b", hours_spent=1,
                                       status="In-Progress")
    assert (changed["title"], changed["hours_spent"], changed["status"]) == ("Assignment 1b", 1, "In-Progress")
    task_service.delete_task(alice, made["id"])
    with pytest.raises(NotFoundError):
        task_service.get_task(alice, made["id"])


@pytest.mark.parametrize("field, value", [
    ("title", " "), ("title", "x" * 151), ("deadline", "soon"), ("deadline", "0001-01-01"),
    ("importance", 0), ("importance", 6), ("effort_hours", 0), ("effort_hours", -2),
    ("hours_spent", -1), ("hours_spent", 5), ("hours_spent", "few"), ("hours_spent", float("nan")),
    ("status", "Done"), ("user_id", 2)])
def test_invalid_task_is_rejected_and_not_saved(alice, add_task, field, value):
    task = add_task(effort=4)
    with pytest.raises(ValidationError):
        task_service.update_task(alice, task["id"], **{field: value})
    assert task_service.get_task(alice, task["id"], TODAY) == task


def test_deleting_a_course_deletes_its_tasks(alice, course, add_task):
    add_task()
    course_service.delete_course(alice, course["id"])
    assert task_service.list_tasks(alice) == []


def test_search_filter_and_sort(alice, add_task):
    add_task("Quiz on trees", due=2, importance=5, effort=1)
    add_task("Essay", due=20, importance=1, effort=9)
    add_task("Old quiz", due=-3, status="Completed")
    add_task("Late lab", due=-1)
    tasks = task_service.list_tasks(alice, TODAY)

    def titles(**options):
        return [t["title"] for t in task_service.filter_tasks(tasks, today=TODAY, **options)]

    assert titles(text="QUIZ") == ["Quiz on trees", "Old quiz"]
    assert titles(text="csc3109 essay") == ["Essay"]
    assert titles(status="Completed") == ["Old quiz"]
    assert titles(due="Overdue") == ["Late lab"]
    assert titles(due="Next 7 days") == ["Quiz on trees"]
    assert titles(level="Critical") == ["Quiz on trees"]
    assert titles(course_id=999) == []
    assert titles(sort_by="Deadline")[0] == "Old quiz"
    assert titles(sort_by="Effort")[0] == "Essay"
    assert titles()[-1] == "Old quiz"


def test_sql_in_user_text_is_stored_as_text(alice, course, add_task):
    text = "x'); DROP TABLE tasks; --"
    assert add_task(text)["title"] == text
    assert len(task_service.list_tasks(alice)) == 1


def test_failed_transaction_is_rolled_back(alice, course):
    with pytest.raises(sqlite3.IntegrityError):
        with get_connection() as conn:
            conn.execute("UPDATE courses SET name = 'Changed'")
            conn.execute("INSERT INTO courses (user_id, name, code) VALUES (999, 'x', 'x')")
    assert course_service.list_courses(alice)[0]["name"] == course["name"]


def test_creating_the_schema_again_keeps_the_data(alice, course):
    init_db()
    assert len(course_service.list_courses(alice)) == 1
