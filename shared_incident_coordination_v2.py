"""Shared incident coordination for OpsPilot AI v2.

A read-only view is shared by all browser sessions. Approvals remain session
owned. This is a standalone SQLite prototype, not yet wired to FastAPI.
"""
from __future__ import annotations
import json
import sqlite3
from pathlib import Path
from datetime import datetime, timezone

DB_PATH = Path(__file__).resolve().parent / 'opspilot_v2_coordination.db'


def _connect(path):
    conn = sqlite3.connect(str(path), timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA busy_timeout=10000')
    return conn


def init(path=DB_PATH):
    with _connect(path) as db:
        db.execute('''CREATE TABLE IF NOT EXISTS shared_incidents (
            incident_id TEXT PRIMARY KEY, status TEXT NOT NULL,
            verification TEXT NOT NULL, metrics_json TEXT NOT NULL,
            revision INTEGER NOT NULL DEFAULT 0, updated_at TEXT NOT NULL)''')
        db.execute('''CREATE TABLE IF NOT EXISTS incident_approval_claims (
            approval_id TEXT PRIMARY KEY, incident_id TEXT NOT NULL,
            owner_session TEXT NOT NULL, status TEXT NOT NULL,
            incident_revision INTEGER NOT NULL)''')


def seed(incident_id, metrics, path=DB_PATH):
    """Explicit demo reset; never call automatically when a user connects."""
    init(path)
    with _connect(path) as db:
        db.execute('BEGIN IMMEDIATE')
        existing = db.execute('SELECT revision FROM shared_incidents WHERE incident_id=?', (incident_id,)).fetchone()
        revision = existing['revision'] + 1 if existing else 0
        db.execute('''INSERT INTO shared_incidents VALUES (?, 'DEGRADED', 'NOT_RUN', ?, ?, ?)
                      ON CONFLICT(incident_id) DO UPDATE SET status='DEGRADED',
                      verification='NOT_RUN', metrics_json=excluded.metrics_json,
                      revision=excluded.revision, updated_at=excluded.updated_at''',
                   (incident_id, json.dumps(metrics), revision, datetime.now(timezone.utc).isoformat()))
        db.execute("UPDATE incident_approval_claims SET status='INVALIDATED' WHERE incident_id=? AND status IN ('PENDING','APPROVED')", (incident_id,))
    return read(incident_id, path)


def read(incident_id, path=DB_PATH):
    init(path)
    with _connect(path) as db:
        row = db.execute('SELECT * FROM shared_incidents WHERE incident_id=?', (incident_id,)).fetchone()
    if not row:
        return None
    data = dict(row)
    data['metrics'] = json.loads(data.pop('metrics_json'))
    return data


def request(approval_id, incident_id, owner_session, path=DB_PATH):
    """Owner session must be a server-validated session identifier."""
    if not approval_id or not owner_session:
        return {'status': 'BLOCKED'}
    init(path)
    with _connect(path) as db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute('SELECT status, revision FROM shared_incidents WHERE incident_id=?', (incident_id,)).fetchone()
        if not row or row['status'] != 'DEGRADED':
            return {'status': 'BLOCKED', 'reason': 'Incident is not DEGRADED'}
        try:
            db.execute('INSERT INTO incident_approval_claims VALUES (?,?,?,?,?)',
                       (approval_id, incident_id, owner_session, 'PENDING', row['revision']))
        except sqlite3.IntegrityError:
            return {'status': 'BLOCKED', 'reason': 'Duplicate approval ID'}
    return {'status': 'PENDING', 'approval_id': approval_id}


def decide(approval_id, owner_session, approved, path=DB_PATH):
    init(path)
    with _connect(path) as db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute('''SELECT a.incident_id, a.incident_revision, i.revision, i.status
                            FROM incident_approval_claims a JOIN shared_incidents i
                            ON a.incident_id=i.incident_id
                            WHERE a.approval_id=? AND a.owner_session=? AND a.status='PENDING' ''',
                         (approval_id, owner_session)).fetchone()
        if not row or row['revision'] != row['incident_revision'] or row['status'] != 'DEGRADED':
            return {'status': 'BLOCKED'}
        status = 'APPROVED' if approved else 'DENIED'
        db.execute('UPDATE incident_approval_claims SET status=? WHERE approval_id=?', (status, approval_id))
    return {'status': status}


def recover(approval_id, owner_session, recovered_metrics, path=DB_PATH):
    """Atomic shared recovery; only one approved claim can win per revision.

    The caller must have separately validated incident/action allowlisting.
    This method is not a public endpoint or Gemini tool.
    """
    init(path)
    with _connect(path) as db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute('''SELECT a.incident_id, a.incident_revision, i.revision, i.status
                            FROM incident_approval_claims a JOIN shared_incidents i
                            ON a.incident_id=i.incident_id
                            WHERE a.approval_id=? AND a.owner_session=? AND a.status='APPROVED' ''',
                         (approval_id, owner_session)).fetchone()
        if not row or row['revision'] != row['incident_revision'] or row['status'] != 'DEGRADED':
            return {'status': 'BLOCKED'}
        incident_id = row['incident_id']
        db.execute('''UPDATE shared_incidents SET status='HEALTHY', verification='PASSED',
                      metrics_json=?, revision=revision+1, updated_at=? WHERE incident_id=?''',
                   (json.dumps(recovered_metrics), datetime.now(timezone.utc).isoformat(), incident_id))
        db.execute("UPDATE incident_approval_claims SET status='EXECUTED' WHERE approval_id=?", (approval_id,))
        db.execute("UPDATE incident_approval_claims SET status='INVALIDATED' WHERE incident_id=? AND status IN ('PENDING','APPROVED')", (incident_id,))
    return {'status': 'EXECUTED', 'incident_id': incident_id, 'verification': 'PASSED'}
