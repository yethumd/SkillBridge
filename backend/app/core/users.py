"""User and refresh-token storage in SQLite (standard library, one file, created on first use).

Each call opens its own short connection, so it is safe from FastAPI's worker threads.
Production would move this to PostgreSQL (see docs/ARCHITECTURE.md, Production roadmap).
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Iterator

from app.core.config import get_settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name     TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('applicant', 'recruiter')),
    company       TEXT,
    created_at    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS refresh_tokens (
    jti        TEXT PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL,
    revoked    INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_refresh_user ON refresh_tokens(user_id);
"""

_initialised: set[Path] = set()


class EmailTakenError(Exception):
    pass


@dataclass(frozen=True)
class UserRecord:
    id: int
    full_name: str
    email: str
    password_hash: str
    role: str
    company: str | None


@contextmanager
def _db() -> Iterator[sqlite3.Connection]:
    path = get_settings().auth_db_file
    if path not in _initialised:
        path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        if path not in _initialised:
            conn.executescript(SCHEMA)
            _initialised.add(path)
        with conn:  # commit on success, roll back on error
            yield conn
    finally:
        conn.close()


def init_db() -> None:
    with _db():
        pass


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _user(row: sqlite3.Row | None) -> UserRecord | None:
    return UserRecord(**dict(row)) if row else None


_USER_COLUMNS = "id, full_name, email, password_hash, role, company"


def create_user(full_name: str, email: str, password_hash: str, role: str, company: str | None) -> UserRecord:
    try:
        with _db() as db:
            cur = db.execute(
                "INSERT INTO users (full_name, email, password_hash, role, company, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (full_name, email, password_hash, role, company, _now()),
            )
            return UserRecord(cur.lastrowid, full_name, email, password_hash, role, company)
    except sqlite3.IntegrityError as e:
        raise EmailTakenError(email) from e


def get_by_email(email: str) -> UserRecord | None:
    with _db() as db:
        return _user(db.execute(f"SELECT {_USER_COLUMNS} FROM users WHERE email = ?", (email,)).fetchone())


def get_by_id(user_id: int) -> UserRecord | None:
    with _db() as db:
        return _user(db.execute(f"SELECT {_USER_COLUMNS} FROM users WHERE id = ?", (user_id,)).fetchone())


def store_refresh(jti: str, user_id: int, expires_at: datetime) -> None:
    with _db() as db:
        db.execute(
            "INSERT INTO refresh_tokens (jti, user_id, expires_at) VALUES (?, ?, ?)",
            (jti, user_id, expires_at.isoformat()),
        )


def consume_refresh(jti: str, user_id: int) -> bool:
    """Use a refresh token once. True if it was valid; it is revoked either way.

    A token that was already used (revoked) means it may have been stolen, so all of
    that user's refresh tokens are revoked and they must sign in again.
    """
    with _db() as db:
        row = db.execute("SELECT user_id, expires_at, revoked FROM refresh_tokens WHERE jti = ?", (jti,)).fetchone()
        if row is None or row["user_id"] != user_id:
            return False
        if row["revoked"]:
            db.execute("UPDATE refresh_tokens SET revoked = 1 WHERE user_id = ?", (user_id,))
            return False
        db.execute("UPDATE refresh_tokens SET revoked = 1 WHERE jti = ?", (jti,))
        return datetime.fromisoformat(row["expires_at"]) > datetime.now(UTC)


def revoke_refresh(jti: str) -> None:
    with _db() as db:
        db.execute("UPDATE refresh_tokens SET revoked = 1 WHERE jti = ?", (jti,))
