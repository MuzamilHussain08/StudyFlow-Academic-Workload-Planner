"""FR-04 Deadline and conflict detection."""
from src.services import conflict_service
from src.services.conflict_service import (
    DEADLINE_CLUSTER,
    NOT_ENOUGH_TIME,
    OVERLOADED_DAY,
    PREREQUISITE_CONFLICT,
    detect,
)
from tests.conftest import TODAY, day, every_day, make_task


def find(kind, tasks, edges=(), hours=5):
    return [c for c in detect(tasks, edges, every_day(hours), TODAY) if c.type == kind]


def test_overloaded_day():
    found = find(OVERLOADED_DAY, [make_task(1, due=0, effort=6), make_task(2, due=0, effort=1)])
    assert len(found) == 1
    assert (found[0].day, found[0].severity, found[0].task_ids) == (TODAY, "Medium", (1, 2))
    assert "7 h of planned work but only 5 h" in found[0].explanation
    assert find(OVERLOADED_DAY, [make_task(1, due=0, effort=8)])[0].severity == "High"


def test_no_overload_at_exact_capacity():
    assert find(OVERLOADED_DAY, [make_task(1, due=0, effort=5)]) == []


def test_three_deadlines_within_two_days():
    tasks = [make_task(1, due=4), make_task(2, due=5), make_task(3, due=6), make_task(4, due=9)]
    found = find(DEADLINE_CLUSTER, tasks)
    assert [c.task_ids for c in found] == [(1, 2, 3)]


def test_two_deadlines_or_a_wider_gap_are_not_a_cluster():
    assert find(DEADLINE_CLUSTER, [make_task(1, due=4), make_task(2, due=4)]) == []
    assert find(DEADLINE_CLUSTER, [make_task(1, due=4), make_task(2, due=5), make_task(3, due=7)]) == []


def test_cluster_severity_depends_on_the_hours_left():
    def severity(effort):
        return find(DEADLINE_CLUSTER, [make_task(i, due=3, effort=effort) for i in (1, 2, 3)])[0].severity
    assert [severity(e) for e in (1, 5, 8)] == ["Low", "Medium", "High"]  # 20 h are available


def test_not_enough_preparation_time():
    found = find(NOT_ENOUGH_TIME, [make_task(1, due=1, effort=11), make_task(2, due=1, effort=10)])
    assert [c.task_ids for c in found] == [(1,)]
    assert found[0].severity == "High" and "needs 11 h but only 10 h" in found[0].explanation


def test_overdue_task_is_reported():
    assert "3 days overdue" in find(NOT_ENOUGH_TIME, [make_task(1, due=-3)])[0].explanation


def test_prerequisite_due_after_the_dependent_task():
    found = find(PREREQUISITE_CONFLICT, [make_task(1, due=5), make_task(2, due=8)], [(1, 2)])
    assert found[0].severity == "Medium" and found[0].task_ids == (1, 2)


def test_chain_that_cannot_be_finished_in_time():
    # Each task alone fits into 15 h, but the chain 1 <- 2 <- 3 needs 18 h.
    tasks = [make_task(i, due=2, effort=6) for i in (1, 2, 3)]
    found = [c for c in find(PREREQUISITE_CONFLICT, tasks, [(3, 2), (2, 1)]) if c.severity == "High"]
    assert [c.task_ids for c in found] == [(3, 1, 2)]


def test_completed_work_causes_no_conflict():
    tasks = [make_task(i, due=0, effort=50, status="Completed") for i in range(1, 5)]
    assert detect(tasks, [(1, 2)], every_day(1), TODAY) == []


def test_every_conflict_is_complete_and_sorted(alice, add_task):
    late = add_task("Late", due=-2)
    add_task("Next", due=1, effort=30, prerequisite_ids=[late["id"]])
    add_task("Other", due=1)
    add_task("Another", due=2)
    found = conflict_service.get_conflicts(alice, TODAY)
    assert {c.type for c in found} == set(conflict_service.CONFLICT_TYPES)
    for c in found:
        assert c.severity in conflict_service.SEVERITIES
        assert c.explanation and c.suggestion and c.task_ids
        assert len(c.task_ids) == len(c.task_titles)
    ranks = [conflict_service.SEVERITIES.index(c.severity) for c in found]
    assert ranks == sorted(ranks)
    assert day(0) in {c.day for c in found}
