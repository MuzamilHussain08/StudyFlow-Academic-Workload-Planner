"""FR-06 Task dependencies."""
import pytest

from src.exceptions import DependencyError, NotFoundError
from src.services import dependency_service, task_service
from src.services.dependency_service import all_prerequisites, find_path, validate_prerequisites


def test_incomplete_prerequisite_blocks_completion(alice, add_task):
    first = add_task("ER diagram")
    second = add_task("Database project", prerequisite_ids=[first["id"]])
    with pytest.raises(DependencyError, match="ER diagram"):
        task_service.complete_task(alice, second["id"])
    assert task_service.get_task(alice, second["id"])["status"] == "Pending"


def test_completed_prerequisite_permits_completion(alice, add_task):
    first = add_task("ER diagram")
    second = add_task("Database project", prerequisite_ids=[first["id"]])
    task_service.complete_task(alice, first["id"])
    assert task_service.complete_task(alice, second["id"])["status"] == "Completed"


def test_self_dependency_is_rejected(alice, add_task):
    task = add_task()
    with pytest.raises(DependencyError, match="own prerequisite"):
        dependency_service.set_prerequisites(alice, task["id"], [task["id"]])


def test_direct_circle_is_rejected(alice, add_task):
    a = add_task("Task A")
    b = add_task("Task B", prerequisite_ids=[a["id"]])
    with pytest.raises(DependencyError, match="circular"):
        dependency_service.set_prerequisites(alice, a["id"], [b["id"]])
    assert dependency_service.get_prerequisites(alice, a["id"]) == []


def test_long_circle_is_rejected(alice, add_task):
    ids = [add_task("T0")["id"]]
    for n in range(1, 5):
        ids.append(add_task(f"T{n}", prerequisite_ids=[ids[-1]])["id"])
    with pytest.raises(DependencyError, match="circular"):
        dependency_service.set_prerequisites(alice, ids[0], [ids[-1]])


def test_diamond_shape_is_allowed():
    # 4 needs 2 and 3, and both need 1: two paths, but no circle
    edges = [(2, 1), (3, 1), (4, 2)]
    assert validate_prerequisites(edges, 4, [2, 3]) == [2, 3]
    assert find_path(edges, 4, 1) and not find_path(edges, 1, 4)
    assert all_prerequisites([*edges, (4, 3)], 4) == {1, 2, 3}


def test_replacing_a_prerequisite_ignores_the_old_link(alice, add_task):
    a = add_task("Task A")
    b = add_task("Task B", prerequisite_ids=[a["id"]])
    dependency_service.set_prerequisites(alice, b["id"], [])
    dependency_service.set_prerequisites(alice, a["id"], [b["id"]])  # the reverse is fine now
    assert [p["title"] for p in dependency_service.get_prerequisites(alice, a["id"])] == ["Task B"]


def test_multiple_prerequisites_must_all_be_completed(alice, add_task):
    names = ["ER diagram", "Schema", "SQL queries"]
    ids = [add_task(n)["id"] for n in names]
    project = add_task("Database project", prerequisite_ids=ids)
    for task_id in ids:
        with pytest.raises(DependencyError):
            task_service.complete_task(alice, project["id"])
        task_service.complete_task(alice, task_id)
    assert task_service.complete_task(alice, project["id"])["status"] == "Completed"


def test_completed_task_cannot_be_reopened_while_completed_work_needs_it(alice, add_task):
    first = add_task("First", status="Completed")
    add_task("Second", status="Completed", prerequisite_ids=[first["id"]])
    with pytest.raises(DependencyError, match="reopened"):
        task_service.update_task(alice, first["id"], status="Pending")


def test_completed_task_cannot_gain_an_incomplete_prerequisite(alice, add_task):
    todo, done = add_task("Todo"), add_task("Done", status="Completed")
    with pytest.raises(DependencyError):
        dependency_service.set_prerequisites(alice, done["id"], [todo["id"]])
    with pytest.raises(DependencyError):
        add_task("New", status="Completed", prerequisite_ids=[todo["id"]])


def test_rejected_edit_changes_nothing(alice, add_task):
    first = add_task("First")
    second = add_task("Second", prerequisite_ids=[first["id"]])
    with pytest.raises(DependencyError):
        task_service.update_task(alice, second["id"], title="Renamed", status="Completed")
    assert task_service.get_task(alice, second["id"])["title"] == "Second"


def test_links_are_listed_in_both_directions_and_removed_with_the_task(alice, add_task):
    a = add_task("Task A")
    b = add_task("Task B", prerequisite_ids=[a["id"], a["id"]])
    assert [t["title"] for t in dependency_service.get_dependents(alice, a["id"])] == ["Task B"]
    assert dependency_service.get_prerequisite_map(alice) == {b["id"]: [a["id"]]}
    task_service.delete_task(alice, a["id"])
    assert dependency_service.get_prerequisite_map(alice) == {}


def test_unknown_prerequisite_is_rejected(alice, add_task):
    with pytest.raises(NotFoundError):
        add_task(prerequisite_ids=[9999])
