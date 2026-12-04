# 🎙️ OpsPilot AI

### Voice-First Agentic CloudOps Incident Response

**Team:** AgentOps Forge  
**Hackathon:** Hack2skill Build with Gemini

## Overview

OpsPilot AI is a Gemini Live-powered, voice-first CloudOps
incident-response assistant designed for hands-busy on-call
engineers.

It enables engineers to investigate incidents, receive
evidence-based recommendations, approve remediation actions,
and verify recovery through natural voice conversations.

## Problem Statement

On-call engineers often navigate multiple monitoring tools,
logs, and operational runbooks during production incidents.

OpsPilot AI explores how real-time voice interaction can
reduce operational friction while maintaining human oversight.

## Key Features

- Gemini Live native audio interaction
- Hindi-English code-switching
- Voice-driven incident investigation
- Gemini function calling
- Simulated monitoring metrics and logs
- Human-in-the-loop remediation approval
- Controlled simulated remediation
- Post-remediation recovery verification
- Live Streamlit dashboard
- SQLite audit logging
- Investigation and recovery timing

## Solution Architecture

Voice Input
    |
    v
Gemini Live API (Vertex AI)
    |
    v
Python Agent Tools
    |
    +-- Incident Investigation
    |
    +-- Remediation Approval
    |
    +-- Simulated Remediation
    |
    +-- Recovery Verification
    |
    v
SQLite State and Audit Logging
    |
    v
Streamlit Monitoring Dashboard

## Technology Stack

| Component | Technology |
|---|---|
| AI | Gemini Live API |
| Cloud AI Platform | Google Cloud Vertex AI |
| Backend | Python |
| Audio | sounddevice |
| Frontend | Streamlit |
| Database | SQLite |
| Authentication | Google Cloud ADC |

## Demo Scenario

**Incident:** INC-001  
**Application:** payment-service  
**Environment:** Simulated PROD

### Initial Incident Metrics

| Metric | Value |
|---|---:|
| CPU | 94% |
| Memory | 72% |
| Response Time | 4800 ms |
| HTTP 5xx Errors | 12% |

### Simulated Recovery Metrics

| Metric | Value |
|---|---:|
| CPU | 35% |
| Memory | 58% |
| Response Time | 240 ms |
| HTTP 5xx Errors | 0.2% |

These values are synthetic and used exclusively
for prototype demonstration.

## Prototype Measurements

One recorded demonstration produced:

- Investigation duration: 0.00 seconds (rounded)
- AI-assisted workflow recovery duration: 35.76 seconds
- Recovery verification: PASSED

The timer starts when the investigation tool is invoked
and ends after recovery verification.

These measurements do not establish production MTTR
improvement or a manual-versus-AI performance comparison.

## Local Setup

### Prerequisites

- Python
- Google Cloud project with Vertex AI access
- Google Cloud CLI
- Application Default Credentials
- Working microphone and speakers

### Install Dependencies

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### Authenticate

```powershell
gcloud auth application-default login
```

### Configure Environment

```powershell
$env:GOOGLE_CLOUD_PROJECT = (gcloud config get-value project)
$env:GOOGLE_CLOUD_LOCATION = "us-central1"
$env:GOOGLE_GENAI_USE_VERTEXAI = "True"
```

### Start Gemini Live

```powershell
python live_test.py
```

### Start Dashboard

In a separate terminal:

```powershell
python -m streamlit run dashboard.py
```

Open the local Streamlit URL displayed in the terminal.

## Security and Governance

- Remediation requires explicit human approval.
- Only allowlisted remediation actions are accepted.
- Approval requests cannot be reused.
- Incident actions are recorded in SQLite.
- The prototype does not modify production resources.

## Limitations

- Monitoring data is simulated.
- Remediation is simulated.
- Operator approval is provided through the terminal.
- Voice input is handled by the Python backend,
  not directly through the Streamlit dashboard.
- Workflow timing does not represent production MTTR.
- SQLite provides local prototype persistence,
  not production-grade multi-user governance.

## Future Enhancements

- Real cloud monitoring integrations
- Runbook retrieval and grounding
- Browser-based native audio
- Operator authentication and authorization
- Persistent incident session management
- Production-grade audit controls
- Manual versus AI-assisted MTTR benchmarking

## Hackathon

Built by **AgentOps Forge** for
**Hack2skill Build with Gemini**.
