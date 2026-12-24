-- StudyFlow database schema (SQLite, third normal form).
--
-- Every user-owned table carries user_id. Composite foreign keys such as
-- (course_id, user_id) -> courses (id, user_id) make the DATABASE itself refuse
-- a row that links one user's record to another user's record (NFR-05, NFR-08).

CREATE TABLE IF NOT EXISTS users (
    id                       INTEGER PRIMARY KEY AUTOINCREMENT,
    name                     TEXT    NOT NULL,
    email                    TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    password_hash            TEXT    NOT NULL,            -- bcrypt, never plaintext
    role                     TEXT    NOT NULL DEFAULT 'student' CHECK (role IN ('student')),
    preferred_session_hours  REAL    CHECK (preferred_session_hours IS NULL
                                            OR preferred_session_hours > 0),
    created_at               TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS courses (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    name        TEXT    NOT NULL,
    code        TEXT    NOT NULL COLLATE NOCASE,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE (user_id, code),
    UNIQUE (id, user_id)
);

CREATE TABLE IF NOT EXISTS tasks (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    course_id       INTEGER NOT NULL,
    title           TEXT    NOT NULL,
    deadline        TEXT    NOT NULL,                     -- ISO date YYYY-MM-DD
    importance      INTEGER NOT NULL CHECK (importance BETWEEN 1 AND 5),
    effort_hours    REAL    NOT NULL CHECK (effort_hours > 0),
    hours_spent     REAL    NOT NULL DEFAULT 0
                            CHECK (hours_spent >= 0 AND hours_spent <= effort_hours),
    status          TEXT    NOT NULL DEFAULT 'Pending'
                            CHECK (status IN ('Pending', 'In-Progress', 'Completed')),
    priority_score  REAL    NOT NULL CHECK (priority_score BETWEEN 0 AND 100),
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE (id, user_id),
    FOREIGN KEY (course_id, user_id) REFERENCES courses (id, user_id) ON DELETE CASCADE
);

-- A row means: task_id cannot be completed until prerequisite_id is completed.
CREATE TABLE IF NOT EXISTS task_dependencies (
    user_id          INTEGER NOT NULL,
    task_id          INTEGER NOT NULL,
    prerequisite_id  INTEGER NOT NULL,
    PRIMARY KEY (task_id, prerequisite_id),
    CHECK (task_id <> prerequisite_id),
    FOREIGN KEY (task_id, user_id) REFERENCES tasks (id, user_id) ON DELETE CASCADE,
    FOREIGN KEY (prerequisite_id, user_id) REFERENCES tasks (id, user_id) ON DELETE CASCADE
);

-- Study hours for each weekday (0 = Monday ... 6 = Sunday).
CREATE TABLE IF NOT EXISTS study_availability (
    user_id  INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    weekday  INTEGER NOT NULL CHECK (weekday BETWEEN 0 AND 6),
    hours    REAL    NOT NULL CHECK (hours BETWEEN 0 AND 24),
    PRIMARY KEY (user_id, weekday)
);

-- The last generated schedule. A row is EITHER an allocation (date + hours) OR a
-- task that could not be scheduled (reason), so nothing is ever silently lost.
CREATE TABLE IF NOT EXISTS scheduled_tasks (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id          INTEGER NOT NULL,
    task_id          INTEGER NOT NULL,
    position         INTEGER NOT NULL,                    -- work order
    scheduled_date   TEXT,
    allocated_hours  REAL    NOT NULL DEFAULT 0,
    remaining_after  REAL    NOT NULL CHECK (remaining_after >= 0),
    reason           TEXT,
    generated_at     TEXT    NOT NULL,
    UNIQUE (task_id, scheduled_date),
    CHECK ((scheduled_date IS NOT NULL AND allocated_hours > 0 AND reason IS NULL)
        OR (scheduled_date IS NULL AND allocated_hours = 0 AND reason IS NOT NULL)),
    FOREIGN KEY (task_id, user_id) REFERENCES tasks (id, user_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_tasks_user_deadline ON tasks (user_id, deadline);
CREATE INDEX IF NOT EXISTS idx_tasks_course ON tasks (course_id, user_id);
CREATE INDEX IF NOT EXISTS idx_dependencies_user ON task_dependencies (user_id);
CREATE INDEX IF NOT EXISTS idx_dependencies_prerequisite ON task_dependencies (prerequisite_id);
CREATE INDEX IF NOT EXISTS idx_scheduled_user_date ON scheduled_tasks (user_id, scheduled_date);
