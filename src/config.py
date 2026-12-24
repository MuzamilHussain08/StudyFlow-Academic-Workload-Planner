"""Central configuration.

Settings come from environment variables, optionally loaded from a local
``.env`` file. They are read on every call to :func:`get_settings` so tests can
point the application at an isolated temporary database.

``JWT_SECRET`` is never hard-coded. If it is missing, or still holds the
placeholder text from ``.env.example``, a random secret is generated for the
life of the process. Logins still work; everybody simply has to sign in again
after the application restarts.
"""
from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent  # the folder that contains app.py
load_dotenv(BASE_DIR / ".env", override=False)     # real environment variables win

DEFAULT_DATABASE_NAME = "study_planner.db"
PLACEHOLDER_SECRET = "replace_with_a_secure_random_secret"
ALLOWED_ALGORITHMS = ("HS256", "HS384", "HS512")
_PROCESS_SECRET = secrets.token_hex(64)

# ----- Domain constants (explained in docs/SDS.md) ----------------------------
PENDING, IN_PROGRESS, COMPLETED = "Pending", "In-Progress", "Completed"
TASK_STATUSES = (PENDING, IN_PROGRESS, COMPLETED)
ROLE_STUDENT = "student"
IMPORTANCE_MIN, IMPORTANCE_MAX = 1, 5
EFFORT_MAX_HOURS = 500.0
DEFAULT_DAILY_HOURS = 3.0          # used for a weekday until the student sets it
MAX_DAILY_HOURS = 24.0

# FR-02 priority model
WEIGHT_URGENCY, WEIGHT_IMPORTANCE, WEIGHT_EFFORT = 0.50, 0.35, 0.15
URGENCY_HORIZON_DAYS = 30          # a deadline this far away (or further) scores 0
EFFORT_CAP_HOURS = 20.0            # this much effort (or more) scores 100

# FR-03 workload bands
APPROACHING_RATIO = 0.80           # 80 % of capacity or more is "approaching"

# FR-04 conflict detection
CONFLICT_LOOKAHEAD_DAYS = 14       # how far ahead overloaded days are reported
CLUSTER_WINDOW_DAYS = 2            # "due close together" means within two days
CLUSTER_MIN_TASKS = 3              # "several" means three or more


@dataclass(frozen=True)
class Settings:
    database_path: Path
    jwt_secret: str
    jwt_algorithm: str
    jwt_expiration_hours: float


def using_temporary_secret() -> bool:
    return os.getenv("JWT_SECRET", "").strip() in ("", PLACEHOLDER_SECRET)


def get_settings() -> Settings:
    database_path = Path(os.getenv("DATABASE_PATH") or DEFAULT_DATABASE_NAME)
    if not database_path.is_absolute():
        database_path = BASE_DIR / database_path
    algorithm = (os.getenv("JWT_ALGORITHM") or "HS256").strip().upper()
    if algorithm not in ALLOWED_ALGORITHMS:
        raise RuntimeError(f"JWT_ALGORITHM must be one of {', '.join(ALLOWED_ALGORITHMS)}.")
    try:
        hours = float(os.getenv("JWT_EXPIRATION_HOURS") or 1)
    except ValueError as exc:
        raise RuntimeError("JWT_EXPIRATION_HOURS must be a number, for example 1.") from exc
    if not 0 < hours <= 24:
        raise RuntimeError("JWT_EXPIRATION_HOURS must be more than 0 and at most 24.")
    secret = _PROCESS_SECRET if using_temporary_secret() else os.environ["JWT_SECRET"].strip()
    return Settings(database_path, secret, algorithm, hours)
