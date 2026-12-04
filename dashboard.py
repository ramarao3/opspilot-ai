import json
import streamlit as st

from incident_state import load_incident_state
from audit_logger import get_events


# ============================================================
# PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="OpsPilot AI",
    page_icon="🎙️",
    layout="wide",
    initial_sidebar_state="collapsed",
)


# ============================================================
# STYLING
# ============================================================

st.markdown(
    """
    <style>

    .stApp {
        background-color: #0b1220;
        color: #e5e7eb;
    }

    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2rem;
    }

    h1, h2, h3 {
        color: #f8fafc !important;
    }

    div[data-testid="stMetric"] {
        background-color: #1e293b;
        padding: 15px;
        border-radius: 10px;
        border: 1px solid #334155;
    }

    div[data-testid="stMetricLabel"] {
        color: #cbd5e1;
    }

    div[data-testid="stMetricValue"] {
        color: #f8fafc;
    }

    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# CONSTANTS
# ============================================================

INCIDENT_ID = "INC-001"


# ============================================================
# AUDIT EVENT RETRIEVAL
# ============================================================

def get_current_demo_events():

    events = get_events(INCIDENT_ID)

    start_index = 0

    for index, event in enumerate(events):

        if event["event_type"] == "DEMO_STARTED":
            start_index = index

    return events[start_index:]


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def format_duration(value):

    if value is None:
        return "Pending"

    try:
        return f"{float(value):.2f} sec"

    except (ValueError, TypeError):
        return "Unavailable"


def format_metric(metrics, key, unit):

    value = metrics.get(key)

    if value is None:
        return "N/A"

    return f"{value}{unit}"


def get_event_details(event):

    details = event.get("details", {})

    if isinstance(details, dict):
        return details

    try:
        return json.loads(details)

    except (TypeError, ValueError):
        return {}


# ============================================================
# MAIN DASHBOARD
# ============================================================

@st.fragment(run_every="2s")
def render_dashboard():

    # Read the latest SQLite state on every refresh.

    incident = load_incident_state(INCIDENT_ID)

    events = get_current_demo_events()

    if incident is None:

        st.warning(
            "Waiting for incident state from Gemini Live..."
        )

        return

    metrics = incident.get("metrics") or {}

    status = incident.get("status", "UNKNOWN")

    verification = incident.get(
        "verification",
        "NOT_RUN"
    )

    investigation_time = incident.get(
        "investigation_seconds"
    )

    recovery_time = incident.get(
        "recovery_seconds"
    )

    # ========================================================
    # VOICE-FIRST LAYOUT
    # ========================================================

    left, right = st.columns(
        [3, 2],
        gap="large"
    )

    # ========================================================
    # LEFT PANEL: GEMINI LIVE ASSISTANT
    # ========================================================

    with left:

        st.header("🎙️ Gemini Live Assistant")

        st.info(
            "Voice-first CloudOps incident response "
            "powered by Gemini Live Native Audio."
        )

        st.caption(
            "Voice input and output are handled by "
            "the local Gemini Live Python application."
        )

        st.subheader("🤖 Agent Activity")

        if not events:

            st.info("Waiting for agent activity...")

        else:

            event_labels = {
                "DEMO_STARTED":
                    "🚀 Demonstration started",

                "INVESTIGATION_COMPLETED":
                    "🔍 Investigation completed",

                "REMEDIATION_REQUESTED":
                    "🔐 Human approval requested",

                "REMEDIATION_APPROVED":
                    "✅ Remediation approved",

                "REMEDIATION_DENIED":
                    "❌ Remediation denied",

                "REMEDIATION_EXECUTED":
                    "⚙️ Simulated remediation executed",

                "RECOVERY_VERIFICATION":
                    "✅ Recovery verification completed",
            }

            for event in reversed(events[-6:]):

                event_type = event["event_type"]

                label = event_labels.get(
                    event_type,
                    event_type.replace("_", " ")
                )

                timestamp = event["created_at"]

                if event_type == "REMEDIATION_REQUESTED":

                    st.warning(
                        f"{label}\n\n{timestamp}"
                    )

                elif event_type == "REMEDIATION_DENIED":

                    st.error(
                        f"{label}\n\n{timestamp}"
                    )

                elif event_type in [
                    "REMEDIATION_APPROVED",
                    "REMEDIATION_EXECUTED",
                ]:

                    st.success(
                        f"{label}\n\n{timestamp}"
                    )

                elif event_type == "RECOVERY_VERIFICATION":

                    if verification == "PASSED":
                        st.success(
                            f"{label}\n\n{timestamp}"
                        )
                    else:
                        st.info(
                            f"{label}\n\n{timestamp}"
                        )

                else:

                    st.info(
                        f"{label}\n\n{timestamp}"
                    )

        # ----------------------------------------------------
        # INVESTIGATION FINDINGS
        # ----------------------------------------------------

        st.subheader("🔍 Investigation Findings")

        investigation_events = [
            event
            for event in events
            if event["event_type"]
            == "INVESTIGATION_COMPLETED"
        ]

        if investigation_events:

            latest = investigation_events[-1]

            details = get_event_details(latest)

            findings = details.get(
                "findings", []
            )

            if findings:

                for finding in findings:
                    st.warning(finding)

            else:
                st.info(
                    "Investigation completed. "
                    "No findings were recorded."
                )

        else:

            st.info(
                "Investigation has not started."
            )

    # ========================================================
    # RIGHT PANEL: INCIDENT MONITORING
    # ========================================================

    with right:

        st.header("🚨 Incident Overview")

        st.write(
            f"**Incident ID:** {INCIDENT_ID}"
        )

        st.write(
            "**Application:**",
            incident.get("application", "N/A")
        )

        st.write(
            "**Environment:**",
            incident.get("environment", "N/A")
        )

        if status == "HEALTHY":

            st.success(
                "🟢 Application HEALTHY"
            )

        elif status == "DEGRADED":

            st.error(
                "🔴 Application DEGRADED"
            )

        else:

            st.warning(
                f"Application status: {status}"
            )

        # ----------------------------------------------------
        # ENVIRONMENT METRICS
        # ----------------------------------------------------

        st.subheader("📊 Environment Metrics")

        col1, col2 = st.columns(2)

        with col1:

            st.metric(
                "CPU Utilization",
                format_metric(
                    metrics,
                    "cpu_percent",
                    "%"
                )
            )

        with col2:

            st.metric(
                "Memory Utilization",
                format_metric(
                    metrics,
                    "memory_percent",
                    "%"
                )
            )

        col3, col4 = st.columns(2)

        with col3:

            st.metric(
                "Response Time",
                format_metric(
                    metrics,
                    "response_time_ms",
                    " ms"
                )
            )

        with col4:

            st.metric(
                "HTTP 5xx Errors",
                format_metric(
                    metrics,
                    "http_5xx_percent",
                    "%"
                )
            )

        # ----------------------------------------------------
        # PERFORMANCE METRICS
        # ----------------------------------------------------

        st.subheader("⏱️ Performance Metrics")

        col1, col2 = st.columns(2)

        with col1:

            st.metric(
                "Investigation Duration",
                format_duration(
                    investigation_time
                )
            )

        with col2:

            st.metric(
                "Recovery Duration",
                format_duration(
                    recovery_time
                )
            )

        st.caption(
            "Measured simulated workflow duration. "
            "Not production MTTR."
        )

        # ----------------------------------------------------
        # RECOVERY VERIFICATION
        # ----------------------------------------------------

        st.subheader("✅ Recovery Verification")

        if verification == "PASSED":

            st.success(
                "Recovery verification PASSED"
            )

        elif verification == "FAILED":

            st.error(
                "Recovery verification FAILED"
            )

        else:

            st.info(
                "Recovery verification pending"
            )

    # ========================================================
    # INCIDENT LIFECYCLE
    # ========================================================

    st.divider()

    st.header("🔄 Incident Response Lifecycle")

    event_types = {
        event["event_type"]
        for event in events
    }

    stages = [
        (
            "Investigation",
            "INVESTIGATION_COMPLETED"
        ),
        (
            "Approval",
            "REMEDIATION_APPROVED"
        ),
        (
            "Remediation",
            "REMEDIATION_EXECUTED"
        ),
        (
            "Verification",
            "RECOVERY_VERIFICATION"
        ),
    ]

    columns = st.columns(4)

    for column, (label, event_type) in zip(
        columns,
        stages
    ):

        completed = event_type in event_types

        if label == "Verification":

            completed = (
                completed
                and verification == "PASSED"
            )

        with column:

            if completed:

                st.success(
                    f"✅ {label}"
                )

            else:

                st.info(
                    f"⏳ {label}"
                )

    # ========================================================
    # BEFORE AND AFTER METRICS
    # ========================================================

    st.divider()

    st.header("📈 Simulated Recovery Impact")

    if verification == "PASSED":

        before = {
            "CPU": "94%",
            "Memory": "72%",
            "Response Time": "4800 ms",
            "HTTP 5xx": "12%",
        }

        after = {
            "CPU": format_metric(
                metrics,
                "cpu_percent",
                "%"
            ),
            "Memory": format_metric(
                metrics,
                "memory_percent",
                "%"
            ),
            "Response Time": format_metric(
                metrics,
                "response_time_ms",
                " ms"
            ),
            "HTTP 5xx": format_metric(
                metrics,
                "http_5xx_percent",
                "%"
            ),
        }

        before_col, after_col = st.columns(2)

        with before_col:

            st.error("Before Remediation")

            for key, value in before.items():

                st.write(
                    f"**{key}:** {value}"
                )

        with after_col:

            st.success("After Remediation")

            for key, value in after.items():

                st.write(
                    f"**{key}:** {value}"
                )

    else:

        st.info(
            "Before-and-after comparison will appear "
            "after successful recovery verification."
        )

    # ========================================================
    # APPLICATION LOGS
    # ========================================================

    st.divider()

    st.header("📋 Application Logs")

    logs = incident.get("logs") or []

    if logs:

        for log in logs:

            st.code(
                str(log),
                language=None
            )

    else:

        st.info(
            "No application logs available."
        )

    # ========================================================
    # AUDIT TRAIL
    # ========================================================

    st.divider()

    st.header("📝 Current Demo Audit Trail")

    if events:

        rows = []

        for event in events:

            details = get_event_details(event)

            rows.append({
                "Timestamp": event["created_at"],
                "Event": event["event_type"],
                "Details": json.dumps(details),
            })

        st.dataframe(
            rows,
            use_container_width=True,
            hide_index=True,
        )

    else:

        st.info(
            "No audit events recorded."
        )


# ============================================================
# HEADER
# ============================================================

st.title("🎙️ OpsPilot AI")

st.subheader(
    "Voice-First Agentic CloudOps Incident Response"
)

st.caption(
    "Powered by Gemini Live | "
    "AgentOps Forge | Hack2skill Build with Gemini"
)

st.warning(
    "SIMULATED DEMO: Monitoring metrics and remediation "
    "actions are synthetic. No production resources "
    "are modified."
)


# ============================================================
# RENDER LIVE DASHBOARD
# ============================================================

render_dashboard()


# ============================================================
# FOOTER
# ============================================================

st.divider()

st.caption(
    "OpsPilot AI | Gemini Live Native Audio | "
    "Human-in-the-Loop CloudOps Automation"
)