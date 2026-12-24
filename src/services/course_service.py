"""FR-01 Course management. Every function validates the JWT first."""
from __future__ import annotations

import re
from typing import Optional

from src.auth.authorization import require_permission
from src.exceptions import NotFoundError, ValidationError
from src.repositories import course_repo

CODE_RE = re.compile(r"[A-Z0-9][A-Z0-9 ._-]{0,19}")


def validate_course(name: str, code: str) -> tuple[str, str]:
    name, code = (name or "").strip(), " ".join((code or "").upper().split())
    if not 2 <= len(name) <= 100:
        raise ValidationError("Enter a course name (2 to 100 characters).")
    if not CODE_RE.fullmatch(code):
        raise ValidationError("Enter a course code of up to 20 letters and numbers, "
                              "for example CSC3109.")
    return name, code


def create_course(token: Optional[str], name: str, code: str) -> dict:
    user = require_permission(token, "courses")
    name, code = validate_course(name, code)
    return course_repo.get(user.id, course_repo.create(user.id, name, code))


def list_courses(token: Optional[str]) -> list[dict]:
    user = require_permission(token, "courses")
    return course_repo.list_for_user(user.id)


def get_course(token: Optional[str], course_id: int) -> dict:
    user = require_permission(token, "courses")
    course = course_repo.get(user.id, course_id)
    if not course:
        raise NotFoundError("Course not found.")
    return course


def update_course(token: Optional[str], course_id: int, name: str, code: str) -> dict:
    user = require_permission(token, "courses")
    name, code = validate_course(name, code)
    course_repo.update(user.id, course_id, name, code)
    return course_repo.get(user.id, course_id)


def delete_course(token: Optional[str], course_id: int) -> None:
    """Delete a course together with its tasks."""
    user = require_permission(token, "courses")
    course_repo.delete(user.id, course_id)
