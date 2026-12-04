import json
import sqlite3
from datetime import datetime, timezone

DB_PATH = "opspilot_audit.db"


def initialize_state_table():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS incident_state (
                incident_id TEXT PRIMARY KEY,
                state_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)


def save_incident_state(incident_id, state):
    """Persist the current simulated incident state."""

    initialize_state_table()

    timestamp = datetime.now(timezone.utc).isoformat()

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO incident_state
                (incident_id, state_json, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(incident_id)
            DO UPDATE SET
                state_json = excluded.state_json,
                updated_at = excluded.updated_at
            """,
            (
                incident_id,
                json.dumps(state),
                timestamp,
            ),
        )


def load_incident_state(incident_id):
    """Retrieve the latest persisted incident state."""

    initialize_state_table()

    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            """
            SELECT state_json
            FROM incident_state
            WHERE incident_id = ?
            """,
            (incident_id,),
        ).fetchone()

    return json.loads(row[0]) if row else None