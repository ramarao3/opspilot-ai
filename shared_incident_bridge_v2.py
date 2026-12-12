"""OpsPilot AI v2 shared-state integration adapter (local development).

This adapter unifies shared incident reads, runbook guidance and session-owned
approval coordination. It does not expose any HTTP routes or authenticate users.
Only trusted server code may call request/decide/execute with validated sessions.
"""
from __future__ import annotations
from pathlib import Path
from typing import Any
import secrets

import shared_incident_coordination_v2 as shared

ALLOWED = {
    'INC-001': ('RB-001', 'restart_application',
                {'cpu_percent': 94, 'memory_percent': 72, 'response_time_ms': 4800, 'http_5xx_percent': 12},
                {'cpu_percent': 35, 'memory_percent': 58, 'response_time_ms': 240, 'http_5xx_percent': 0.2}),
    'INC-002': ('RB-002', 'restart_affected_service',
                {'memory_percent': 96, 'cpu_percent': 62, 'response_time_ms': 2200, 'http_5xx_percent': 6},
                {'memory_percent': 48, 'cpu_percent': 40, 'response_time_ms': 300, 'http_5xx_percent': 0.3}),
    'INC-003': ('RB-003', 'reset_connection_pool',
                {'active_db_connections': 98, 'db_connection_limit': 100, 'connection_wait_ms': 3500,
                 'http_5xx_percent': 9, 'cpu_percent': 43},
                {'active_db_connections': 34, 'db_connection_limit': 100, 'connection_wait_ms': 80,
                 'http_5xx_percent': 0.2, 'cpu_percent': 39}),
}


class SharedIncidentBridge:
    def __init__(self, db_path: Path = shared.DB_PATH):
        self.db_path = db_path
        shared.init(db_path)

    def initialize_missing(self):
        """Seed once; never reset state on browser/WebSocket connect."""
        for incident_id, (_, _, initial, _) in ALLOWED.items():
            if shared.read(incident_id, self.db_path) is None:
                shared.seed(incident_id, initial, self.db_path)

    def get_incident(self, incident_id: str) -> dict[str, Any]:
        if incident_id not in ALLOWED:
            return {'status': 'NOT_FOUND', 'incident_id': incident_id}
        self.initialize_missing()
        state = shared.read(incident_id, self.db_path)
        return {**state, 'runbook_id': ALLOWED[incident_id][0]}

    def reset_demo_incident(self, incident_id: str):
        """Administrative demo action only; never expose as a Gemini tool."""
        if incident_id not in ALLOWED:
            return {'status': 'NOT_FOUND'}
        return shared.seed(incident_id, ALLOWED[incident_id][2], self.db_path)

    def request(self, incident_id: str, trusted_session_id: str):
        """Caller must validate that session ID was server-issued."""
        if incident_id not in ALLOWED or not trusted_session_id:
            return {'status': 'BLOCKED'}
        self.initialize_missing()
        approval_id = secrets.token_urlsafe(24)
        result = shared.request(approval_id, incident_id, trusted_session_id, self.db_path)
        return {**result, 'incident_id': incident_id, 'action': ALLOWED[incident_id][1]}

    def decide(self, approval_id: str, trusted_session_id: str, approved: bool):
        if not isinstance(approved, bool) or not trusted_session_id:
            return {'status': 'BLOCKED'}
        return shared.decide(approval_id, trusted_session_id, approved, self.db_path)

    def execute(self, approval_id: str, incident_id: str, trusted_session_id: str):
        """Simulated-only, single-winner execution after an owned approval."""
        if incident_id not in ALLOWED or not trusted_session_id:
            return {'status': 'BLOCKED'}
        return shared.recover(approval_id, trusted_session_id,
                              ALLOWED[incident_id][3], self.db_path)

    def view_for_dashboard(self, incident_id: str):
        """Poll this read-only method from every Streamlit session."""
        return self.get_incident(incident_id)
