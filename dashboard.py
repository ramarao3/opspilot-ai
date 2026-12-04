import html
import json

import streamlit as st
import streamlit.components.v1 as components

from incident_state import load_incident_state
from audit_logger import get_events, log_event
from approval_store import get_pending_approvals, decide_approval

st.set_page_config(
    page_title="OpsPilot AI",
    page_icon="🎙️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

INCIDENT_ID = "INC-001"
VOICE_UI_URL = "http://127.0.0.1:8000/voice"

st.markdown(
    """
    <style>
    :root { color-scheme: dark; }
    html, body, .stApp, [data-testid="stAppViewContainer"] {
        background: #09111f !important;
        color: #e8eef8 !important;
        font-family: Inter, "Segoe UI", system-ui, -apple-system, BlinkMacSystemFont, sans-serif;
    }
    [data-testid="stMain"] { background: transparent !important; }
    .block-container { max-width: 1240px; padding-top: 1.25rem; padding-bottom: 1.4rem; }
    #MainMenu, footer { visibility: hidden; }
    header[data-testid="stHeader"] { background: transparent; }
    .stApp p, .stApp span, .stApp label, .stApp h1, .stApp h2, .stApp h3, .stApp h4 { color: #e8eef8; }
    [data-testid="stCaptionContainer"] p { color: #8190a8 !important; font-size: 12px !important; }

    .brand-row { display:flex; align-items:center; gap:12px; }
    .brand-icon {
        width:42px; height:42px; border-radius:13px; display:flex; align-items:center; justify-content:center;
        background:linear-gradient(135deg,#2563eb,#7c3aed); color:#fff !important; font-size:20px; font-weight:800;
        box-shadow:0 8px 28px rgba(37,99,235,.22);
    }
    .brand-title { color:#f8fafc !important; font-size:23px; font-weight:750; line-height:1.1; }
    .brand-subtitle { color:#8b9ab2 !important; font-size:12.5px; margin-top:3px; }
    .badge {
        display:inline-flex; align-items:center; gap:8px; padding:8px 12px; background:#101a2b;
        border:1px solid #22324a; border-radius:999px; color:#cbd5e1 !important; font-size:12px; font-weight:650;
    }
    .dot { width:8px; height:8px; border-radius:50%; background:#22c55e; box-shadow:0 0 8px rgba(34,197,94,.75); }
    .section-label { color:#63728a !important; font-size:10.5px; font-weight:750; letter-spacing:.11em; text-transform:uppercase; margin-bottom:8px; }

    .voice-shell {
        background:linear-gradient(145deg,rgba(24,58,118,.42),rgba(49,30,93,.24)); border:1px solid #29446e;
        border-radius:18px; padding:17px 18px 12px; box-shadow:0 16px 40px rgba(0,0,0,.16);
    }
    .voice-title { color:#f8fafc !important; font-size:17px; font-weight:700; }
    .voice-subtitle { color:#9bbaf0 !important; font-size:12.5px; margin-top:3px; margin-bottom:9px; }
    iframe { background:#0d1728 !important; border:1px solid #263953 !important; border-radius:14px !important; }

    .agent-card { margin-top:13px; padding:14px 16px; background:#101a2b; border:1px solid #22324a; border-radius:14px; }
    .agent-kicker { color:#60a5fa !important; font-size:10px; letter-spacing:.11em; text-transform:uppercase; font-weight:800; }
    .agent-title { color:#f8fafc !important; font-size:16px; font-weight:700; margin-top:4px; }
    .agent-copy { color:#8b9ab2 !important; font-size:12.5px; margin-top:3px; }
    .finding { color:#c8d3e3 !important; font-size:12.5px; line-height:1.45; padding:5px 0; }
    .finding-mark { color:#60a5fa !important; margin-right:7px; }

    .context-card { background:#0e1828; border:1px solid #22324a; border-radius:17px; padding:17px; }
    .app-name { color:#f8fafc !important; font-size:18px; font-weight:720; }
    .app-meta { color:#687991 !important; font-size:11.5px; margin-top:2px; margin-bottom:11px; }
    .health { padding:9px 11px; border-radius:10px; font-size:12.5px; font-weight:700; margin-bottom:12px; }
    .health-bad { color:#fda4af !important; background:rgba(225,29,72,.10); border:1px solid rgba(244,63,94,.26); }
    .health-good { color:#6ee7b7 !important; background:rgba(5,150,105,.11); border:1px solid rgba(16,185,129,.28); }
    .health-other { color:#fcd34d !important; background:rgba(217,119,6,.10); border:1px solid rgba(245,158,11,.26); }

    div[data-testid="stMetric"] { background:#101a2b; border:1px solid #22324a; border-radius:12px; padding:12px 13px; }
    div[data-testid="stMetricLabel"], div[data-testid="stMetricLabel"] p { color:#8291a8 !important; font-size:11px !important; }
    div[data-testid="stMetricValue"], div[data-testid="stMetricValue"] div { color:#f8fafc !important; font-size:19px !important; font-weight:700 !important; }

    .approval-card { margin-top:13px; padding:13px 15px; background:rgba(120,53,15,.16); border:1px solid rgba(245,158,11,.34); border-radius:13px; }
    .approval-title { color:#f8c555 !important; font-size:12.5px; font-weight:750; }
    .approval-action { color:#f8fafc !important; font-size:15px; font-weight:700; margin-top:5px; }
    .approval-copy { color:#8b9ab2 !important; font-size:11.5px; margin-top:3px; }

    .stage { padding:9px 5px; border-radius:10px; text-align:center; font-size:11.5px; font-weight:700; }
    .stage-done { color:#6ee7b7 !important; background:rgba(5,150,105,.10); border:1px solid rgba(16,185,129,.26); }
    .stage-active { color:#93c5fd !important; background:rgba(37,99,235,.12); border:1px solid rgba(59,130,246,.34); }
    .stage-wait { color:#65758e !important; background:#0e1828; border:1px solid #22324a; }

    div.stButton > button { min-height:39px; border-radius:10px; font-weight:700; color:#f8fafc !important; background:#172238; border-color:#33445e; }
    div.stButton > button:hover { color:#fff !important; background:#203655; border-color:#60a5fa; }
    div.stButton > button[kind="primary"] { color:#fff !important; background:#2563eb; border-color:#3b82f6; }
    div[data-testid="stAlert"] p { color:#e8eef8 !important; }
    </style>
    """,
    unsafe_allow_html=True,
)


def get_demo_events():
    events = get_events(INCIDENT_ID)
    start_index = 0
    for index, event in enumerate(events):
        if event.get("event_type") == "DEMO_STARTED":
            start_index = index
    return events[start_index:]


def event_details(event):
    value = event.get("details", {})
    if isinstance(value, dict):
        return value
    try:
        return json.loads(value)
    except (TypeError, ValueError, json.JSONDecodeError):
        return {}


def fmt_duration(value):
    if value is None:
        return "—"
    try:
        return f"{float(value):.1f}s"
    except (TypeError, ValueError):
        return "—"


def fmt_metric(value, suffix):
    return "—" if value is None else f"{value}{suffix}"


def agent_status(events):
    if not events:
        return "Ready", "Start a voice session to begin."
    mapping = {
        "DEMO_STARTED": ("Listening", "Ask OpsPilot to investigate INC-001."),
        "INVESTIGATION_COMPLETED": ("Investigation complete", "Evidence analyzed. Review the findings and continue naturally."),
        "REMEDIATION_REQUESTED": ("Waiting for approval", "A proposed action requires your authorization."),
        "REMEDIATION_APPROVED": ("Approval received", "Executing the authorized simulated action."),
        "REMEDIATION_DENIED": ("Action cancelled", "The operator rejected remediation. No action was performed."),
        "REMEDIATION_EXECUTED": ("Remediation complete", "Checking application health."),
        "RECOVERY_VERIFICATION": ("Recovery verified", "The simulated application is healthy."),
        "REMEDIATION_APPROVAL_TIMEOUT": ("Approval expired", "No remediation was executed."),
    }
    return mapping.get(events[-1].get("event_type"), ("Working", "OpsPilot is processing the incident."))


brand_col, badge_col = st.columns([4, 1])
with brand_col:
    st.markdown(
        """
        <div class="brand-row">
            <div class="brand-icon">✦</div>
            <div>
                <div class="brand-title">OpsPilot AI</div>
                <div class="brand-subtitle">Voice-first incident response for on-call engineers</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with badge_col:
    st.markdown(
        """
        <div style="display:flex;justify-content:flex-end;padding-top:5px;">
            <div class="badge"><div class="dot"></div>Gemini Live</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.write("")


def render_voice():
    st.markdown(
        """
        <div class="voice-shell">
            <div class="voice-title">Talk to OpsPilot</div>
            <div class="voice-subtitle">Continuous native-audio session · English or Hindi-English</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    components.iframe(VOICE_UI_URL, height=190, scrolling=False)


@st.fragment(run_every="1s")
def render_agent():
    events = get_demo_events()
    title, message = agent_status(events)
    st.markdown(
        f"""
        <div class="agent-card">
            <div class="agent-kicker">Current agent action</div>
            <div class="agent-title">{html.escape(str(title))}</div>
            <div class="agent-copy">{html.escape(str(message))}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    investigations = [e for e in events if e.get("event_type") == "INVESTIGATION_COMPLETED"]
    if investigations:
        findings = event_details(investigations[-1]).get("findings") or []
        if findings:
            st.markdown('<div class="section-label" style="margin-top:14px;">Key findings</div>', unsafe_allow_html=True)
            for finding in findings[:3]:
                st.markdown(
                    f'<div class="finding"><span class="finding-mark">•</span>{html.escape(str(finding))}</div>',
                    unsafe_allow_html=True,
                )

    pending = [r for r in get_pending_approvals() if r.get("incident_id") == INCIDENT_ID]
    if not pending:
        return

    request = pending[0]
    approval_id = request["approval_id"]
    action = request["action"]
    action_label = action.replace("_", " ").title()
    st.markdown(
        f"""
        <div class="approval-card">
            <div class="approval-title">Human approval required</div>
            <div class="approval-action">{html.escape(action_label)}</div>
            <div class="approval-copy">Simulated execution · No production resources modified</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    approve_col, reject_col = st.columns(2)
    with approve_col:
        if st.button("Approve", key=f"approve_{approval_id}", type="primary", use_container_width=True):
            result = decide_approval(approval_id, True)
            if result.get("status") == "APPROVED":
                log_event(INCIDENT_ID, "REMEDIATION_APPROVED", {
                    "approval_id": approval_id,
                    "action": action,
                    "approval_method": "DASHBOARD",
                    "execution_mode": "SIMULATED",
                })
            st.rerun()
    with reject_col:
        if st.button("Reject", key=f"reject_{approval_id}", use_container_width=True):
            result = decide_approval(approval_id, False)
            if result.get("status") == "DENIED":
                log_event(INCIDENT_ID, "REMEDIATION_DENIED", {
                    "approval_id": approval_id,
                    "action": action,
                    "approval_method": "DASHBOARD",
                })
            st.rerun()


@st.fragment(run_every="2s")
def render_context():
    incident = load_incident_state(INCIDENT_ID)
    if not incident:
        st.info("Waiting for incident context.")
        return

    metrics = incident.get("metrics") or {}
    status = incident.get("status", "UNKNOWN")
    app_name = html.escape(str(incident.get("application", "payment-service")))
    environment = html.escape(str(incident.get("environment", "PROD")))

    st.markdown('<div class="context-card">', unsafe_allow_html=True)
    st.markdown('<div class="section-label">Incident context</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="app-name">{app_name}</div><div class="app-meta">{INCIDENT_ID} · {environment}</div>', unsafe_allow_html=True)

    if status == "HEALTHY":
        health_class, health_text = "health health-good", "● Healthy · Recovery verified"
    elif status == "DEGRADED":
        health_class, health_text = "health health-bad", "● Degraded · Action required"
    else:
        health_class, health_text = "health health-other", f"● {html.escape(str(status))}"
    st.markdown(f'<div class="{health_class}">{health_text}</div>', unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    c1.metric("CPU", fmt_metric(metrics.get("cpu_percent"), "%"))
    c2.metric("Latency", fmt_metric(metrics.get("response_time_ms"), " ms"))
    st.metric("HTTP 5xx", fmt_metric(metrics.get("http_5xx_percent"), "%"))
    st.markdown('</div>', unsafe_allow_html=True)


@st.fragment(run_every="2s")
def render_workflow():
    events = get_demo_events()
    event_types = {e.get("event_type") for e in events}
    incident = load_incident_state(INCIDENT_ID) or {}
    verification = incident.get("verification")

    stages = [
        ("Investigate", "INVESTIGATION_COMPLETED"),
        ("Approve", "REMEDIATION_APPROVED"),
        ("Remediate", "REMEDIATION_EXECUTED"),
        ("Verify", "RECOVERY_VERIFICATION"),
    ]
    flags = []
    for name, event_type in stages:
        done = event_type in event_types
        if name == "Verify":
            done = done and verification == "PASSED"
        flags.append(done)

    active = len(flags)
    for idx, done in enumerate(flags):
        if not done:
            active = idx
            break

    cols = st.columns(4)
    for idx, (name, _) in enumerate(stages):
        if flags[idx]:
            css, symbol = "stage stage-done", "✓"
        elif idx == active:
            css, symbol = "stage stage-active", "●"
        else:
            css, symbol = "stage stage-wait", "○"
        cols[idx].markdown(f'<div class="{css}">{symbol}&nbsp; {name}</div>', unsafe_allow_html=True)

    st.write("")
    t1, t2 = st.columns(2)
    t1.metric("Investigation", fmt_duration(incident.get("investigation_seconds")))
    t2.metric("Resolution", fmt_duration(incident.get("recovery_seconds")))


left, right = st.columns([1.6, 1], gap="large")
with left:
    render_voice()
    render_agent()
with right:
    render_context()

st.write("")
st.markdown('<div class="section-label">Response workflow</div>', unsafe_allow_html=True)
render_workflow()

st.caption("Simulated CloudOps environment · Human approval required before remediation · No production resources are modified")
