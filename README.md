# OpsPilot AI v2
### Voice-First Agentic CloudOps Incident Response

OpsPilot AI is a voice-first CloudOps incident-response agent powered by Gemini Live on Google Cloud Vertex AI.

It enables engineers to investigate incidents through natural voice conversations, retrieve relevant operational runbooks, request human-approved remediation, and verify recovery.

Version 2 introduces multi-incident support, lightweight RAG, shared incident state, and session-owned approvals.

## Key Features

- Real-time Gemini Live native audio
- English and Hindi-English voice interaction
- AI-powered incident investigation
- RAG-based runbook retrieval using TF-IDF
- Three predefined incident scenarios
- Human-in-the-loop remediation approval
- Controlled simulated remediation
- Automated recovery verification
- Shared incident state across browser sessions
- Session-owned approval requests
- Stale approval protection
- Incident-specific recovery metrics
- Administrator-controlled demo reset
- Google Cloud Run deployment

## Supported Incidents

| Incident | Scenario | Simulated Remediation |
|---|---|---|
| INC-001 | High CPU and application latency | Restart application |
| INC-002 | Memory pressure | Restart affected service |
| INC-003 | Database connection pool exhaustion | Reset connection pool |

Each incident has its own monitoring data, investigation findings, runbook, remediation action, and recovery verification criteria.

## RAG-Based Runbook Retrieval

OpsPilot AI v2 uses a lightweight TF-IDF retrieval mechanism.

Three predefined runbooks are stored in the `runbooks/` directory:

- RB-001: High CPU Troubleshooting
- RB-002: Memory Pressure Troubleshooting
- RB-003: Database Connection Troubleshooting

During investigation, the agent retrieves relevant operational guidance and uses it alongside simulated incident evidence.

Runbook retrieval provides recommendations only. It cannot authorize or execute remediation.

## Incident Response Workflow

1. Engineer starts a Gemini Live voice session.
2. Engineer requests investigation of an incident.
3. Gemini retrieves simulated monitoring evidence.
4. RAG retrieves relevant runbook guidance.
5. Gemini explains the findings and recommends remediation.
6. Engineer requests remediation.
7. Backend creates a human approval request.
8. Operator approves or rejects through the dashboard.
9. Approved simulated remediation executes.
10. Recovery verification checks the resulting incident state.
11. Gemini announces the outcome through voice.

## Human Approval and Governance

OpsPilot AI separates AI reasoning from remediation authorization.

Key safeguards include:

- Incident-specific remediation allowlists
- Explicit human approval
- Single-use approval execution
- Cross-incident authorization protection
- Session-owned approval requests
- Rejected and expired approval handling
- Stale approval invalidation
- State-aware investigation

Gemini cannot approve its own remediation requests.

All remediation actions are simulated.

## Shared Incident State

OpsPilot AI v2 supports shared operational visibility.

For example:

- Session 1 investigates INC-001.
- Session 2 monitors INC-001.
- Session 1 approves simulated remediation.
- INC-001 becomes HEALTHY after verification.
- Session 2 automatically displays the updated status and metrics.

Approval requests remain associated with their originating sessions.

When an incident recovers, other outstanding approvals become invalid.

## Technology Stack

| Component | Technology |
|---|---|
| AI Model | Gemini Live |
| AI Platform | Google Cloud Vertex AI |
| Backend | Python, FastAPI |
| Frontend | Streamlit |
| Voice Communication | WebSockets, Browser Audio |
| Runbook Retrieval | TF-IDF |
| State Management | SQLite |
| Session Tokens | HMAC-SHA256 signed tokens |
| Reverse Proxy | Nginx |
| Hosting | Google Cloud Run |

## Local Development

### 1. Activate the virtual environment

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 2. Configure Google Cloud

```powershell
$env:GOOGLE_CLOUD_PROJECT = (gcloud config get-value project)
$env:GOOGLE_CLOUD_LOCATION = "us-central1"
$env:GOOGLE_GENAI_USE_VERTEXAI = "True"
```

Configure a secure session secret:

```powershell
$env:OPSPILOT_SESSION_SECRET = python -c "import secrets; print(secrets.token_urlsafe(48))"
```

### 3. Start FastAPI

```powershell
python -m uvicorn voice_server_v2:app --host 127.0.0.1 --port 8000
```

### 4. Start Streamlit

Open another PowerShell terminal:

```powershell
.\.venv\Scripts\Activate.ps1
python -m streamlit run dashboard_v2.py --server.port 8502
```

Open:

http://localhost:8502

## Testing

The following standalone tests validate major v2 components:

```powershell
python test_multi_incident_tools.py
python test_approval_store_v2.py
python test_governed_workflow_v2.py
python test_rag_governed_workflow_v2.py
python test_concurrent_v2.py
python test_session_security_v2.py
python test_shared_incident_coordination_v2.py
python test_shared_incident_bridge_v2.py
python test_admin_reset_v2.py
python test_signed_session_v2.py
```

Live Gemini audio and browser workflows require separate end-to-end testing.

## Demo Reset

Incidents are not automatically reset when a new voice session starts.

For local development, an administrator can reset one incident:

```powershell
python admin_reset_cli_v2.py --incident INC-001
```

Or reset all three:

```powershell
python admin_reset_cli_v2.py --all
```

Resetting invalidates outstanding approvals for the affected incidents.

The reset utility is intended for trusted local use only.

## Cloud Deployment

OpsPilot AI v2 is designed for deployment on Google Cloud Run.

Deployment configuration:

- `Dockerfile.v2`
- `start-v2.sh`
- `nginx-v2.conf`
- `requirements-cloudrun.txt`

Cloud Run provides the HTTPS endpoint, while Nginx routes dashboard and WebSocket requests to Streamlit and FastAPI.

The deployed service uses a Google Cloud service account for Vertex AI access.

## Security and Limitations

This is a demonstration prototype.

- Incident telemetry is synthetic.
- Remediation is simulated.
- No production infrastructure is modified.
- SQLite state is ephemeral on Cloud Run.
- Signed anonymous sessions are not equivalent to authenticated user identities.
- Session tokens must be protected.
- Public Gemini Live usage can incur Google Cloud charges.
- Production deployment requires stronger authentication, rate limiting, persistent storage, and operational controls.

## Future Enhancements

- Retrieval from approved operational documentation
- Embedding-based semantic search
- Persistent shared incident storage
- Stronger user authentication and authorization
- Production monitoring integrations
- Incident-specific recovery analytics
- Additional CloudOps runbooks
- Integration with enterprise incident-management platforms

## Project Links

**GitHub Repository:**

https://github.com/ramarao3/opspilot-ai

**Original Prototype:**

https://opspilot-ai-793377489721.us-central1.run.app

**Demo Video:**

https://drive.google.com/file/d/1M51bPbmO8uBzD8u3Jez43yBcx3dGLr4N/view

## Disclaimer

OpsPilot AI demonstrates AI-assisted incident response using simulated telemetry and remediation. Recovery measurements from the prototype should not be interpreted as production MTTR improvements.