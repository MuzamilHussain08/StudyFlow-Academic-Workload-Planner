"""Registration, login and turning a token back into a user (FR-08, FR-09)."""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Optional

from src.auth import jwt_service
from src.auth.password_service import BCRYPT_MAX_BYTES, hash_password, verify_password
from src.config import ROLE_STUDENT
from src.exceptions import (
    AuthenticationError,
    DuplicateError,
    InvalidTokenError,
    ValidationError,
)
from src.repositories import user_repo

EMAIL_RE = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9-]+(\.[A-Z0-9-]+)*\.[A-Z]{2,}", re.IGNORECASE)
PASSWORD_MIN = 8


@dataclass(frozen=True)
class CurrentUser:
    id: int
    name: str
    email: str
    role: str


@lru_cache(maxsize=1)
def _dummy_hash() -> str:
    return hash_password("no-such-account")


def _to_user(row: dict) -> CurrentUser:
    return CurrentUser(row["id"], row["name"], row["email"], row["role"])


def normalise_email(email: Optional[str]) -> str:
    return (email or "").strip().lower()


def validate_registration(name: str, email: str, password: str, confirm_password: str) -> None:
    if not 2 <= len((name or "").strip()) <= 60:
        raise ValidationError("Enter your name (2 to 60 characters).")
    clean_email = normalise_email(email)
    if len(clean_email) > 254 or not EMAIL_RE.fullmatch(clean_email):
        raise ValidationError("Enter a valid email address, for example name@example.com.")
    if len(password or "") < PASSWORD_MIN:
        raise ValidationError(f"Use a password with at least {PASSWORD_MIN} characters.")
    if len(password.encode("utf-8")) > BCRYPT_MAX_BYTES:
        raise ValidationError("Use a password with at most 72 characters.")
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise ValidationError("Use at least one letter and one number in the password.")
    if password != confirm_password:
        raise ValidationError("The two passwords do not match.")


def register(name: str, email: str, password: str, confirm_password: str) -> CurrentUser:
    """Create a student account."""
    validate_registration(name, email, password, confirm_password)
    clean_email = normalise_email(email)
    if user_repo.get_by_email(clean_email):
        raise DuplicateError("An account with this email already exists. Log in instead.")
    user_id = user_repo.create(name.strip(), clean_email, hash_password(password), ROLE_STUDENT)
    return CurrentUser(user_id, name.strip(), clean_email, ROLE_STUDENT)


def login(email: str, password: str) -> tuple[str, CurrentUser]:
    """Return ``(token, user)``.

    An unknown email and a wrong password give the same message and take the
    same time, so the login form cannot be used to discover accounts.
    """
    clean_email = normalise_email(email)
    if not clean_email or not password:
        raise AuthenticationError("Enter your email and password.")
    row = user_repo.get_by_email(clean_email)
    password_ok = verify_password(password, row["password_hash"] if row else _dummy_hash())
    if not row or not password_ok:
        raise AuthenticationError("The email or password is not correct.")
    user = _to_user(row)
    return jwt_service.create_token(user.id, user.role), user


def get_current_user(token: Optional[str]) -> CurrentUser:
    """Validate the token, then check that the user still exists with that role."""
    claims = jwt_service.decode_token(token)
    row = user_repo.get_by_id(int(claims["sub"]))
    if not row or row["role"] != claims["role"]:
        raise InvalidTokenError("Your session is not valid. Please log in again.")
    return _to_user(row)
