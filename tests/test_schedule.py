"""FR-05 Study schedule generation."""
import random

import pytest

from src.services import availability_service, schedule_service, task_service
from src.services.schedule_service import build_schedule
from tests.conftest import TODAY, day, every_day, make_task


def hours_for(schedule, task_id):
    return {a["date"]: a["hours"] for a in schedule.allocations if a["task_id"] == task_id}


def test_task_is_split_without_exceeding_capacity():
    s = build_schedule([make_task(1, effort=7)], [], every_day(3), TODAY)
    assert hours_for(s, 1) == {day(0): 3, day(1): 3, day(2): 1}
    assert [a["remaining"] for a in s.allocations] == [4, 1, 0]


def test_allocations_equal_the_remaining_effort():
    s = build_schedule([make_task(1, effort=10, spent=6, status="In-Progress")], [], every_day(3), TODAY)
    assert sum(hours_for(s, 1).values()) == 4


def test_earliest_deadline_goes_first_then_priority():
    tasks = [make_task(1, due=9, effort=2), make_task(2, due=2, effort=2),
             make_task(3, due=9, effort=2, importance=5)]
    s = build_schedule(tasks, [], every_day(2), TODAY)
    assert [a["task_id"] for a in s.allocations] == [2, 3, 1]


def test_prerequisite_is_scheduled_before_the_dependent_task():
    # The dependent task has the earlier deadline, but still has to wait.
    tasks = [make_task(1, due=5, effort=4), make_task(2, due=8, effort=5)]
    s = build_schedule(tasks, [(1, 2)], every_day(3), TODAY)
    assert max(hours_for(s, 2)) <= min(hours_for(s, 1))
    same_day = [a["task_id"] for a in s.allocations if a["date"] == max(hours_for(s, 2))]
    assert same_day == [2, 1]


def test_completed_prerequisite_does_not_hold_up_the_task():
    tasks = [make_task(1, due=0, effort=2), make_task(2, status="Completed")]
    assert hours_for(build_schedule(tasks, [(1, 2)], every_day(3), TODAY), 1) == {TODAY: 2}


def test_nothing_is_scheduled_after_the_deadline():
    s = build_schedule([make_task(1, due=1, effort=7)], [], every_day(3), TODAY)
    assert s.allocations == []
    assert "only 6 h is free" in s.unschedulable[0]["reason"]


def test_hours_of_a_rejected_task_are_given_to_others():
    s = build_schedule([make_task(1, due=1, effort=20), make_task(2, due=2, effort=9)], [],
                       every_day(3), TODAY)
    assert [u["task_id"] for u in s.unschedulable] == [1]
    assert sum(hours_for(s, 2).values()) == 9


def test_completed_tasks_are_excluded():
    s = build_schedule([make_task(1, status="Completed")], [], every_day(3), TODAY)
    assert s.allocations == [] and s.unschedulable == []


def test_overdue_task_is_reported():
    s = build_schedule([make_task(1, due=-1)], [], every_day(3), TODAY)
    assert "has passed" in s.unschedulable[0]["reason"]


def test_task_with_a_rejected_prerequisite_is_reported():
    s = build_schedule([make_task(1, due=-1), make_task(2)], [(2, 1)], every_day(3), TODAY)
    reasons = {u["task_id"]: u["reason"] for u in s.unschedulable}
    assert "prerequisite could not be scheduled: “Task 1”" in reasons[2]


def test_task_whose_prerequisite_finishes_too_late_is_reported():
    s = build_schedule([make_task(1, due=0, effort=1), make_task(2, due=9, effort=6)], [(1, 2)],
                       every_day(3), TODAY)
    assert "prerequisites finish on" in s.unschedulable[0]["reason"]


def test_open_task_with_no_hours_left_is_reported():
    s = build_schedule([make_task(1, effort=3, spent=3, status="In-Progress")], [], every_day(3), TODAY)
    assert "already spent" in s.unschedulable[0]["reason"]


def test_circular_data_is_reported_not_lost():
    s = build_schedule([make_task(1), make_task(2)], [(1, 2), (2, 1)], every_day(3), TODAY)
    assert {u["task_id"] for u in s.unschedulable} == {1, 2}


def test_zero_study_hours_schedules_nothing():
    s = build_schedule([make_task(1)], [], every_day(0), TODAY)
    assert s.allocations == [] and len(s.unschedulable) == 1


def test_days_without_study_hours_are_skipped():
    s = build_schedule([make_task(1, effort=4)], [], {**every_day(2), 1: 0}, TODAY)
    assert list(hours_for(s, 1)) == [day(0), day(2)]


def test_preferred_session_limits_one_task_per_day():
    s = build_schedule([make_task(1, effort=4), make_task(2, effort=4)], [], every_day(5), TODAY, 2)
    assert all(a["hours"] <= 2 for a in s.allocations)
    assert s.hours_by_day()[TODAY] == 4


@pytest.mark.parametrize("seed", range(12))
def test_rules_hold_for_generated_task_sets(seed):
    """Check every scheduling rule on 40 random tasks with random prerequisites."""
    rng = random.Random(seed)
    tasks = [make_task(i, due=rng.randint(-2, 25), effort=rng.randint(1, 24) / 2,
                       importance=rng.randint(1, 5),
                       status=rng.choice(["Pending", "Pending", "In-Progress", "Completed"]))
             for i in range(1, 41)]
    edges = [(i, rng.randint(1, i - 1)) for i in range(2, 41) if rng.random() < 0.4]
    hours = {d: rng.choice([0, 2, 3.5, 5, 8]) for d in range(7)}
    s = build_schedule(tasks, edges, hours, TODAY)

    by_id = {t["id"]: t for t in tasks}
    for d, used in s.hours_by_day().items():
        assert used <= hours[d.weekday()] + 1e-9
    scheduled = {a["task_id"] for a in s.allocations}
    rejected = {u["task_id"] for u in s.unschedulable}
    assert scheduled | rejected == {t["id"] for t in tasks if t["status"] != "Completed"}
    assert not scheduled & rejected
    for task_id in scheduled:
        plan = hours_for(s, task_id)
        assert sum(plan.values()) == pytest.approx(by_id[task_id]["effort_hours"])
        assert TODAY <= min(plan) and max(plan).isoformat() <= by_id[task_id]["deadline"]
    order = {(a["task_id"], a["date"]): n for n, a in enumerate(s.allocations)}
    for task_id, needs in edges:
        if task_id in scheduled and by_id[needs]["status"] != "Completed":
            assert needs in scheduled
            assert order[needs, max(hours_for(s, needs))] < order[task_id, min(hours_for(s, task_id))]


def test_saved_schedule_survives_and_goes_out_of_date(alice, add_task):
    availability_service.set_availability(alice, every_day(3))
    task = add_task(effort=5)
    add_task("Late", due=-1)
    assert schedule_service.get_saved_schedule(alice, TODAY) is None
    made = schedule_service.generate_schedule(alice, TODAY)
    saved = schedule_service.get_saved_schedule(alice, TODAY)
    assert saved.signature() == made.signature() and saved.is_current
    assert [u["title"] for u in saved.unschedulable] == ["Late"]
    task_service.update_task(alice, task["id"], effort_hours=6, today=TODAY)
    assert not schedule_service.get_saved_schedule(alice, TODAY).is_current
    schedule_service.generate_schedule(alice, TODAY)
    assert schedule_service.get_saved_schedule(alice, TODAY).is_current
