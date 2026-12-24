"""FR-03 Workload analysis and study availability."""
import pytest

from src.exceptions import ValidationError
from src.services import availability_service, workload_service
from src.services.workload_service import analyse, classify
from tests.conftest import TODAY, day, every_day, make_task


def test_total_is_spread_evenly_up_to_the_deadline():
    report = analyse([make_task(1, due=3, effort=8)], every_day(5), TODAY, day(6), TODAY)
    assert [d.planned for d in report.days] == [2, 2, 2, 2, 0, 0, 0]
    assert report.total_planned == 8
    assert report.total_available == 35
    assert report.remaining_capacity == 27


def test_hours_of_several_tasks_are_added_together():
    tasks = [make_task(1, due=1, effort=4), make_task(2, due=1, effort=3), make_task(3, due=0, effort=1)]
    report = analyse(tasks, every_day(5), TODAY, day(1), TODAY)
    assert [d.planned for d in report.days] == [4.5, 3.5]


def test_only_remaining_hours_count():
    tasks = [make_task(1, due=0, effort=6, spent=4), make_task(2, due=0, status="Completed")]
    assert analyse(tasks, every_day(5), TODAY, TODAY, TODAY).total_planned == 2


def test_capacity_exceeded():
    report = analyse([make_task(1, due=0, effort=6)], every_day(5), TODAY, day(1), TODAY)
    assert [d.level for d in report.days] == ["Overloaded", "Safe"]
    assert report.overloaded_days[0].remaining_capacity == -1


def test_capacity_not_exceeded():
    report = analyse([make_task(1, due=1, effort=4)], every_day(5), TODAY, day(1), TODAY)
    assert report.overloaded_days == [] and len(report.safe_days) == 2


@pytest.mark.parametrize("planned, available, level", [
    (3.9, 5, "Safe"), (4, 5, "Approaching"), (5, 5, "Approaching"), (5.01, 5, "Overloaded"),
    (0, 0, "Safe"), (0.5, 0, "Overloaded")])
def test_level_boundaries(planned, available, level):
    assert classify(planned, available) == level


def test_negative_hours_are_rejected():
    with pytest.raises(ValidationError):
        classify(-1, 5)


def test_empty_task_list():
    report = analyse([], every_day(4), TODAY, day(6), TODAY)
    assert report.total_planned == 0 and len(report.safe_days) == 7


def test_zero_available_hours():
    report = analyse([make_task(1, due=0, effort=1)], every_day(0), TODAY, TODAY, TODAY)
    assert report.days[0].level == "Overloaded" and report.total_available == 0


def test_overdue_work_is_counted_today():
    report = analyse([make_task(1, due=-4, effort=3)], every_day(5), day(-4), day(1), TODAY)
    assert {d.day: d.planned for d in report.days if d.planned} == {TODAY: 3}


def test_past_days_have_no_usable_capacity():
    report = analyse([], every_day(5), day(-2), day(1), TODAY)
    assert [d.level for d in report.days] == ["Past", "Past", "Safe", "Safe"]
    assert report.total_available == 10


def test_each_weekday_uses_its_own_hours():
    hours = {0: 1, 1: 2, 2: 3, 3: 4, 4: 5, 5: 6, 6: 7}
    report = analyse([], hours, TODAY, day(6), TODAY)
    assert [d.available for d in report.days] == [1, 2, 3, 4, 5, 6, 7]


def test_invalid_ranges_are_rejected():
    with pytest.raises(ValidationError):
        analyse([], every_day(5), day(1), TODAY, TODAY)
    with pytest.raises(ValidationError):
        analyse([], every_day(5), TODAY, day(400), TODAY)


def test_workload_uses_stored_tasks_and_hours(alice, add_task):
    availability_service.set_availability(alice, every_day(2))
    add_task(due=0, effort=3)
    report = workload_service.get_workload(alice, TODAY, day(6), TODAY)
    assert report.total_available == 14
    assert [d.day for d in report.overloaded_days] == [TODAY]


def test_study_hours_are_saved_with_defaults_for_other_days(alice):
    assert availability_service.get_availability(alice) == every_day(3)
    availability_service.set_availability(alice, {0: 6.5})
    assert availability_service.get_availability(alice) == {**every_day(3), 0: 6.5}


@pytest.mark.parametrize("bad", [{0: -1}, {0: 25}, {0: "many"}, {7: 3}, {0: float("nan")}])
def test_invalid_study_hours_are_rejected(alice, bad):
    with pytest.raises(ValidationError):
        availability_service.set_availability(alice, bad)


def test_preferred_session_can_be_set_and_cleared(alice):
    availability_service.set_preferred_session(alice, 1.5)
    assert availability_service.get_preferred_session(alice) == 1.5
    availability_service.set_preferred_session(alice, 0)
    assert availability_service.get_preferred_session(alice) is None
