"""JWT issuing and validation (FR-09).

Claims
------
``sub``   user ID, as a string (RFC 7519)
``role``  user role, always ``student`` in this version
``iat``   issue time, seconds since the epoch, UTC
``exp``   expiry time, ``iat`` + JWT_EXPIRATION_HOURS (one hour)
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import jwt

from src.config import get_settings
from src.exceptions import (
    ExpiredTokenError,
    InvalidTokenError,
    MalformedTokenError,
    MissingTokenError,
)

REQUIRED_CLAIMS = ["sub", "role", "iat", "exp"]
_INVALID = "Your session is not valid. Please log in again."


def create_token(user_id: int, role: str, now: Optional[datetime] = None) -> str:
    settings = get_settings()
    issued = now or datetime.now(timezone.utc)
    expires = issued + timedelta(hours=settings.jwt_expiration_hours)
    claims = {"sub": str(user_id), "role": role,
              "iat": int(issued.timestamp()), "exp": int(expires.timestamp())}
    return jwt.encode(claims, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: Optional[str]) -> dict[str, Any]:
    """Return the claims, or raise a :class:`TokenError` subclass."""
    if token is None or token == "":
        raise MissingTokenError("Please log in to continue.")
    if not isinstance(token, str) or token.count(".") != 2:
        raise MalformedTokenError(_INVALID)
    settings = get_settings()
    try:
        claims = jwt.decode(token, settings.jwt_secret,
                            algorithms=[settings.jwt_algorithm],  # never "none"
                            options={"require": REQUIRED_CLAIMS})
    except jwt.ExpiredSignatureError as exc:
        raise ExpiredTokenError("Your session has expired. Please log in again.") from exc
    except jwt.InvalidSignatureError as exc:
        raise InvalidTokenError(_INVALID) from exc
    except jwt.DecodeError as exc:
        raise MalformedTokenError(_INVALID) from exc
    except jwt.InvalidTokenError as exc:
        raise InvalidTokenError(_INVALID) from exc
    if not str(claims["sub"]).isdigit():
        raise InvalidTokenError(_INVALID)
    return claims
