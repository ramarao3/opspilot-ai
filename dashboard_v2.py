"""OpsPilot AI v2: shared incidents and session-owned approval dashboard."""
import html
import os
import sqlite3
from urllib.parse import quote

import streamlit as st
import streamlit.components.v1 as components

from signed_session_v2 import issue_ticket, valid_ticket
from shared_incident_bridge_v2 import SharedIncidentBridge, ALLOWED
from runbook_retriever import RunbookRetriever

st.set_page_config(page_title='OpsPilot AI v2', page_icon='🎙️', layout='wide', initial_sidebar_state='collapsed')
VOICE_URL = os.getenv('OPSPILOT_VOICE_URL', 'http://127.0.0.1:8000/voice').rstrip('/')
bridge = SharedIncidentBridge()
bridge.initialize_missing()

if 'opspilot_session' not in st.session_state or not valid_ticket(st.session_state.opspilot_session):
    st.session_state.opspilot_session = issue_ticket()
SESSION_TOKEN = st.session_state.opspilot_session

st.markdown('''
<style>
:root {color-scheme:dark}
.stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"] {background:#09111f!important;color:#e8eef8!important;font-family:'Segoe UI',system-ui,sans-serif}
.block-container {max-width:1240px;padding-top:1.4rem;padding-bottom:2rem}
#MainMenu,footer {visibility:hidden}
header[data-testid="stHeader"] {background:transparent}
.stApp h1,.stApp h2,.stApp h3,.stApp p,.stApp label {color:#e8eef8}
[data-testid="stCaptionContainer"] p {color:#9aafca!important}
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
div.stButton button,div.stButton button[kind="secondary"],button[data-testid="stBaseButton-secondary"] {background:#172a43!important;color:#f8fafc!important;border:1px solid #3c5272!important;border-radius:10px!important;min-height:42px;font-weight:650}
div.stButton button:hover {background:#213b5d!important;color:#fff!important;border-color:#76adff!important}
div.stButton button[kind="primary"],button[data-testid="stBaseButton-primary"] {background:#2563eb!important;color:#fff!important;border-color:#3b82f6!important}
div.stButton button p,div.stButton button span {color:inherit!important}
[data-testid="stSelectbox"] label {color:#c7d7ed!important}
[data-baseweb="select"]>div {background:#101d31!important;color:#f8fafc!important;border:1px solid #293c58!important}
[data-baseweb="select"] * {color:#f8fafc!important}
[data-baseweb="popover"] [role="listbox"],[data-baseweb="popover"] [role="option"],[data-baseweb="popover"] li {background:#101d31!important;color:#f8fafc!important}
[data-baseweb="popover"] [role="option"] * {color:#f8fafc!important}
[data-baseweb="popover"] [role="option"]:hover {background:#1c3455!important}
iframe,[data-testid="stIFrame"] {border:0!important;border-radius:0!important;background:transparent!important;box-shadow:none!important;padding:0!important}

/* Agent console: unified incident selector and BaseWeb dropdown portal */
[data-testid="stSelectbox"] [data-baseweb="select"],
[data-testid="stSelectbox"] [data-baseweb="select"] > div,
[data-testid="stSelectbox"] [role="combobox"] {
  background:#101d31!important;color:#f8fafc!important;
  border-color:#293c58!important;border-radius:12px!important;
  box-shadow:none!important;
}
[data-testid="stSelectbox"] [data-baseweb="select"] *,
[data-testid="stSelectbox"] [role="combobox"] * {
  color:#f8fafc!important;-webkit-text-fill-color:#f8fafc!important;
}
[data-testid="stSelectbox"] [data-baseweb="select"] svg {fill:#9aafca!important;}
[data-baseweb="popover"] [role="listbox"],
[data-baseweb="popover"] [data-baseweb="menu"],
[data-baseweb="popover"] ul,
[data-baseweb="popover"] [role="option"],
[data-baseweb="popover"] li {
  background:#101d31!important;color:#f8fafc!important;
  border-color:#293c58!important;
}
[data-baseweb="popover"] [role="option"] *,
[data-baseweb="popover"] li * {color:#f8fafc!important;-webkit-text-fill-color:#f8fafc!important;}
[data-baseweb="popover"] [role="option"]:hover,
[data-baseweb="popover"] [aria-selected="true"],
[data-baseweb="popover"] li:hover {background:#1c3455!important;}
/* Compact incident fleet overview; read-only and refreshable */
.op-fleet {background:#101d31;border:1px solid #293c58;border-radius:13px;
 padding:12px 15px;margin-bottom:10px;min-height:82px;}
.op-fleet-selected {border-color:#76adff;box-shadow:inset 0 0 0 1px #4275bd;}
.op-fleet-name {font-size:13px;font-weight:700;color:#f8fafc;}
.op-fleet-id {font-size:11px;color:#9aafca;margin-top:3px;}
.op-fleet-status {font-size:11px;font-weight:750;margin-top:7px;}
.op-fleet-healthy {color:#6ee7b7;}.op-fleet-degraded {color:#fda4af;}
.op-fleet-other {color:#fde68a;}
</style>
''', unsafe_allow_html=True)


def esc(value):
    return html.escape(str(value), quote=True)


def metric_card(label, value):
    st.markdown(f'<div class="op-metric"><div class="op-metric-label">{esc(label)}</div>'
                f'<div class="op-metric-value">{esc(value)}</div></div>', unsafe_allow_html=True)


st.markdown('<div class="op-title">✦ OpsPilot AI <span style="color:#76adff">v2</span></div>'
            '<div class="op-sub">Gemini Live · Multi-incident investigation · Runbook guidance · Human approval</div>',
            unsafe_allow_html=True)
st.write('')
OPTIONS = {
    'INC-001': 'INC-001 · payment-service · High CPU',
    'INC-002': 'INC-002 · order-worker · Memory pressure',
    'INC-003': 'INC-003 · checkout-api · Database connections',
}
st.markdown('<div class="op-eyebrow" style="margin:8px 0 8px">Incident command center</div>', unsafe_allow_html=True)
selected = st.selectbox('Active incident', list(OPTIONS), format_func=lambda k: OPTIONS[k], key='v2_incident')


@st.fragment(run_every='3s')
def fleet_overview(active_incident):
    """Read-only status overview; selecting incidents still uses the dropdown."""
    cols = st.columns(3, gap='small')
    names = {'INC-001': 'Payment service', 'INC-002': 'Order worker', 'INC-003': 'Checkout API'}
    for col, incident_id in zip(cols, OPTIONS):
        state = bridge.view_for_dashboard(incident_id)
        status = state['status']
        tone = ('op-fleet-healthy' if status == 'HEALTHY' else
                'op-fleet-degraded' if status == 'DEGRADED' else 'op-fleet-other')
        active = ' op-fleet-selected' if incident_id == active_incident else ''
        with col:
            st.markdown(
                f'<div class="op-fleet{active}">'
                f'<div class="op-fleet-name">{esc(names[incident_id])}</div>'
                f'<div class="op-fleet-id">{esc(incident_id)}</div>'
                f'<div class="op-fleet-status {tone}">● {esc(status)}</div></div>',
                unsafe_allow_html=True)


fleet_overview(selected)
left, right = st.columns([1.6, 1], gap='large')
with left:
    # voice_client.html draws the single Gemini Live card.
    components.iframe(VOICE_URL + '?session_token=' + quote(SESSION_TOKEN, safe=''), height=190, scrolling=False)


@st.fragment(run_every='2s')
def incident_panel(incident_id):
    state = bridge.view_for_dashboard(incident_id)
    status = state['status']
    css = 'op-status-good' if status == 'HEALTHY' else 'op-status-bad' if status == 'DEGRADED' else 'op-status-wait'
    service = {'INC-001': 'payment-service', 'INC-002': 'order-worker', 'INC-003': 'checkout-api'}[incident_id]
    st.markdown('<div class="op-card"><div class="op-eyebrow">Incident context</div>'
                f'<div class="op-service">{esc(service)}</div>'
                f'<div class="op-sub">{esc(incident_id)} · Synthetic telemetry</div>'
                f'<div class="op-status {css}">● {esc(status)}</div></div>', unsafe_allow_html=True)
    items = [(k.replace('_', ' ').title(), v) for k, v in state['metrics'].items()]
    for start in range(0, len(items), 2):
        cols = st.columns(2)
        for col, (label, value) in zip(cols, items[start:start+2]):
            with col:
                metric_card(label, value)
    st.caption(f'Verification: {state["verification"]} · Runbook: {state["runbook_id"]}')


with right:
    incident_panel(selected)


def pending_for_session(incident_id):
    with sqlite3.connect(str(bridge.db_path), timeout=10) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute('''SELECT * FROM incident_approval_claims
                             WHERE incident_id=? AND owner_session=? AND status='PENDING'
                             ORDER BY rowid DESC LIMIT 3''', (incident_id, SESSION_TOKEN)).fetchall()
    return [dict(r) for r in rows]


@st.fragment(run_every='1s')
def approval_panel(incident_id):
    st.markdown('<div class="op-eyebrow">Human approval</div>', unsafe_allow_html=True)
    pending = pending_for_session(incident_id)
    if not pending:
        st.markdown('<div class="op-card"><div class="op-sub">No pending approval for this session.</div></div>', unsafe_allow_html=True)
        return
    for request in pending:
        aid = request['approval_id']
        action = ALLOWED[incident_id][1].replace('_', ' ').title()
        st.markdown('<div class="op-action"><div class="op-action-title">Approval required</div>'
                    f'<div class="op-service">{esc(action)}</div>'
                    f'<div class="op-sub">{esc(incident_id)} · Simulated action only</div></div>', unsafe_allow_html=True)
        a, b = st.columns(2)
        if a.button('Approve', key=f'approve_{aid}', type='primary', use_container_width=True):
            result = bridge.decide(aid, SESSION_TOKEN, True)
            if result['status'] != 'APPROVED':
                st.error('Approval was stale or not owned by this session')
            st.rerun()
        if b.button('Reject', key=f'reject_{aid}', use_container_width=True):
            result = bridge.decide(aid, SESSION_TOKEN, False)
            if result['status'] != 'DENIED':
                st.error('Request was stale or not owned by this session')
            st.rerun()


@st.fragment(run_every='3s')
def guidance_panel(incident_id):
    st.markdown('<div class="op-eyebrow">Runbook guidance</div>', unsafe_allow_html=True)
    result = RunbookRetriever().retrieve(f'{incident_id} investigation symptoms remediation verification', incident_id, top_k=2)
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
    pending = pending_for_session(incident_id)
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
st.caption('Public prototype: synthetic telemetry and remediation only. Anonymous bearer sessions are not user authentication.')
