"""FR-09 JWT creation and validation."""
import base64
import json
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from src import config
from src.auth import auth_service, jwt_service
from src.config import get_settings
from src.exceptions import (
    ExpiredTokenError,
    InvalidTokenError,
    MalformedTokenError,
    MissingTokenError,
)
from src.repositories import user_repo


def signed(claims: dict, secret: str | None = None, algorithm: str = "HS256") -> str:
    return jwt.encode(claims, secret or get_settings().jwt_secret, algorithm=algorithm)


def valid_claims(**changes) -> dict:
    now = int(datetime.now(timezone.utc).timestamp())
    claims = {"sub": "1", "role": "student", "iat": now, "exp": now + 3600, **changes}
    return {k: v for k, v in claims.items() if v is not None}


def test_claims_are_correct():
    now = datetime.now(timezone.utc)
    claims = jwt_service.decode_token(jwt_service.create_token(7, "student", now))
    assert claims == {"sub": "7", "role": "student", "iat": int(now.timestamp()),
                      "exp": int(now.timestamp()) + 3600}


def test_token_expires_after_one_hour():
    now = datetime.now(timezone.utc)
    almost = jwt_service.create_token(1, "student", now - timedelta(minutes=59))
    assert jwt_service.decode_token(almost)["sub"] == "1"
    with pytest.raises(ExpiredTokenError):
        jwt_service.decode_token(jwt_service.create_token(1, "student", now - timedelta(minutes=61)))


@pytest.mark.parametrize("token", [None, ""])
def test_missing_token_is_rejected(token):
    with pytest.raises(MissingTokenError):
        jwt_service.decode_token(token)


@pytest.mark.parametrize("token", ["abc", "a.b", "a.b.c", "....", 123, "not a token at all"])
def test_malformed_token_is_rejected(token):
    with pytest.raises(MalformedTokenError):
        jwt_service.decode_token(token)


def test_invalid_signature_is_rejected():
    with pytest.raises(InvalidTokenError):
        jwt_service.decode_token(signed(valid_claims(), secret="x" * 64))


def test_tampered_payload_is_rejected():
    header, _, signature = signed(valid_claims()).split(".")
    forged = base64.urlsafe_b64encode(json.dumps(valid_claims(sub="2")).encode()).rstrip(b"=").decode()
    with pytest.raises(InvalidTokenError):
        jwt_service.decode_token(f"{header}.{forged}.{signature}")


def test_unsigned_token_is_rejected():
    with pytest.raises(InvalidTokenError):
        jwt_service.decode_token(jwt.encode(valid_claims(), None, algorithm="none"))


@pytest.mark.parametrize("claim", ["sub", "role", "iat", "exp"])
def test_every_claim_is_required(claim):
    with pytest.raises(InvalidTokenError):
        jwt_service.decode_token(signed(valid_claims(**{claim: None})))


def test_subject_must_be_a_user_id():
    with pytest.raises(InvalidTokenError):
        jwt_service.decode_token(signed(valid_claims(sub="alice")))


def test_token_of_a_deleted_user_is_rejected(alice):
    user_repo.delete(auth_service.get_current_user(alice).id)
    with pytest.raises(InvalidTokenError):
        auth_service.get_current_user(alice)


def test_role_must_match_the_stored_role(alice):
    user = auth_service.get_current_user(alice)
    with pytest.raises(InvalidTokenError):
        auth_service.get_current_user(jwt_service.create_token(user.id, "admin"))


@pytest.mark.parametrize("value", [None, "", config.PLACEHOLDER_SECRET])
def test_missing_or_placeholder_secret_is_replaced_by_a_random_one(monkeypatch, value):
    monkeypatch.delenv("JWT_SECRET")
    if value is not None:
        monkeypatch.setenv("JWT_SECRET", value)
    assert len(get_settings().jwt_secret) == 128


@pytest.mark.parametrize("name, value", [("JWT_ALGORITHM", "none"), ("JWT_EXPIRATION_HOURS", "soon"),
                                         ("JWT_EXPIRATION_HOURS", "0")])
def test_unsafe_settings_are_refused(monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(RuntimeError):
        get_settings()
