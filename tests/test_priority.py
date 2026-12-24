"""FR-02 Smart priority."""
import pytest

from src.exceptions import ValidationError
from src.services import task_service
from src.services.priority_service import (
    calculate_priority,
    effort_score,
    explain_priority,
    importance_score,
    priority_level,
    rank_tasks,
    urgency_score,
)
from tests.conftest import TODAY, day, make_task


def test_normal_value_matches_hand_calculation():
    # U = 100 x (1 - 15/30) = 50, I = 100 x 2/4 = 50, E = 100 x 10/20 = 50
    assert calculate_priority(day(15), 3, 10, TODAY) == 50.0
    # U = 80, I = 75, E = 40 -> 40 + 26.25 + 6
    assert calculate_priority(day(6), 4, 8, TODAY) == 72.25


@pytest.mark.parametrize("days, expected", [(-5, 100), (0, 100), (3, 90), (15, 50), (30, 0), (90, 0)])
def test_urgency(days, expected):
    assert urgency_score(day(days), TODAY) == pytest.approx(expected)


@pytest.mark.parametrize("importance, expected", [(1, 0), (2, 25), (3, 50), (4, 75), (5, 100)])
def test_importance_from_minimum_to_maximum(importance, expected):
    assert importance_score(importance) == expected


@pytest.mark.parametrize("hours, expected", [(1, 5), (10, 50), (20, 100), (80, 100)])
def test_effort_is_capped(hours, expected):
    assert effort_score(hours) == expected


@pytest.mark.parametrize("bad", [0, 6, -1, 2.5, "high", None, True, float("nan")])
def test_invalid_importance_is_rejected(bad):
    with pytest.raises(ValidationError):
        calculate_priority(day(5), bad, 4, TODAY)


@pytest.mark.parametrize("bad", [-1, -0.5])
def test_negative_effort_is_rejected(bad):
    with pytest.raises(ValidationError):
        calculate_priority(day(5), 3, bad, TODAY)


@pytest.mark.parametrize("bad", [0, 0.001, "", None, float("nan"), 501, float("inf")])
def test_zero_and_unusable_effort_is_rejected(bad):
    with pytest.raises(ValidationError):
        calculate_priority(day(5), 3, bad, TODAY)


@pytest.mark.parametrize("bad", ["", "31-12-2027", "2027-02-30", None])
def test_invalid_deadline_is_rejected(bad):
    with pytest.raises(ValidationError):
        calculate_priority(bad, 3, 4, TODAY)


def test_score_boundaries():
    assert calculate_priority(day(-1), 5, 20, TODAY) == 100
    assert calculate_priority(day(60), 1, 0.01, TODAY) == pytest.approx(0, abs=0.01)
    for days in range(-10, 60, 7):
        for importance in range(1, 6):
            assert 0 <= calculate_priority(day(days), importance, 12, TODAY) <= 100


@pytest.mark.parametrize("score, level", [(100, "Critical"), (75, "Critical"), (74.99, "High"),
                                          (55, "High"), (35, "Medium"), (34.9, "Low"), (0, "Low")])
def test_priority_levels(score, level):
    assert priority_level(score) == level


def test_explanation_adds_up_to_the_score():
    task = make_task(1, due=6, importance=4, effort=8)
    assert sum(explain_priority(task, TODAY).values()) == pytest.approx(72.25, abs=0.2)


def test_tasks_are_sorted_by_priority_with_completed_last():
    tasks = [make_task(1, due=20), make_task(2, due=1), make_task(3, due=0, status="Completed"),
             make_task(4, due=8, importance=5)]
    assert [t["id"] for t in rank_tasks(tasks, TODAY)] == [4, 2, 1, 3]


def test_equal_scores_put_the_overdue_task_before_the_one_due_today():
    ranked = rank_tasks([make_task(1, due=0), make_task(2, due=-3)], TODAY)
    assert ranked[0]["priority_score"] == ranked[1]["priority_score"]
    assert [t["id"] for t in ranked] == [2, 1]


def test_score_is_recalculated_when_the_task_changes(alice, add_task):
    task = add_task(due=20, importance=2)
    changed = task_service.update_task(alice, task["id"], today=TODAY, importance=5, deadline=day(2))
    assert changed["priority_score"] == calculate_priority(day(2), 5, 4, TODAY)
    assert changed["priority_score"] > task["priority_score"]


def test_stored_score_is_refreshed_as_days_pass(alice, add_task):
    task = add_task(due=20)
    later = task_service.list_tasks(alice, today=day(10))[0]
    assert later["priority_score"] > task["priority_score"]
