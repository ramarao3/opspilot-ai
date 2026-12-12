"""OpsPilot AI v2 local demo dashboard. No changes to the v1 dashboard."""
import os
import html
import streamlit as st
import streamlit.components.v1 as components

import sqlite3
from urllib.parse import quote
from shared_incident_bridge_v2 import SharedIncidentBridge, ALLOWED
import session_security_v2 as security
from runbook_retriever import RunbookRetriever

st.set_page_config(page_title="OpsPilot AI v2", page_icon="🎙️", layout="wide", initial_sidebar_state="collapsed")
VOICE_URL = os.getenv("OPSPILOT_VOICE_URL", "http://127.0.0.1:8000/voice")
bridge = SharedIncidentBridge()
bridge.initialize_missing()
if 'opspilot_session' not in st.session_state:
    # Anonymous local-demo session, NOT verified user authentication.
    st.session_state.opspilot_session = security.create_session('anonymous-demo')
SESSION_TOKEN = st.session_state.opspilot_session

st.markdown("""
<style>
:root {color-scheme:dark}
.stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"] {background:#09111f!important;color:#e8eef8!important;font-family:'Segoe UI',system-ui,sans-serif}
.block-container {max-width:1240px;padding-top:1.4rem;padding-bottom:2rem}
#MainMenu,footer {visibility:hidden}
header[data-testid="stHeader"] {background:transparent}
.stApp h1,.stApp h2,.stApp h3,.stApp p,.stApp label {color:#e8eef8}
[data-testid="stCaptionContainer"] p {color:#9aafca!important}
/* Unified surfaces */
.op-card,.op-metric,.op-action,.op-step {background:#101d31!important;border:1px solid #293c58!important;border-radius:14px!important;color:#e8eef8!important}
.op-card {padding:18px;margin-bottom:14px}
.op-metric {padding:14px;min-height:91px}
.op-metric-label {color:#9aafca!important;font-size:12px;font-weight:500}
.op-metric-value {color:#f8fafc!important;font-size:23px;font-weight:700;margin-top:7px;overflow-wrap:anywhere}
.op-eyebrow {color:#76adff!important;font-size:11px;font-weight:750;letter-spacing:.1em;text-transform:uppercase}
.op-title {font-size:26px;color:#f8fafc!important;font-weight:750}
.op-sub {font-size:13px;color:#9aafca!important}
.op-service {font-size:19px;color:#f8fafc!important;font-weight:700;margin:5px 0}
.op-status {display:inline-block;padding:8px 12px;border-radius:9px;font-size:12px;font-weight:700;margin-top:12px}
.op-status-bad {background:#452333;color:#fecaca!important;border:1px solid #924152}
.op-status-good {background:#123e32;color:#a7f3d0!important;border:1px solid #21755d}
.op-status-wait {background:#3a3522;color:#fde68a!important;border:1px solid #786a34}
.op-action {padding:16px;margin-bottom:10px}
.op-action-title {color:#fcd34d!important;font-size:14px;font-weight:700}
.op-step {padding:12px 6px;text-align:center;font-size:12px;font-weight:700}
.op-step-done {background:#123e32!important;color:#a7f3d0!important;border-color:#21755d!important}
.op-step-active {background:#183c72!important;color:#bfdbfe!important;border-color:#4778bb!important}
/* Native controls get the same dark palette, including secondary Reject */
div.stButton button,div.stButton button[kind="secondary"],
button[data-testid="stBaseButton-secondary"] {background:#172a43!important;color:#f8fafc!important;border:1px solid #3c5272!important;border-radius:10px!important;min-height:42px;font-weight:650}
div.stButton button:hover {background:#213b5d!important;color:#fff!important;border-color:#76adff!important}
div.stButton button[kind="primary"],button[data-testid="stBaseButton-primary"] {background:#2563eb!important;color:#fff!important;border-color:#3b82f6!important}
div.stButton button p,div.stButton button span {color:inherit!important}
[data-testid="stSelectbox"] label {color:#c7d7ed!important}
[data-baseweb="select"]>div {background:#14233a!important;color:#f8fafc!important;border:1px solid #3c5272!important}
[data-baseweb="select"] * {color:#f8fafc!important}
iframe {border:0!important;border-radius:0!important;background:transparent!important;box-shadow:none!important;}
[data-testid="stIFrame"] {border:0!important;background:transparent!important;padding:0!important;}

/* Streamlit BaseWeb dropdown: closed control and opened list share dark theme. */
div[data-testid="stSelectbox"] div[data-baseweb="select"] > div,
div[data-testid="stSelectbox"] [role="combobox"],
div[data-testid="stSelectbox"] [data-baseweb="select"] {
  background-color:#101d31!important;
  color:#f8fafc!important;
  border-color:#293c58!important;
}
div[data-testid="stSelectbox"] [data-baseweb="select"] span,
div[data-testid="stSelectbox"] [data-baseweb="select"] input,
div[data-testid="stSelectbox"] [data-baseweb="select"] svg,
div[data-testid="stSelectbox"] [role="combobox"] * {
  color:#f8fafc!important;
  fill:#9aafca!important;
  -webkit-text-fill-color:#f8fafc!important;
}
/* Dropdown popover is rendered in a portal outside the select widget. */
[data-baseweb="popover"] [data-baseweb="menu"],
[data-baseweb="popover"] [role="listbox"],
[data-baseweb="popover"] ul,
[data-baseweb="menu"] {
  background:#101d31!important;
  border:1px solid #293c58!important;
  color:#f8fafc!important;
}
[data-baseweb="popover"] [role="option"],
[data-baseweb="popover"] li,
[data-baseweb="menu"] li {
  background:#101d31!important;
  color:#f8fafc!important;
}
[data-baseweb="popover"] [role="option"] *,
[data-baseweb="popover"] li * {color:#f8fafc!important;-webkit-text-fill-color:#f8fafc!important;}
[data-baseweb="popover"] [aria-selected="true"],
[data-baseweb="popover"] [role="option"]:hover,
[data-baseweb="popover"] li:hover {background:#1c3455!important;}

/* Streamlit dropdown in both closed and portal-open states */
[data-testid="stSelectbox"] [data-baseweb="select"] > div,
[data-testid="stSelectbox"] [role="combobox"] {
 background-color:#101d31!important;color:#f8fafc!important;
 border:1px solid #293c58!important;
}
[data-testid="stSelectbox"] [role="combobox"] *,
[data-testid="stSelectbox"] [data-baseweb="select"] * {
 color:#f8fafc!important;-webkit-text-fill-color:#f8fafc!important;
}
[data-baseweb="popover"] [role="listbox"],
[data-baseweb="popover"] [data-baseweb="menu"],
[data-baseweb="popover"] [role="option"],
[data-baseweb="popover"] li {
 background-color:#101d31!important;color:#f8fafc!important;
}
[data-baseweb="popover"] [role="option"] *,
[data-baseweb="popover"] li * {color:#f8fafc!important;}
[data-baseweb="popover"] [aria-selected="true"],
[data-baseweb="popover"] [role="option"]:hover {background:#1c3455!important;}
</style>
""", unsafe_allow_html=True)


def esc(value):
    return html.escape(str(value), quote=True)


def metric_card(label, value):
    st.markdown(
        f'<div class="op-metric"><div class="op-metric-label">{esc(label)}</div>'
        f'<div class="op-metric-value">{esc(value)}</div></div>',
        unsafe_allow_html=True,
    )


st.markdown('<div class="op-title">✦ OpsPilot AI <span style="color:#76adff">v2</span></div>'
            '<div class="op-sub">Gemini Live · Multi-incident investigation · Runbook guidance · Human approval</div>',
            unsafe_allow_html=True)
st.write("")
OPTIONS = {
    'INC-001': 'INC-001 · payment-service · High CPU',
    'INC-002': 'INC-002 · order-worker · Memory pressure',
    'INC-003': 'INC-003 · checkout-api · Database connections',
}
selected = st.selectbox('Incident context', list(OPTIONS), format_func=lambda key: OPTIONS[key], key='v2_incident')

left, right = st.columns([1.6, 1], gap='large')
with left:
    # The embedded voice client already draws its own card. Do not wrap it
    # in another card, which creates the unwanted double-box appearance.
    # The voice client supplies its own title and card; render it alone.
    components.iframe(VOICE_URL + "?session_token=" + quote(SESSION_TOKEN, safe=""), height=190, scrolling=False)


@st.fragment(run_every='2s')
def incident_panel(incident_id):
    state = bridge.view_for_dashboard(incident_id)
    if state.get('status') == 'NOT_FOUND':
        st.error('Incident not found')
        return
    status = state['status']
    css = 'op-status-good' if status == 'HEALTHY' else 'op-status-bad' if status == 'DEGRADED' else 'op-status-wait'
    st.markdown('<div class="op-card">'
                '<div class="op-eyebrow">Incident context</div>'
                f'<div class="op-service">{esc({"INC-001":"payment-service","INC-002":"order-worker","INC-003":"checkout-api"}[incident_id])}</div>'
                f'<div class="op-sub">{esc(incident_id)} · Synthetic telemetry</div>'
                f'<div class="op-status {css}">● {esc(status)}</div></div>',
                unsafe_allow_html=True)
    values = state['metrics']
    items = [(key.replace('_', ' ').title(), value) for key, value in values.items()]
    for start in range(0, len(items), 2):
        columns = st.columns(2)
        for col, (label, value) in zip(columns, items[start:start+2]):
            with col:
                metric_card(label, value)
    st.caption(f'Verification: {state["verification"]} · Runbook: {state["runbook_id"]}')


with right:
    incident_panel(selected)


@st.fragment(run_every='1s')
def approval_panel(incident_id):
    st.markdown('<div class="op-eyebrow">Human approval</div>', unsafe_allow_html=True)
    with sqlite3.connect(str(bridge.db_path), timeout=10) as db:
        db.row_factory = sqlite3.Row
        pending = [dict(row) for row in db.execute(
            "SELECT * FROM incident_approval_claims WHERE incident_id=? AND owner_session=? AND status='PENDING' ORDER BY rowid DESC LIMIT 3",
            (incident_id, SESSION_TOKEN)).fetchall()]
    if not pending:
        st.markdown('<div class="op-card"><div class="op-sub">No pending approval for this session.</div></div>', unsafe_allow_html=True)
        return
    for request in pending:
        aid = request['approval_id']
        action = ALLOWED[incident_id][1].replace('_', ' ').title()
        st.markdown('<div class="op-action"><div class="op-action-title">Approval required</div>'
                    f'<div class="op-service">{esc(action)}</div>'
                    f'<div class="op-sub">{esc(incident_id)} · Simulated action only</div></div>',
                    unsafe_allow_html=True)
        approve_col, reject_col = st.columns(2)
        if approve_col.button('Approve', key=f'v2_approve_{aid}', type='primary', use_container_width=True):
            result = bridge.decide(aid, SESSION_TOKEN, True)
            if result['status'] != 'APPROVED':
                st.error('Approval rejected: request is stale or not owned by this session')
            st.rerun()
        if reject_col.button('Reject', key=f'v2_reject_{aid}', use_container_width=True):
            result = bridge.decide(aid, SESSION_TOKEN, False)
            if result['status'] != 'DENIED':
                st.error('Rejection failed: request is stale or not owned by this session')
            st.rerun()


@st.fragment(run_every='3s')
def guidance_panel(incident_id):
    state = bridge.view_for_dashboard(incident_id)
    st.markdown('<div class="op-eyebrow">Runbook guidance</div>', unsafe_allow_html=True)
    retriever = RunbookRetriever()
    query = f'{incident_id} investigation symptoms remediation verification'
    result = retriever.retrieve(query, incident_id, top_k=2)
    if result['status'] != 'OK':
        st.info('No runbook guidance available')
        return
    for item in result['results']:
        snippet = item['text'][:360] + ('…' if len(item['text']) > 360 else '')
        st.markdown('<div class="op-card">'
                    f'<div class="op-eyebrow">{esc(item["runbook_id"])} · {esc(item["section"])}</div>'
                    f'<div class="op-sub" style="margin-top:9px;line-height:1.6">{esc(snippet)}</div></div>',
                    unsafe_allow_html=True)


st.write('')
a, b = st.columns([1.2, 1], gap='large')
with a:
    approval_panel(selected)
with b:
    guidance_panel(selected)

st.markdown('<div class="op-eyebrow" style="margin-bottom:9px">Response workflow</div>', unsafe_allow_html=True)


@st.fragment(run_every='2s')
def workflow_strip(incident_id):
    state = bridge.view_for_dashboard(incident_id)
    with sqlite3.connect(str(bridge.db_path), timeout=10) as db:
        pending = db.execute("SELECT 1 FROM incident_approval_claims WHERE incident_id=? AND owner_session=? AND status='PENDING' LIMIT 1",
                             (incident_id, SESSION_TOKEN)).fetchone()
    verified = state['verification'] == 'PASSED'
    flags = [verified, verified, verified, verified]
    if pending:
        flags = [True, False, False, False]
    names = ['Investigate', 'Approve', 'Remediate', 'Verify']
    cols = st.columns(4)
    active = next((i for i, done in enumerate(flags) if not done), 4)
    for i, name in enumerate(names):
        css = 'op-step-done' if flags[i] else 'op-step-active' if i == active else ''
        symbol = '✓' if flags[i] else '●' if i == active else '○'
        cols[i].markdown(f'<div class="op-step {css}">{symbol} {esc(name)}</div>', unsafe_allow_html=True)


workflow_strip(selected)
st.caption('Local development only. Synthetic telemetry and actions. Operator ID is audit metadata, not authentication. Do not expose publicly.')
