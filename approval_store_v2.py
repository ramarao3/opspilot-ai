"""SQLite-backed, incident/action-scoped approval state for OpsPilot AI v2.

Only the trusted dashboard should call decide_approval. Gemini tools must never
expose that function. A successful claim is required before simulated execution.
"""
from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).resolve().parent / 'opspilot_v2_approvals.db'
ALLOWED_ACTIONS = {
    'INC-001': 'restart_application',
    'INC-002': 'restart_affected_service',
    'INC-003': 'reset_connection_pool',
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def initialize(db_path: Path = DB_PATH) -> None:
    with _connect(db_path) as conn:
        conn.execute('''CREATE TABLE IF NOT EXISTS v2_approvals (
            approval_id TEXT PRIMARY KEY,
            incident_id TEXT NOT NULL,
            action TEXT NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL,
            decided_at TEXT,
            claimed_at TEXT,
            completed_at TEXT,
            decided_by TEXT
        )''')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_v2_approval_status ON v2_approvals(status)')


def create_approval_request(incident_id: str, action: str, db_path: Path = DB_PATH) -> dict[str, Any]:
    if incident_id not in ALLOWED_ACTIONS or action != ALLOWED_ACTIONS[incident_id]:
        return {'status': 'BLOCKED', 'reason': 'Incident/action pair is not allowlisted'}
    initialize(db_path)
    approval_id = str(uuid.uuid4())
    with _connect(db_path) as conn:
        conn.execute('''INSERT INTO v2_approvals
            (approval_id, incident_id, action, status, created_at)
            VALUES (?, ?, ?, 'PENDING', ?)''', (approval_id, incident_id, action, _now()))
    return {'approval_id': approval_id, 'incident_id': incident_id,
            'action': action, 'status': 'PENDING', 'execution_mode': 'SIMULATED'}


def get_approval(approval_id: str, db_path: Path = DB_PATH) -> dict[str, Any] | None:
    initialize(db_path)
    with _connect(db_path) as conn:
        row = conn.execute('SELECT * FROM v2_approvals WHERE approval_id = ?', (approval_id,)).fetchone()
    return dict(row) if row else None


def get_pending_approvals(incident_id: str | None = None, db_path: Path = DB_PATH) -> list[dict[str, Any]]:
    initialize(db_path)
    with _connect(db_path) as conn:
        if incident_id is None:
            rows = conn.execute("SELECT * FROM v2_approvals WHERE status='PENDING' ORDER BY created_at DESC").fetchall()
        else:
            rows = conn.execute("SELECT * FROM v2_approvals WHERE status='PENDING' AND incident_id=? ORDER BY created_at DESC", (incident_id,)).fetchall()
    return [dict(row) for row in rows]


def decide_approval(approval_id: str, approved: bool, operator_id: str,
                    db_path: Path = DB_PATH) -> dict[str, Any]:
    """Trusted UI only. operator_id is audit metadata, not authentication.

    Production deployments must authenticate and authorize the operator before
    invoking this function. Do not expose this function to Gemini.
    """
    if not isinstance(approved, bool) or not operator_id or not operator_id.strip():
        return {'status': 'BLOCKED', 'reason': 'Explicit decision and operator identity required'}
    initialize(db_path)
    new_status = 'APPROVED' if approved else 'DENIED'
    with _connect(db_path) as conn:
        cursor = conn.execute('''UPDATE v2_approvals SET status=?, decided_at=?, decided_by=?
            WHERE approval_id=? AND status='PENDING' ''',
            (new_status, _now(), operator_id.strip(), approval_id))
        if cursor.rowcount != 1:
            return {'status': 'BLOCKED', 'reason': 'Approval missing or already decided'}
    return {'approval_id': approval_id, 'status': new_status}


def claim_approved_execution(approval_id: str, incident_id: str, action: str,
                             db_path: Path = DB_PATH) -> dict[str, Any]:
    """Atomically claim one exact approved incident/action pair once."""
    if ALLOWED_ACTIONS.get(incident_id) != action:
        return {'status': 'BLOCKED', 'reason': 'Incident/action pair is not allowlisted'}
    initialize(db_path)
    with _connect(db_path) as conn:
        cursor = conn.execute('''UPDATE v2_approvals SET status='EXECUTING', claimed_at=?
            WHERE approval_id=? AND incident_id=? AND action=? AND status='APPROVED' ''',
            (_now(), approval_id, incident_id, action))
        if cursor.rowcount != 1:
            return {'status': 'BLOCKED', 'reason': 'Matching unused human approval required'}
    return {'approval_id': approval_id, 'incident_id': incident_id, 'action': action, 'status': 'EXECUTING'}


def complete_execution(approval_id: str, incident_id: str, action: str,
                       db_path: Path = DB_PATH) -> dict[str, Any]:
    initialize(db_path)
    with _connect(db_path) as conn:
        cursor = conn.execute('''UPDATE v2_approvals SET status='EXECUTED', completed_at=?
            WHERE approval_id=? AND incident_id=? AND action=? AND status='EXECUTING' ''',
            (_now(), approval_id, incident_id, action))
        if cursor.rowcount != 1:
            return {'status': 'BLOCKED', 'reason': 'Matching execution claim required'}
    return {'approval_id': approval_id, 'status': 'EXECUTED', 'execution_mode': 'SIMULATED'}


def expire_pending_approval(approval_id: str, db_path: Path = DB_PATH) -> dict[str, Any]:
    initialize(db_path)
    with _connect(db_path) as conn:
        cursor = conn.execute("UPDATE v2_approvals SET status='EXPIRED' WHERE approval_id=? AND status='PENDING'", (approval_id,))
    return {'approval_id': approval_id, 'status': 'EXPIRED' if cursor.rowcount == 1 else 'BLOCKED'}
