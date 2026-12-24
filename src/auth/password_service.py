"""Password hashing with bcrypt (FR-08). Plaintext passwords are never stored."""
from __future__ import annotations

import bcrypt

BCRYPT_MAX_BYTES = 72  # bcrypt ignores anything longer, so longer input is refused


def hash_password(plain: str) -> str:
    raw = plain.encode("utf-8")
    if not raw or len(raw) > BCRYPT_MAX_BYTES:
        raise ValueError("Password must be 1 to 72 bytes long")
    return bcrypt.hashpw(raw, bcrypt.gensalt()).decode("ascii")


def verify_password(plain: str, hashed: str) -> bool:
    raw = (plain or "").encode("utf-8")
    if not raw or len(raw) > BCRYPT_MAX_BYTES or not hashed:
        return False
    try:
        return bcrypt.checkpw(raw, hashed.encode("ascii"))
    except ValueError:  # the stored value is not a bcrypt hash
        return False
