# 🎙️ OpsPilot AI

## Voice-First Agentic CloudOps Incident Response

**Team:** AgentOps Forge  
**Hackathon:** Build with Gemini by Hack2skill  
**Problem Focus:** Voice-driven agentic workflow automation

---

## 🚀 Overview

**OpsPilot AI** is a voice-first CloudOps incident-response agent designed for hands-busy on-call engineers.

Using **Gemini Live native audio on Google Cloud Vertex AI**, engineers can investigate incidents through natural voice conversations, review operational evidence, request remediation, explicitly approve or reject proposed actions, and verify application recovery from a single interface.

OpsPilot AI combines:

- Real-time native voice interaction
- Gemini function calling
- Deterministic CloudOps tools
- Human-in-the-loop governance
- Live incident monitoring
- Recovery verification
- Workflow timing
- Persistent audit logging

The prototype supports natural **English and Hindi-English code-switched conversations**.

---

## 💡 Problem

During production incidents, on-call engineers frequently switch between:

- Monitoring dashboards
- Application logs
- Incident-management tools
- Operational runbooks
- Remediation consoles
- Collaboration channels

This increases cognitive load during time-sensitive troubleshooting.

Traditional chat interfaces also require engineers to stop what they are doing and interact manually with another application.

OpsPilot AI explores a different operational experience:

> **Talk to the incident-response agent while continuing to work.**

The engineer can investigate, reason about, govern, and verify an incident using a natural voice-driven workflow.

---

## 🎯 Solution

OpsPilot AI implements the following governed incident-response lifecycle:

```text
Voice
  ↓
Investigate
  ↓
Analyze Evidence
  ↓
Recommend Action
  ↓
Human Approval
  ↓
Controlled Remediation
  ↓
Recovery Verification
  ↓
Audit + Timing
```

Gemini handles the conversational and reasoning experience.

Deterministic Python tools control incident investigation, approval enforcement, remediation, and verification.

Gemini **cannot approve its own remediation request**.

---

# 🏗️ Final Architecture

```text
┌───────────────────────────────────────────────┐
│              OpsPilot AI UI                  │
│                  Streamlit                    │
│                                               │
│  Voice Agent       Incident Context           │
│  Agent Status      Live Metrics               │
│  Findings          Approval Controls          │
│  Workflow          Resolution Timing          │
└───────────────────┬───────────────────────────┘
                    │
                    │ Embedded Browser Audio
                    ▼
┌───────────────────────────────────────────────┐
│          Browser Voice Client                 │
│                                               │
│  Microphone Capture                          │
│  PCM Audio Streaming                         │
│  Gemini Audio Playback                       │
└───────────────────┬───────────────────────────┘
                    │
                    │ WebSocket
                    ▼
┌───────────────────────────────────────────────┐
│             FastAPI Voice Backend             │
│                                               │
│  WebSocket Session Management                │
│  Vertex AI Authentication                    │
│  Gemini Live Session                         │
│  Tool Invocation                             │
└───────────────────┬───────────────────────────┘
                    │
                    ▼
┌───────────────────────────────────────────────┐
│              Gemini Live                     │
│           Google Cloud Vertex AI             │
│                                               │
│  Native Audio                                │
│  Conversational Reasoning                    │
│  Function Calling                            │
│  Hindi-English Interaction                   │
└───────────────────┬───────────────────────────┘
                    │
                    │ Tool Calls
                    ▼
┌───────────────────────────────────────────────┐
│         Governed CloudOps Tool Layer          │
│                                               │
│  investigate_incident()                      │
│  request_remediation()                       │
│  verify_incident()                           │
└──────────────┬────────────────┬───────────────┘
               │                │
               ▼                ▼
       Incident State     Approval Store
           SQLite             SQLite
               │                │
               └───────┬────────┘
                       ▼
                 Audit Logging
                    SQLite
```

---

# 🎙️ Voice-First Experience

The engineer starts a Gemini Live session directly from the OpsPilot AI interface.

Example:

> **Engineer:**  
> "OpsPilot, production payment service ka response time bahut high hai. Please investigate incident INC-001."

Gemini invokes the deterministic investigation tool.

OpsPilot then explains the returned evidence through native audio.

Example findings:

- Critical CPU utilization detected
- Application response time is elevated
- High HTTP server error rate detected

The engineer can continue the same natural conversation.

---

# 🔍 Incident Investigation

The prototype contains a simulated production incident:

**Incident:** `INC-001`  
**Application:** `payment-service`  
**Environment:** `PROD`

### Initial simulated metrics

| Metric | Value |
|---|---:|
| CPU utilization | 94% |
| Memory utilization | 72% |
| Response time | 4,800 ms |
| HTTP 5xx errors | 12% |
| Application status | DEGRADED |

The investigation tool analyzes deterministic monitoring evidence rather than allowing Gemini to invent operational metrics.

The prototype identifies CPU saturation as a **possible contributing cause**, rather than claiming an unsupported confirmed root cause.

---

# 🔐 Human-in-the-Loop Governance

Remediation is governed separately from Gemini.

When Gemini determines that remediation is appropriate, it can call:

```text
request_remediation
```

The request is written to the SQLite approval store with:

```text
PENDING
```

The OpsPilot AI interface then presents:

```text
Human approval required

Proposed action:
Restart Application

[ Approve ]    [ Reject ]
```

Gemini does not receive an approval function.

Therefore:

```text
Gemini recommendation ≠ authorization
```

Only an explicit operator decision can move the request from:

```text
PENDING → APPROVED
```

or:

```text
PENDING → DENIED
```

---

# ⚙️ Controlled Remediation

The prototype allowlists only:

```text
restart_application
```

Before execution, the backend atomically transitions the approval:

```text
APPROVED → EXECUTING
```

This prevents the same approval from being reused.

After successful simulated execution:

```text
EXECUTING → EXECUTED
```

The prototype does **not** modify real cloud or production resources.

---

# ✅ Recovery Verification

A remediation is not considered successful merely because execution completed.

OpsPilot automatically verifies application health after remediation.

### Simulated recovered metrics

| Metric | Before | After |
|---|---:|---:|
| CPU utilization | 94% | 35% |
| Memory utilization | 72% | 58% |
| Response time | 4,800 ms | 240 ms |
| HTTP 5xx errors | 12% | 0.2% |
| Status | DEGRADED | HEALTHY |

Only when verification returns:

```text
PASSED
```

can Gemini report that the simulated application has recovered.

---

# 🔄 Governed Agent Workflow

The UI visualizes the current lifecycle:

```text
Investigate → Approve → Remediate → Verify
```

Example successful flow:

```text
✓ Investigate
✓ Approve
✓ Remediate
✓ Verify
```

If the operator rejects remediation:

```text
✓ Investigate
✕ Approval rejected
○ Remediate
○ Verify
```

No remediation occurs.

---

# 🇮🇳 Hindi-English Code Switching

OpsPilot AI was tested using mixed Hindi-English interactions such as:

> "Production payment service ka response time bahut high hai. Please investigate."

and:

> "CPU utilization kitna hai aur application slow kyun ho raha hai?"

The prototype also successfully handled voice interaction while background noise was present during testing.

These are prototype observations and are not presented as formal speech-recognition benchmarks.

---

# ⏱️ Workflow Measurement

OpsPilot records:

- Investigation duration
- End-to-end simulated recovery duration

One recorded prototype run completed the governed recovery workflow in:

```text
35.76 seconds
```

This included the human approval stage.

The investigation function completed below the prototype timer's two-decimal precision and was recorded as:

```text
0.00 seconds
```

These values represent a **simulated prototype workflow**.

They do not establish:

- Production MTTR
- A statistically validated MTTR reduction
- A manual-versus-AI performance improvement

A production evaluation would require comparable baseline incident scenarios and repeated measurements.

---

# 📋 Auditability

OpsPilot records incident lifecycle events in SQLite.

Examples include:

```text
DEMO_STARTED

INVESTIGATION_COMPLETED

REMEDIATION_REQUESTED

REMEDIATION_APPROVED

REMEDIATION_DENIED

REMEDIATION_EXECUTED

RECOVERY_VERIFICATION
```

The complete audit information is preserved even though the primary UI intentionally displays only the operational information required by the engineer.

---

# 🛠️ Technology Stack

| Layer | Technology |
|---|---|
| AI | Gemini Live |
| AI Platform | Google Cloud Vertex AI |
| Voice | Gemini native audio |
| Frontend | Streamlit |
| Browser audio | JavaScript Web Audio API |
| Real-time transport | WebSockets |
| Voice backend | FastAPI |
| ASGI server | Uvicorn |
| Backend | Python |
| Audio format | PCM |
| State store | SQLite |
| Approval store | SQLite |
| Audit store | SQLite |
| Authentication | Google Cloud Application Default Credentials |

---

# 📁 Project Structure

```text
opspilot-ai/
│
├── dashboard.py
│   └── Primary OpsPilot AI agent interface
│
├── voice_client.html
│   └── Browser microphone and Gemini audio playback
│
├── voice_server.py
│   └── FastAPI WebSocket + Gemini Live backend
│
├── incident_tools.py
│   └── Investigation and recovery verification
│
├── incident_metrics.py
│   └── Workflow timing
│
├── incident_state.py
│   └── Persistent simulated incident state
│
├── approval_store.py
│   └── Persistent human approval workflow
│
├── remediation_tools.py
│   └── Remediation controls used during prototype development
│
├── audit_logger.py
│   └── Incident lifecycle audit logging
│
├── test_recovery.py
│   └── Recovery workflow validation
│
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

# 🚀 Local Setup

## Prerequisites

You need:

- Python 3
- Google Cloud CLI
- Google Cloud project
- Vertex AI API enabled
- Working microphone
- Speakers or headphones

Using headphones is recommended to prevent microphone feedback during Gemini Live conversations.

---

## 1. Create the Python environment

```powershell
python -m venv .venv
```

Activate it:

```powershell
.\.venv\Scripts\Activate.ps1
```

---

## 2. Install dependencies

```powershell
python -m pip install -r requirements.txt
```

---

## 3. Authenticate to Google Cloud

```powershell
gcloud auth login
```

Then configure Application Default Credentials:

```powershell
gcloud auth application-default login
```

---

## 4. Configure the project

```powershell
gcloud config set project YOUR_PROJECT_ID
```

Configure the local environment:

```powershell
$env:GOOGLE_CLOUD_PROJECT = (gcloud config get-value project)
$env:GOOGLE_CLOUD_LOCATION = "us-central1"
$env:GOOGLE_GENAI_USE_VERTEXAI = "True"
```

The repository includes:

```text
.env.example
```

as a reference for required configuration.

Do not commit real credentials or tokens.

---

# ▶️ Running OpsPilot AI

OpsPilot requires two local processes.

## Terminal 1: Voice backend

Activate the virtual environment and configure the Google Cloud environment variables.

Then run:

```powershell
python -m uvicorn voice_server:app --host 127.0.0.1 --port 8000
```

Health endpoint:

```text
http://127.0.0.1:8000/health
```

---

## Terminal 2: OpsPilot UI

Activate the same virtual environment.

Run:

```powershell
python -m streamlit run dashboard.py
```

Then open:

```text
http://localhost:8501
```

The user interacts only with the Streamlit OpsPilot AI interface.

FastAPI operates as the real-time audio backend.

---

# 🧪 Demo Flow

Start at:

```text
http://localhost:8501
```

## 1. Start voice

Select:

```text
Start voice
```

## 2. Investigate

Say:

> "OpsPilot, investigate incident INC-001."

OpsPilot retrieves the simulated operational evidence.

## 3. Request remediation

Say:

> "Please remediate the incident using the recommended action."

The dashboard displays the human approval request.

## 4. Approve

Select:

```text
Approve
```

The backend performs the allowlisted simulated action.

## 5. Verify

Recovery verification occurs automatically.

The interface updates from:

```text
DEGRADED
```

to:

```text
HEALTHY
```

and Gemini reports the verified result through native audio.

---

# 🛡️ Safety and Governance

The prototype implements several controls:

### Evidence grounding

Gemini must use tool-returned evidence for operational findings.

### Deterministic tools

Python controls investigation and remediation behavior.

### Allowlisted action

Only:

```text
restart_application
```

is available in the prototype.

### Explicit human approval

Remediation cannot execute while approval is:

```text
PENDING
```

### Approval isolation

Gemini has no function capable of approving remediation.

### Single-use authorization

An approved request is atomically claimed before execution.

### Recovery verification

Execution alone does not establish successful recovery.

### Auditability

Incident lifecycle actions are recorded.

---

# ⚠️ Prototype Limitations

OpsPilot AI is a hackathon prototype.

Current limitations include:

- Monitoring metrics are synthetic.
- Logs are synthetic.
- Remediation is simulated.
- SQLite is used for local state and approvals.
- The application does not authenticate individual operators.
- Browser audio currently targets local development.
- The Web Audio implementation is optimized for prototype demonstration rather than production deployment.
- The prototype does not connect to a real monitoring platform.
- Production MTTR improvement has not been established.

---

# 🔮 Future Enhancements

Potential production evolution includes:

- Google Cloud Monitoring integration
- Application Performance Monitoring integrations
- Incident-management platform integration
- Approved runbook retrieval using RAG
- Operator authentication and RBAC
- Production-grade approval workflows
- Managed state and audit storage
- Real remediation adapters
- Multi-incident support
- Session-scoped incident context
- AudioWorklet-based browser streaming
- Automated rollback
- Manual-vs-agent incident benchmark suite
- Formal MTTR and cost evaluation

---

# 💰 Cost Awareness

The prototype uses Gemini Live through Google Cloud Vertex AI.

During development, Gemini Live usage appeared in Google Cloud live billing data, with hackathon promotional credits being consumed.

Exact production cost depends on:

- Session duration
- Audio usage
- Model pricing
- Request volume
- Cloud infrastructure used around the agent

For this prototype, cost is monitored through Google Cloud Billing rather than estimated as a fixed production cost.

---

# 🏆 Hackathon Alignment

OpsPilot AI directly focuses on the feedback received during idea evaluation:

### Voice-first interaction

Gemini Live native audio is the primary interaction model, not an optional chatbot feature.

### Hands-busy operations

The engineer can investigate and control an incident through natural conversation.

### Code-switched conversation

Hindi-English interaction is supported in the prototype.

### Noisy environment

The voice workflow was successfully tested with background noise during prototype testing.

### Human governance

Agent recommendations cannot directly authorize remediation.

### Measurable workflow

Investigation and recovery duration are instrumented.

---

## Team

**AgentOps Forge**

Built for **Hack2skill Build with Gemini**.

---

## Disclaimer

This repository contains a prototype built for hackathon demonstration.

All incident metrics, application logs, remediation operations, and recovered-state values used by the demonstration are synthetic.

**No production infrastructure is modified by the current implementation.**
