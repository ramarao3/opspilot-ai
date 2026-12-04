import sqlite3
import json
from datetime import datetime, timezone

DB_PATH = "opspilot_audit.db"


def initialize_database():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS audit_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                incident_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                details TEXT,
                created_at TEXT NOT NULL
            )
        """)


def log_event(incident_id, event_type, details=None):
    """Record an incident lifecycle event."""

    initialize_database()

    timestamp = datetime.now(
        timezone.utc
    ).isoformat()

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO audit_events
            (incident_id, event_type, details, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                incident_id,
                event_type,
                json.dumps(details or {}),
                timestamp,
            ),
        )


def get_events(incident_id):
    """Retrieve audit history for an incident."""

    initialize_database()

    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row

        rows = conn.execute(
            """
            SELECT *
            FROM audit_events
            WHERE incident_id = ?
            ORDER BY id
            """,
            (incident_id,),
        ).fetchall()

    return [dict(row) for row in rows]


if __name__ == "__main__":

    log_event(
        "INC-001",
        "INVESTIGATION_COMPLETED",
        {"cpu_percent": 94}
    )

    log_event(
        "INC-001",
        "REMEDIATION_APPROVED",
        {"action": "restart_application"}
    )

    log_event(
        "INC-001",
        "RECOVERY_VERIFIED",
        {"recovery_seconds": 18.45}
    )

    for event in get_events("INC-001"):
        print(event)