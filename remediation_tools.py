import uuid
from datetime import datetime, timezone
from incident_tools import INCIDENTS


# In-memory approval requests
PENDING_APPROVALS = {}

# Approved demo remediation actions
ALLOWED_ACTIONS = {
    "restart_application"
}


def request_remediation(
    incident_id: str,
    action: str
) -> dict:
    """
    Create a remediation approval request.
    Does not execute remediation.
    """

    if incident_id != "INC-001":
        return {
            "status": "REJECTED",
            "reason": "Unknown incident"
        }

    if action not in ALLOWED_ACTIONS:
        return {
            "status": "REJECTED",
            "reason": "Remediation action not allowed"
        }

    approval_id = str(uuid.uuid4())

    PENDING_APPROVALS[approval_id] = {
        "incident_id": incident_id,
        "action": action,
        "status": "PENDING",
        "created_at": datetime.now(
            timezone.utc
        ).isoformat()
    }

    return {
        "approval_id": approval_id,
        "incident_id": incident_id,
        "action": action,
        "status": "PENDING",
        "message": (
            "Remediation requires explicit "
            "human approval before execution."
        )
    }

def approve_remediation(
    approval_id: str,
    approved: bool
) -> dict:
    """Record an explicit human approval decision."""

    request = PENDING_APPROVALS.get(approval_id)

    if request is None:
        return {
            "status": "NOT_FOUND",
            "message": "Approval request not found"
        }

    if request["status"] != "PENDING":
        return {
            "status": "REJECTED",
            "message": "Approval request already processed"
        }

    request["status"] = (
        "APPROVED" if approved else "DENIED"
    )

    request["decided_at"] = datetime.now(
        timezone.utc
    ).isoformat()

    return {
        "approval_id": approval_id,
        "status": request["status"]
    }


def execute_remediation(approval_id: str) -> dict:
    """Execute an approved simulated remediation."""

    request = PENDING_APPROVALS.get(approval_id)

    if request is None:
        return {
            "status": "BLOCKED",
            "reason": "Unknown approval ID"
        }

    if request["status"] != "APPROVED":
        return {
            "status": "BLOCKED",
            "reason": "Human approval required"
        }

    if (
        request["incident_id"] != "INC-001"
        or request["action"] not in ALLOWED_ACTIONS
    ):
        return {
            "status": "BLOCKED",
            "reason": "Invalid remediation request"
        }

    # Consume approval before performing the action.
    request["status"] = "EXECUTED"

    # Update simulated application health after restart.
    incident = INCIDENTS[request["incident_id"]]

    incident["metrics"].update({
        "cpu_percent": 35,
        "memory_percent": 58,
        "response_time_ms": 240,
        "http_5xx_percent": 0.2,
    })

    incident["status"] = "HEALTHY"

    request["executed_at"] = datetime.now(
        timezone.utc
    ).isoformat()

    return {
        "incident_id": request["incident_id"],
        "action": request["action"],
        "status": "EXECUTED",
        "execution_mode": "SIMULATED",
        "message": (
            "Simulated application restart completed. "
            "Application health has not yet been verified."
        )
    }

if __name__ == "__main__":

    import json

    request = request_remediation(
        "INC-001",
        "restart_application"
    )

    approval_id = request["approval_id"]

    print("\n1. Approval request:")
    print(json.dumps(request, indent=2))

    print("\n2. Execution without approval:")
    print(json.dumps(
        execute_remediation(approval_id),
        indent=2
    ))

    print("\n3. Human approval:")
    print(json.dumps(
        approve_remediation(approval_id, True),
        indent=2
    ))

    print("\n4. Execution after approval:")
    print(json.dumps(
        execute_remediation(approval_id),
        indent=2
    ))

    print("\n5. Attempt to execute again:")
    print(json.dumps(
        execute_remediation(approval_id),
        indent=2
    ))