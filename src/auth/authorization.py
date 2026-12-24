"""Authorization layer.

Two checks protect every record:

1. Role: :func:`require_permission` runs first in every protected service
   function. It validates the JWT and checks the role's permissions.
2. Ownership: the service passes the authenticated user's ID to the repository,
   and every repository query filters by it.
"""
from __future__ import annotations

from typing import Optional

from src.auth.auth_service import CurrentUser, get_current_user
from src.config import ROLE_STUDENT
from src.exceptions import PermissionDeniedError

PERMISSIONS: dict[str, frozenset[str]] = {
    ROLE_STUDENT: frozenset({"courses", "tasks", "availability", "workload",
                             "schedule", "analytics"}),
}


def require_permission(token: Optional[str], permission: str) -> CurrentUser:
    user = get_current_user(token)
    if permission not in PERMISSIONS.get(user.role, frozenset()):
        raise PermissionDeniedError("Your account is not allowed to do this.")
    return user
