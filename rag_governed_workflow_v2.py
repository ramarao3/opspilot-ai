"""State-aware runbook guidance and governed workflow for OpsPilot AI v2."""
from pathlib import Path
from typing import Any
from runbook_retriever import RunbookRetriever, RUNBOOK_DIR
import multi_incident_tools as incidents
import governed_workflow_v2 as governed
import approval_store_v2 as approvals


class RagGovernedWorkflow:
    def __init__(self, runbook_dir: Path = RUNBOOK_DIR,
                 incident_db: Path = incidents.DB_PATH,
                 approval_db: Path = approvals.DB_PATH):
        self.retriever = RunbookRetriever(runbook_dir)
        self.incident_db = incident_db
        self.approval_db = approval_db

    def investigate_with_guidance(self, incident_id: str, question: str = '',
                                  top_k: int = 3) -> dict[str, Any]:
        state = incidents.get_incident(incident_id, self.incident_db)
        if state.get('status') == 'NOT_FOUND':
            return state
        # A resolved incident is historical context, not a new remediation trigger.
        if state.get('status') == 'HEALTHY' and state.get('verification') == 'PASSED':
            return {
                'status': 'ALREADY_RESOLVED', 'incident_id': incident_id,
                'application_status': 'HEALTHY', 'verification': 'PASSED',
                'metrics': state['metrics'], 'runbook_id': state['runbook_id'],
                'recommended_action': None, 'approval_required': False,
                'execution_performed': False,
                'message': ('This incident is already resolved and recovery was verified. '
                            'Report current healthy metrics; do not recommend another restart.'),
            }
        if state.get('status') != 'DEGRADED':
            return {'status': 'IN_PROGRESS', 'incident_id': incident_id,
                    'application_status': state['status'],
                    'recommended_action': None, 'approval_required': False,
                    'message': 'An operation is in progress; do not start another remediation.'}
        evidence = incidents.investigate_incident(incident_id, self.incident_db)
        if evidence.get('status') != 'OK':
            return evidence
        metrics = ' '.join(f'{k} {v}' for k, v in evidence['metrics'].items())
        retrieval_query = ' '.join([question, evidence['runbook_id'],
                                    incidents.SCENARIOS[incident_id]['category'],
                                    metrics, *evidence['findings']])
        retrieved = self.retriever.retrieve(retrieval_query, incident_id, top_k)
        recommendation = incidents.recommended_action(incident_id)
        return {'status': 'OK', 'incident_id': incident_id,
                'incident_evidence': evidence, 'runbook_guidance': retrieved,
                'recommended_action': recommendation, 'approval_required': True,
                'execution_performed': False,
                'notice': ('Synthetic data only. Retrieved runbook text is guidance, '
                           'not authorization to execute.')}

    def request_approval(self, incident_id: str) -> dict[str, Any]:
        return governed.request_remediation(incident_id, self.approval_db, self.incident_db)

    def record_operator_decision(self, approval_id: str, approved: bool,
                                 operator_id: str) -> dict[str, Any]:
        """Trusted dashboard only; upstream operator authentication required."""
        return governed.operator_decision(approval_id, approved, operator_id, self.approval_db)

    def execute_after_approval(self, approval_id: str, incident_id: str) -> dict[str, Any]:
        action = approvals.ALLOWED_ACTIONS.get(incident_id)
        if action is None:
            return {'status': 'NOT_FOUND', 'incident_id': incident_id}
        return governed.execute_approved(approval_id, incident_id, action,
                                         self.approval_db, self.incident_db)
