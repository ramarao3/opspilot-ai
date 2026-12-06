import sqlite3
import uuid

from datetime import datetime, timezone

from audit_logger import DB_PATH


ALLOWED_ACTIONS = {
    "restart_application"
}

ALLOWED_INCIDENTS = {
    "INC-001"
}


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def initialize_approval_table():

    with sqlite3.connect(DB_PATH, timeout=10) as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS remediation_approvals (
                approval_id TEXT PRIMARY KEY,
                incident_id TEXT NOT NULL,
                action TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                decided_at TEXT,
                executed_at TEXT
            )
        """)


def create_approval_request(incident_id, action):
    """Create a persistent remediation approval request."""

    if incident_id not in ALLOWED_INCIDENTS:
        return {
            "status": "REJECTED",
            "reason": "Unknown incident"
        }

    if action not in ALLOWED_ACTIONS:
        return {
            "status": "REJECTED",
            "reason": "Action is not allowlisted"
        }

    initialize_approval_table()

    approval_id = str(uuid.uuid4())

    with sqlite3.connect(DB_PATH, timeout=10) as conn:

        conn.execute("""
            INSERT INTO remediation_approvals (
                approval_id,
                incident_id,
                action,
                status,
                created_at
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            approval_id,
            incident_id,
            action,
            "PENDING",
            utc_now()
        ))

    return {
        "approval_id": approval_id,
        "incident_id": incident_id,
        "action": action,
        "status": "PENDING",
        "execution_mode": "SIMULATED"
    }


def get_approval(approval_id):
    """Retrieve an approval request."""

    initialize_approval_table()

    with sqlite3.connect(DB_PATH, timeout=10) as conn:

        conn.row_factory = sqlite3.Row

        row = conn.execute("""
            SELECT *
            FROM remediation_approvals
            WHERE approval_id = ?
        """, (approval_id,)).fetchone()

    return dict(row) if row else None


def get_pending_approvals():
    """Retrieve pending requests for the dashboard."""

    initialize_approval_table()

    with sqlite3.connect(DB_PATH, timeout=10) as conn:

        conn.row_factory = sqlite3.Row

        rows = conn.execute("""
            SELECT *
            FROM remediation_approvals
            WHERE status = 'PENDING'
            ORDER BY created_at DESC
        """).fetchall()

    return [dict(row) for row in rows]


def decide_approval(approval_id, approved):
    """
    Record a human decision.

    A request can be decided only once.
    """

    initialize_approval_table()

    new_status = "APPROVED" if approved else "DENIED"

    with sqlite3.connect(DB_PATH, timeout=10) as conn:

        cursor = conn.execute("""
            UPDATE remediation_approvals
            SET status = ?,
                decided_at = ?
            WHERE approval_id = ?
              AND status = 'PENDING'
        """, (
            new_status,
            utc_now(),
            approval_id
        ))

        if cursor.rowcount != 1:
            return {
                "status": "BLOCKED",
                "reason": (
                    "Approval not found or already processed"
                )
            }

    return {
        "approval_id": approval_id,
        "status": new_status
    }


def claim_approved_execution(approval_id):
    """
    Atomically claim an approved request for execution.

    This prevents the same approval from being reused.
    """

    initialize_approval_table()

    with sqlite3.connect(DB_PATH, timeout=10) as conn:

        cursor = conn.execute("""
            UPDATE remediation_approvals
            SET status = 'EXECUTING'
            WHERE approval_id = ?
              AND status = 'APPROVED'
              AND incident_id = 'INC-001'
              AND action = 'restart_application'
        """, (approval_id,))

        if cursor.rowcount != 1:
            return {
                "status": "BLOCKED",
                "reason": (
                    "Valid human approval required"
                )
            }

    return {
        "approval_id": approval_id,
        "status": "EXECUTING"
    }


def complete_execution(approval_id):
    """Mark a claimed simulated execution as completed."""

    initialize_approval_table()

    with sqlite3.connect(DB_PATH, timeout=10) as conn:

        cursor = conn.execute("""
            UPDATE remediation_approvals
            SET status = 'EXECUTED',
                executed_at = ?
            WHERE approval_id = ?
              AND status = 'EXECUTING'
        """, (
            utc_now(),
            approval_id
        ))

        if cursor.rowcount != 1:
            return {
                "status": "BLOCKED",
                "reason": "Execution was not claimed"
            }

    return {
        "approval_id": approval_id,
        "status": "EXECUTED",
        "execution_mode": "SIMULATED"
    }


if __name__ == "__main__":

    print("\n1. Create approval request")

    request = create_approval_request(
        "INC-001",
        "restart_application"
    )

    print(request)

    approval_id = request["approval_id"]

    print("\n2. Retrieve pending approval")
    print(get_approval(approval_id))

    print("\n3. Attempt execution without approval")
    print(claim_approved_execution(approval_id))

    print("\n4. Approve request")
    print(decide_approval(approval_id, True))

    print("\n5. Claim approved execution")
    print(claim_approved_execution(approval_id))

    print("\n6. Complete simulated execution")
    print(complete_execution(approval_id))

    print("\n7. Attempt duplicate execution")
    print(claim_approved_execution(approval_id))