"""OpsPilot AI v2: server-side session ownership for approval requests.

This is an integration building block, not an authentication provider.
The caller MUST supply a principal verified by a trusted identity provider.
Never accept an operator identity directly from browser JSON or Gemini tools.
"""
from __future__ import annotations
import hmac
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / 'opspilot_v2_session_ownership.db'

import os

print(
    f"SESSION DB: path={DB_PATH}, "
    f"pid={os.getpid()}, "
    f"hostname={os.environ.get('HOSTNAME', 'unknown')}",
    flush=True
)


def _now():
    return datetime.now(timezone.utc).isoformat()


def _connect(db_path):
    conn = sqlite3.connect(str(db_path), timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def initialize(db_path=DB_PATH):
    with _connect(db_path) as db:
        db.execute('''CREATE TABLE IF NOT EXISTS owned_sessions (
            session_id TEXT PRIMARY KEY, principal TEXT NOT NULL,
            created_at TEXT NOT NULL, closed_at TEXT)''')
        db.execute('''CREATE TABLE IF NOT EXISTS owned_approvals (
            approval_id TEXT PRIMARY KEY, session_id TEXT NOT NULL,
            incident_id TEXT NOT NULL, principal TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(session_id) REFERENCES owned_sessions(session_id))''')


def create_session(verified_principal, db_path=DB_PATH):
    if not isinstance(verified_principal, str) or not verified_principal.strip():
        raise ValueError('A verified principal is required')
    initialize(db_path)
    session_id = secrets.token_urlsafe(32)
    with _connect(db_path) as db:
        db.execute('INSERT INTO owned_sessions VALUES (?, ?, ?, NULL)',
                   (session_id, verified_principal, _now()))
    print(
        f"Session created: db={DB_PATH}, pid={os.getpid()}",
        flush=True
    )
    return session_id


def bind_approval(approval_id, session_id, incident_id, verified_principal, db_path=DB_PATH):
    """Call after the trusted backend creates the approval; reject foreign sessions."""
    initialize(db_path)
    with _connect(db_path) as db:
        db.execute('BEGIN IMMEDIATE')
        session = db.execute('SELECT principal, closed_at FROM owned_sessions WHERE session_id=?',
                             (session_id,)).fetchone()
        if not session or session['closed_at'] is not None or not hmac.compare_digest(session['principal'], verified_principal):
            return False
        try:
            db.execute('INSERT INTO owned_approvals VALUES (?, ?, ?, ?, ?)',
                       (approval_id, session_id, incident_id, verified_principal, _now()))
        except sqlite3.IntegrityError:
            return False
    return True


def can_decide(approval_id, session_id, incident_id, verified_principal, db_path=DB_PATH):
    """Gate before approval_store_v2.decide_approval; fail closed."""
    initialize(db_path)
    with _connect(db_path) as db:
        row = db.execute('''SELECT a.session_id, a.incident_id, a.principal,
                                  s.closed_at FROM owned_approvals a
                           JOIN owned_sessions s ON s.session_id=a.session_id
                           WHERE a.approval_id=?''', (approval_id,)).fetchone()
    return bool(row and row['closed_at'] is None
                and hmac.compare_digest(row['session_id'], session_id)
                and hmac.compare_digest(row['incident_id'], incident_id)
                and hmac.compare_digest(row['principal'], verified_principal))


def close_session(session_id, verified_principal, db_path=DB_PATH):
    initialize(db_path)
    with _connect(db_path) as db:
        row = db.execute('SELECT principal FROM owned_sessions WHERE session_id=?', (session_id,)).fetchone()
        if not row or not hmac.compare_digest(row['principal'], verified_principal):
            return False
        db.execute('UPDATE owned_sessions SET closed_at=? WHERE session_id=? AND closed_at IS NULL',
                   (_now(), session_id))
    return True
