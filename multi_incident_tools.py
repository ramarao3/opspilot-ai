"""Standalone, simulated multi-incident model for OpsPilot AI v2.

This module does not modify v1 incident_tools.py, the approval store, or cloud resources.
Approval is NOT granted here: an external authorized workflow must validate and
atomically claim approval before calling execute_simulated_remediation().
"""
from __future__ import annotations

import copy
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).resolve().parent / "opspilot_v2_incidents.db"

SCENARIOS: dict[str, dict[str, Any]] = {
    "INC-001": {
        "application": "payment-service", "environment": "SIMULATED PROD",
        "category": "high_cpu", "runbook_id": "RB-001",
        "action": "restart_application",
        "initial_metrics": {"cpu_percent": 94, "memory_percent": 72,
                            "response_time_ms": 4800, "http_5xx_percent": 12},
        "recovered_metrics": {"cpu_percent": 35, "memory_percent": 58,
                              "response_time_ms": 240, "http_5xx_percent": 0.2},
        "logs": ["WARN high CPU utilization", "ERROR elevated HTTP 5xx and slow requests"],
        "findings": ["CPU saturation is a possible contributing factor", "Latency and 5xx are elevated"],
    },
    "INC-002": {
        "application": "order-worker", "environment": "SIMULATED PROD",
        "category": "memory_pressure", "runbook_id": "RB-002",
        "action": "restart_affected_service",
        "initial_metrics": {"memory_percent": 96, "cpu_percent": 62,
                            "response_time_ms": 2200, "http_5xx_percent": 6},
        "recovered_metrics": {"memory_percent": 48, "cpu_percent": 40,
                              "response_time_ms": 300, "http_5xx_percent": 0.3},
        "logs": ["WARN memory usage at 96%", "ERROR simulated OOM event"],
        "findings": ["Memory pressure is evident", "A memory leak is possible, not confirmed"],
    },
    "INC-003": {
        "application": "checkout-api", "environment": "SIMULATED PROD",
        "category": "database_connections", "runbook_id": "RB-003",
        "action": "reset_connection_pool",
        "initial_metrics": {"active_db_connections": 98, "db_connection_limit": 100,
                            "connection_wait_ms": 3500, "http_5xx_percent": 9, "cpu_percent": 43},
        "recovered_metrics": {"active_db_connections": 34, "db_connection_limit": 100,
                              "connection_wait_ms": 80, "http_5xx_percent": 0.2, "cpu_percent": 39},
        "logs": ["ERROR database connection acquisition timeout", "WARN connection pool nearly exhausted"],
        "findings": ["Connection pool exhaustion is evident", "The underlying cause requires further evidence"],
    },
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _connect(db_path: Path):
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def initialize(db_path: Path = DB_PATH) -> None:
    with _connect(db_path) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS v2_incidents (
            incident_id TEXT PRIMARY KEY, state_json TEXT NOT NULL,
            updated_at TEXT NOT NULL)""")


def _initial(incident_id: str) -> dict:
    spec = SCENARIOS[incident_id]
    return {"incident_id": incident_id, "application": spec["application"],
            "environment": spec["environment"], "category": spec["category"],
            "runbook_id": spec["runbook_id"], "status": "DEGRADED",
            "verification": "NOT_RUN", "metrics": copy.deepcopy(spec["initial_metrics"]),
            "logs": list(spec["logs"]), "findings": [], "last_action": None,
            "execution_mode": "SIMULATED"}


def reset_incident(incident_id: str, db_path: Path = DB_PATH) -> dict:
    if incident_id not in SCENARIOS:
        return {"status": "NOT_FOUND", "incident_id": incident_id}
    initialize(db_path)
    state = _initial(incident_id)
    with _connect(db_path) as conn:
        conn.execute("INSERT INTO v2_incidents(incident_id,state_json,updated_at) VALUES(?,?,?) "
                     "ON CONFLICT(incident_id) DO UPDATE SET state_json=excluded.state_json,updated_at=excluded.updated_at",
                     (incident_id, json.dumps(state), _now()))
    return copy.deepcopy(state)


def get_incident(incident_id: str, db_path: Path = DB_PATH) -> dict:
    if incident_id not in SCENARIOS:
        return {"status": "NOT_FOUND", "incident_id": incident_id}
    initialize(db_path)
    with _connect(db_path) as conn:
        row = conn.execute("SELECT state_json FROM v2_incidents WHERE incident_id=?", (incident_id,)).fetchone()
    return json.loads(row["state_json"]) if row else reset_incident(incident_id, db_path)


def investigate_incident(incident_id: str, db_path: Path = DB_PATH) -> dict:
    state = get_incident(incident_id, db_path)
    if state.get("status") == "NOT_FOUND":
        return state
    spec = SCENARIOS[incident_id]
    return {"status": "OK", "incident_id": incident_id,
            "application_status": state["status"], "metrics": state["metrics"],
            "logs": state["logs"], "findings": spec["findings"],
            "runbook_id": spec["runbook_id"], "data_source": "SIMULATED"}


def recommended_action(incident_id: str) -> dict:
    if incident_id not in SCENARIOS:
        return {"status": "NOT_FOUND", "incident_id": incident_id}
    return {"status": "RECOMMENDATION_ONLY", "incident_id": incident_id,
            "action": SCENARIOS[incident_id]["action"],
            "runbook_id": SCENARIOS[incident_id]["runbook_id"],
            "requires_human_approval": True}


def execute_simulated_remediation(incident_id: str, action: str,
                                   approval_claimed: bool = False,
                                   db_path: Path = DB_PATH) -> dict:
    """Demo-only action. Caller must validate/claim approval outside this module.

    The boolean is a test seam, NOT a secure authorization mechanism. Never
    expose this function or its flag as a Gemini tool or public API endpoint.
    """
    spec = SCENARIOS.get(incident_id)
    if not spec:
        return {"status": "NOT_FOUND", "incident_id": incident_id}
    if action != spec["action"]:
        return {"status": "BLOCKED", "reason": "Action not allowlisted for this incident"}
    if not approval_claimed:
        return {"status": "BLOCKED", "reason": "Claimed human approval required"}
    state = get_incident(incident_id, db_path)
    if state["status"] != "DEGRADED":
        return {"status": "BLOCKED", "reason": "Incident is not DEGRADED"}
    state["metrics"] = copy.deepcopy(spec["recovered_metrics"])
    state["status"] = "RECOVERY_PENDING_VERIFICATION"
    state["verification"] = "NOT_RUN"
    state["last_action"] = action
    with _connect(db_path) as conn:
        conn.execute("UPDATE v2_incidents SET state_json=?,updated_at=? WHERE incident_id=?",
                     (json.dumps(state), _now(), incident_id))
    return {"status": "EXECUTED", "incident_id": incident_id,
            "action": action, "execution_mode": "SIMULATED", "verification": "NOT_RUN"}


def verify_incident(incident_id: str, db_path: Path = DB_PATH) -> dict:
    state = get_incident(incident_id, db_path)
    if state.get("status") == "NOT_FOUND":
        return state
    spec = SCENARIOS[incident_id]
    passed = (state["status"] == "RECOVERY_PENDING_VERIFICATION"
              and state["last_action"] == spec["action"]
              and state["metrics"] == spec["recovered_metrics"])
    if passed:
        state["status"] = "HEALTHY"
        state["verification"] = "PASSED"
        with _connect(db_path) as conn:
            conn.execute("UPDATE v2_incidents SET state_json=?,updated_at=? WHERE incident_id=?",
                         (json.dumps(state), _now(), incident_id))
    return {"status": state["status"], "incident_id": incident_id,
            "verification": "PASSED" if passed else "FAILED",
            "metrics": state["metrics"], "data_source": "SIMULATED"}
