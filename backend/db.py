"""SQLite storage for users, sessions, audit log, notices, datasets and training jobs."""
from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from .config import settings
from .security import hash_password

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('user', 'admin')),
    is_active INTEGER NOT NULL DEFAULT 1,
    is_builtin INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    csrf_token TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    ip TEXT,
    user_agent TEXT
);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    time TEXT NOT NULL,
    user_email TEXT,
    action TEXT NOT NULL,
    detail TEXT,
    ip TEXT
);
CREATE INDEX IF NOT EXISTS sessions_user_idx ON sessions (user_id);
CREATE INDEX IF NOT EXISTS sessions_expiry_idx ON sessions (expires_at);
CREATE TABLE IF NOT EXISTS app_state (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_by TEXT,
    updated_at TEXT
);
CREATE TABLE IF NOT EXISTS datasets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    filename TEXT NOT NULL,
    stored_path TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    rows INTEGER,
    columns TEXT,
    status TEXT NOT NULL,
    validation_json TEXT,
    uploaded_by TEXT,
    uploaded_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS training_jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    status TEXT NOT NULL CHECK (status IN ('queued', 'running', 'succeeded', 'failed')),
    requested_by TEXT NOT NULL,
    requested_at TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    result_json TEXT,
    log TEXT
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _connect(path: str | None = None) -> sqlite3.Connection:
    p = path or settings.db_path
    if p != ':memory:':
        os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    conn = sqlite3.connect(p, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    return conn


@contextmanager
def db(path: str | None = None):
    conn = _connect(path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(path: str | None = None) -> None:
    with db(path) as conn:
        conn.executescript(SCHEMA)
        conn.execute('PRAGMA journal_mode = WAL')
    seed_accounts(path)


def seed_accounts(path: str | None = None) -> None:
    """Demo accounts exist only when ROADLENS_DEMO_MODE=1. Passwords are stored hashed.
    An admin can also be provisioned from ROADLENS_ADMIN_EMAIL / ROADLENS_ADMIN_PASSWORD."""
    desired = []
    if settings.demo_mode:
        desired = [('Demo User', 'user@roadlens.in', 'user123', 'user'),
                   ('Admin', 'admin@roadlens.in', 'admin123', 'admin')]
    if settings.admin_email and settings.admin_password:
        desired.append(('Administrator', settings.admin_email, settings.admin_password, 'admin'))
    if not desired:
        return
    with db(path) as conn:
        for name, email, password, role in desired:
            email = email.lower()
            if conn.execute('SELECT 1 FROM users WHERE email = ?', (email,)).fetchone():
                continue
            # Never seed weak demo credentials over an existing production database.
            if settings.production and not (email == settings.admin_email):
                continue
            if not settings.demo_mode and email != settings.admin_email:
                continue
            if len(password) < 8 and settings.production:
                raise ValueError('ROADLENS_ADMIN_PASSWORD must be at least 8 characters in production')
            conn.execute(
                'INSERT INTO users (name, email, password_hash, role, is_active, is_builtin, created_at) VALUES (?, ?, ?, ?, 1, ?, ?)',
                (name, email, hash_password(password), role, 1 if settings.demo_mode and email != settings.admin_email else 0, now_iso()))


def audit(conn: sqlite3.Connection, action: str, user_email: str | None = None, detail: str | None = None, ip: str | None = None) -> None:
    conn.execute('INSERT INTO audit_log (time, user_email, action, detail, ip) VALUES (?, ?, ?, ?, ?)',
                 (now_iso(), user_email, action, detail, ip))


def get_state(key: str, default: str = '') -> str:
    with db() as conn:
        row = conn.execute('SELECT value FROM app_state WHERE key = ?', (key,)).fetchone()
        return row['value'] if row else default


def set_state(key: str, value: str, actor: str) -> None:
    with db() as conn:
        conn.execute(
            'INSERT INTO app_state (key, value, updated_by, updated_at) VALUES (?, ?, ?, ?) '
            'ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_by = excluded.updated_by, updated_at = excluded.updated_at',
            (key, value, actor, now_iso()))
