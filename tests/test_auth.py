"""FR-08 Registration, login and password hashing."""
import sqlite3

import pytest

from src.auth import auth_service
from src.auth.password_service import hash_password, verify_password
from src.exceptions import AuthenticationError, DuplicateError, ValidationError
from tests.conftest import PASSWORD


def register(name="Sara", email="sara@example.com", password=PASSWORD, confirm=None):
    return auth_service.register(name, email, password, password if confirm is None else confirm)


def test_correct_credentials_succeed():
    user = register()
    token, logged_in = auth_service.login(" SARA@example.com ", PASSWORD)
    assert logged_in == user and logged_in.role == "student"
    assert auth_service.get_current_user(token) == user


@pytest.mark.parametrize("email, password", [("sara@example.com", "Wrong1234"),
                                             ("nobody@example.com", PASSWORD)])
def test_incorrect_credentials_fail_with_the_same_message(email, password):
    register()
    with pytest.raises(AuthenticationError, match="email or password is not correct"):
        auth_service.login(email, password)


@pytest.mark.parametrize("email, password", [("", PASSWORD), ("sara@example.com", ""), (None, None)])
def test_empty_credentials_fail(email, password):
    with pytest.raises(AuthenticationError):
        auth_service.login(email, password)


def test_password_hashing_and_verification():
    first, second = hash_password(PASSWORD), hash_password(PASSWORD)
    assert first != second and first.startswith("$2b$")
    assert verify_password(PASSWORD, first) and verify_password(PASSWORD, second)
    assert not verify_password("Passw0rd124", first)
    assert not verify_password(PASSWORD, "not-a-hash")


def test_plaintext_password_is_never_stored(isolated_database):
    register()
    assert PASSWORD.encode() not in isolated_database.read_bytes()
    with sqlite3.connect(isolated_database) as conn:
        stored = conn.execute("SELECT password_hash FROM users").fetchone()[0]
    assert stored.startswith("$2b$")


@pytest.mark.parametrize("email", ["sara@example.com", "SARA@Example.com"])
def test_duplicate_account_is_rejected(email):
    register()
    with pytest.raises(DuplicateError):
        register(email=email)


@pytest.mark.parametrize("email", ["", "sara", "sara@", "@example.com", "sara@example", "a b@example.com",
                                   "sara@example.com\nx"])
def test_invalid_email_is_rejected(email):
    with pytest.raises(ValidationError, match="email"):
        register(email=email)


@pytest.mark.parametrize("password", ["", "Short1", "onlyletters", "1234567890", "a1" * 40])
def test_weak_or_oversized_password_is_rejected(password):
    with pytest.raises(ValidationError, match="password"):
        register(password=password)


def test_name_and_confirmation_are_validated():
    with pytest.raises(ValidationError, match="name"):
        register(name=" ")
    with pytest.raises(ValidationError, match="do not match"):
        register(confirm="Different123")
