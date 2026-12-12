"""Admin-only reset operations for the OpsPilot AI v2 shared demo.

Do not expose these functions as Gemini tools or unauthenticated HTTP routes.
Caller must authenticate an administrator before invoking reset_incident(s).
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from shared_incident_bridge_v2 import ALLOWED
from shared_incident_coordination_v2 import DB_PATH, init


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _db(path: Path):
    conn = sqlite3.connect(str(path), timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA busy_timeout=10000')
    return conn


def _init_audit(path: Path):
    init(path)
    with _db(path) as db:
        db.execute('''CREATE TABLE IF NOT EXISTS demo_reset_audit (
            event_id INTEGER PRIMARY KEY AUTOINCREMENT,
            incident_id TEXT NOT NULL, actor TEXT NOT NULL,
            old_status TEXT NOT NULL, new_status TEXT NOT NULL,
            invalidated_approvals INTEGER NOT NULL,
            created_at TEXT NOT NULL)''')


def reset_incidents(incident_ids: list[str], *, verified_actor: str,
                    is_admin: Callable[[str], bool], db_path: Path = DB_PATH) -> dict:
    """Atomically reset selected incidents and invalidate outstanding approvals.

    `verified_actor` must come from server-side authentication. `is_admin`
    must consult trusted server-side authorization, not a browser flag.
    No automatic reset occurs when a voice session starts.
    """
    if not verified_actor or not is_admin(verified_actor):
        return {'status': 'FORBIDDEN', 'message': 'Administrator authorization required'}
    ids = list(dict.fromkeys(incident_ids))
    if not ids or any(i not in ALLOWED for i in ids):
        return {'status': 'INVALID_INCIDENT', 'message': 'Specify valid incident IDs'}
    _init_audit(db_path)
    outcomes = []
    with _db(db_path) as db:
        db.execute('BEGIN IMMEDIATE')
        for incident_id in ids:
            old = db.execute('SELECT status, revision FROM shared_incidents WHERE incident_id=?',
                             (incident_id,)).fetchone()
            if old is None:
                revision, old_status = 0, 'NOT_INITIALIZED'
            else:
                revision, old_status = old['revision'] + 1, old['status']
            timestamp = _now()
            db.execute('''INSERT INTO shared_incidents
                         (incident_id,status,verification,metrics_json,revision,updated_at)
                         VALUES (?,'DEGRADED','NOT_RUN',?,?,?)
                         ON CONFLICT(incident_id) DO UPDATE SET
                         status='DEGRADED', verification='NOT_RUN',
                         metrics_json=excluded.metrics_json,
                         revision=excluded.revision, updated_at=excluded.updated_at''',
                       (incident_id, json.dumps(ALLOWED[incident_id][2]), revision, timestamp))
            cursor = db.execute('''UPDATE incident_approval_claims SET status='INVALIDATED'
                                   WHERE incident_id=? AND status IN ('PENDING','APPROVED')''',
                                (incident_id,))
            db.execute('''INSERT INTO demo_reset_audit
                          (incident_id,actor,old_status,new_status,invalidated_approvals,created_at)
                          VALUES (?, ?, ?, 'DEGRADED', ?, ?)''',
                       (incident_id, verified_actor, old_status, cursor.rowcount, timestamp))
            outcomes.append({'incident_id': incident_id, 'old_status': old_status,
                             'new_status': 'DEGRADED', 'invalidated_approvals': cursor.rowcount})
    return {'status': 'RESET', 'results': outcomes}


def reset_all(*, verified_actor: str, is_admin: Callable[[str], bool],
              db_path: Path = DB_PATH) -> dict:
    return reset_incidents(list(ALLOWED), verified_actor=verified_actor,
                           is_admin=is_admin, db_path=db_path)
