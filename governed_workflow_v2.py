"""Trusted approval orchestration for OpsPilot AI v2."""
from pathlib import Path
from typing import Any
import approval_store_v2 as approvals
import multi_incident_tools as incidents


def request_remediation(incident_id: str, approval_db: Path = approvals.DB_PATH,
                        incident_db: Path = incidents.DB_PATH) -> dict[str, Any]:
    state = incidents.get_incident(incident_id, incident_db)
    if state.get('status') == 'NOT_FOUND':
        return state
    if state.get('status') == 'HEALTHY' and state.get('verification') == 'PASSED':
        return {'status': 'ALREADY_RESOLVED', 'incident_id': incident_id,
                'message': 'Recovery has already been verified. No remediation is required.'}
    if state.get('status') != 'DEGRADED':
        return {'status': 'BLOCKED', 'incident_id': incident_id,
                'reason': 'Remediation is allowed only for DEGRADED incidents.'}
    recommendation = incidents.recommended_action(incident_id)
    if recommendation.get('status') != 'RECOMMENDATION_ONLY':
        return recommendation
    request = approvals.create_approval_request(incident_id, recommendation['action'], approval_db)
    if request.get('status') == 'PENDING':
        request['message'] = 'Human approval required. Review Approve or Reject in the dashboard.'
    return request


def operator_decision(approval_id: str, approved: bool, operator_id: str,
                      approval_db: Path = approvals.DB_PATH) -> dict[str, Any]:
    """Trusted dashboard only. Caller must authenticate the operator."""
    return approvals.decide_approval(approval_id, approved, operator_id, approval_db)


def execute_approved(approval_id: str, incident_id: str, action: str,
                     approval_db: Path = approvals.DB_PATH,
                     incident_db: Path = incidents.DB_PATH) -> dict[str, Any]:
    state = incidents.get_incident(incident_id, incident_db)
    if state.get('status') == 'NOT_FOUND':
        return state
    if state.get('status') != 'DEGRADED':
        return {'status': 'BLOCKED', 'reason': 'Incident is no longer DEGRADED; approval not consumed.'}
    claim = approvals.claim_approved_execution(approval_id, incident_id, action, approval_db)
    if claim.get('status') != 'EXECUTING':
        return {'status': 'BLOCKED', 'reason': claim.get('reason', 'Approval claim failed')}
    result = incidents.execute_simulated_remediation(
        incident_id, action, approval_claimed=True, db_path=incident_db)
    if result.get('status') != 'EXECUTED':
        return {'status': 'ERROR', 'message': 'Approval consumed; simulated action did not complete',
                'execution': result}
    complete = approvals.complete_execution(approval_id, incident_id, action, approval_db)
    if complete.get('status') != 'EXECUTED':
        return {'status': 'ERROR', 'message': 'Simulated action ran; approval completion failed'}
    verification = incidents.verify_incident(incident_id, incident_db)
    return {'status': 'EXECUTED', 'incident_id': incident_id, 'action': action,
            'approval_id': approval_id, 'execution_mode': 'SIMULATED',
            'verification': verification}
