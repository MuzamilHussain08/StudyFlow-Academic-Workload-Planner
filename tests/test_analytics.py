"""FR-07 Progress analytics."""
from src.services import analytics_service, course_service, task_service
from tests.conftest import TODAY


def test_figures_match_the_stored_tasks(alice, add_task):
    add_task("Done", status="Completed", effort=5)
    add_task("Half", status="In-Progress", effort=6, hours_spent=2)
    add_task("Todo", effort=3)
    add_task("Late", due=-1, effort=1)
    a = analytics_service.get_analytics(alice, TODAY)
    assert (a.total, a.completed, a.in_progress, a.pending) == (4, 1, 1, 2)
    assert [t["title"] for t in a.overdue] == ["Late"]
    assert a.remaining_hours == 8
    assert a.completion_pct == 25
    assert sum(a.by_status.values()) == a.total


def test_course_progress(alice, course, add_task):
    other = course_service.create_course(alice, "Databases", "CSC2203")
    add_task(status="Completed")
    add_task()
    rows = {r["code"]: r for r in analytics_service.get_analytics(alice, TODAY).by_course}
    assert rows[course["code"]]["completion_pct"] == 50
    assert rows[other["code"]] == {"id": other["id"], "code": "CSC2203", "name": "Databases",
                                   "total": 0, "completed": 0, "open": 0, "overdue": 0,
                                   "remaining_hours": 0, "completion_pct": 0}


def test_weekly_workload_adds_up_to_the_remaining_hours(alice, add_task):
    add_task(due=12, effort=13)
    weekly = analytics_service.get_analytics(alice, TODAY).weekly
    assert [w["planned"] for w in weekly] == [7, 6, 0, 0, 0, 0]


def test_no_data_gives_zeros(alice):
    a = analytics_service.get_analytics(alice, TODAY)
    assert (a.total, a.completion_pct, a.remaining_hours, a.overdue, a.by_course) == (0, 0, 0, [], [])


def test_figures_change_when_the_data_changes(alice, add_task):
    task = add_task()
    assert analytics_service.get_analytics(alice, TODAY).completion_pct == 0
    task_service.complete_task(alice, task["id"])
    assert analytics_service.get_analytics(alice, TODAY).completion_pct == 100
