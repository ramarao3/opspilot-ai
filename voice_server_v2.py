"""OpsPilot AI v2: signed sessions, Gemini Live, shared incidents and governed actions."""
import asyncio
import contextlib
import os
import sqlite3
import time
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from google import genai
from google.genai import types

from signed_session_v2 import valid_ticket
from shared_incident_bridge_v2 import SharedIncidentBridge, ALLOWED
from runbook_retriever import RunbookRetriever

app = FastAPI(title='OpsPilot AI v2 Voice Server')
MODEL = 'gemini-live-2.5-flash-native-audio'
BASE_DIR = Path(__file__).resolve().parent
APPROVAL_TIMEOUT_SECONDS = 120
APPROVAL_POLL_SECONDS = 0.5

INVESTIGATION_TOOL = {
    'name': 'investigate_incident',
    'description': 'Investigate synthetic INC-001 high CPU, INC-002 memory pressure, or INC-003 database pool exhaustion; retrieve relevant runbook guidance.',
    'parameters': {'type': 'OBJECT', 'properties': {
        'incident_id': {'type': 'STRING'}, 'question': {'type': 'STRING'}},
        'required': ['incident_id']},
}
REMEDIATION_TOOL = {
    'name': 'request_remediation',
    'description': 'Request human approval for an incident-specific simulated remediation. Does not execute.',
    'parameters': {'type': 'OBJECT', 'properties': {'incident_id': {'type': 'STRING'}},
                   'required': ['incident_id']},
}
VERIFICATION_TOOL = {
    'name': 'verify_incident',
    'description': 'Read current shared incident status and verification.',
    'parameters': {'type': 'OBJECT', 'properties': {'incident_id': {'type': 'STRING'}},
                   'required': ['incident_id']},
}


@app.get('/health')
async def health():
    return {'status': 'healthy', 'service': 'OpsPilot AI v2 Voice Server'}


@app.get('/voice')
async def voice_page(session_token: str = ''):
    if not valid_ticket(session_token):
        return HTMLResponse('Session not initialized. Open voice from the v2 dashboard.', status_code=403)
    page = (BASE_DIR / 'voice_client.html').read_text(encoding='utf-8')
    # Browser voice client must use location.search when opening /ws/voice.
    if '/ws/voice' not in page:
        return HTMLResponse('Voice client WebSocket URL missing', status_code=500)
    return HTMLResponse(page)


def normalize_incident(arguments):
    value = arguments.get('incident_id')
    if not isinstance(value, str):
        return None
    incident_id = value.strip().upper()
    return incident_id if incident_id in ALLOWED else None


async def notify_gemini(session, message):
    await session.send_client_content(
        turns=types.Content(role='user', parts=[types.Part(text=message)]),
        turn_complete=True,
    )


def investigate_shared(bridge, retriever, incident_id, question):
    state = bridge.get_incident(incident_id)
    if state.get('status') == 'NOT_FOUND':
        return state
    if state['status'] == 'HEALTHY' and state['verification'] == 'PASSED':
        return {'status': 'ALREADY_RESOLVED', 'incident_id': incident_id,
                'metrics': state['metrics'], 'verification': 'PASSED',
                'message': 'Already recovered. No further remediation is required.'}
    if state['status'] != 'DEGRADED':
        return {'status': 'IN_PROGRESS', 'incident_id': incident_id,
                'message': 'An incident operation is in progress.'}
    retrieval = retriever.retrieve(question or f'{incident_id} symptoms investigation remediation', incident_id)
    return {'status': 'OK', 'incident_id': incident_id, 'metrics': state['metrics'],
            'application_status': state['status'], 'runbook_guidance': retrieval,
            'recommended_action': ALLOWED[incident_id][1], 'approval_required': True,
            'data_source': 'SIMULATED'}


async def watch_approval(session, bridge, approval_id, incident_id, action, session_token):
    started = time.monotonic()
    try:
        while True:
            with sqlite3.connect(str(bridge.db_path), timeout=10) as db:
                row = db.execute('SELECT status FROM incident_approval_claims WHERE approval_id=? AND owner_session=?',
                                 (approval_id, session_token)).fetchone()
            status = row[0] if row else 'MISSING'
            if status == 'APPROVED':
                result = bridge.execute(approval_id, incident_id, session_token)
                if result.get('status') == 'EXECUTED':
                    message = (f'Human approved {action} for {incident_id}. Simulated remediation completed. '
                               'Recovery verification PASSED. Announce verified recovery briefly.')
                else:
                    message = (f'Approval for {incident_id} could not execute because the incident was '
                               'already recovered or the request became stale. No additional action executed.')
                await notify_gemini(session, message)
                return
            if status == 'DENIED':
                await notify_gemini(session, f'The operator rejected remediation for {incident_id}. No action executed.')
                return
            if status in {'INVALIDATED', 'EXPIRED', 'EXECUTED', 'MISSING'}:
                if status in {'INVALIDATED', 'EXPIRED'}:
                    await notify_gemini(session, f'The approval for {incident_id} is no longer valid. No action executed.')
                return
            if time.monotonic() - started >= APPROVAL_TIMEOUT_SECONDS:
                with sqlite3.connect(str(bridge.db_path), timeout=10) as db:
                    cur = db.execute("UPDATE incident_approval_claims SET status='EXPIRED' WHERE approval_id=? AND owner_session=? AND status='PENDING'",
                                     (approval_id, session_token))
                if cur.rowcount:
                    await notify_gemini(session, f'The approval for {incident_id} timed out. No action executed.')
                    return
            await asyncio.sleep(APPROVAL_POLL_SECONDS)
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        print('Approval watcher error:', type(exc).__name__, flush=True)


async def dispatch_tool(call, session, bridge, retriever, watchers, session_token):
    name = call.name
    args = dict(call.args or {})
    incident_id = normalize_incident(args)
    if not incident_id:
        return {'status': 'UNSUPPORTED_INCIDENT', 'message': 'Specify INC-001, INC-002 or INC-003.'}
    print('Gemini tool:', name, incident_id, flush=True)
    if name == 'investigate_incident':
        return investigate_shared(bridge, retriever, incident_id, str(args.get('question') or ''))
    if name == 'verify_incident':
        state = bridge.get_incident(incident_id)
        return {'incident_id': incident_id, 'status': state['status'],
                'verification': state['verification'], 'metrics': state['metrics']}
    if name != 'request_remediation':
        return {'status': 'ERROR', 'message': 'Unsupported tool'}
    request = bridge.request(incident_id, session_token)
    if request.get('status') != 'PENDING':
        return request
    task = asyncio.create_task(watch_approval(session, bridge, request['approval_id'],
                                               incident_id, request['action'], session_token))
    watchers.add(task)
    task.add_done_callback(watchers.discard)
    return {**request, 'message': 'Dashboard approval required. Ask the operator to Approve or Reject. No action executed.'}


async def browser_to_gemini(websocket, session):
    while True:
        message = await websocket.receive()
        if message.get('type') == 'websocket.disconnect':
            return
        audio = message.get('bytes')
        if audio:
            await session.send_realtime_input(audio=types.Blob(data=audio, mime_type='audio/pcm;rate=16000'))


async def gemini_to_browser(websocket, session, bridge, retriever, watchers, token):
    while True:
        async for response in session.receive():
            if response.tool_call:
                replies = []
                for call in response.tool_call.function_calls:
                    try:
                        result = await dispatch_tool(call, session, bridge, retriever, watchers, token)
                    except Exception as exc:
                        print('Tool error:', type(exc).__name__, flush=True)
                        result = {'status': 'ERROR', 'message': 'Tool failed'}
                    replies.append(types.FunctionResponse(id=call.id, name=call.name, response=result))
                if replies:
                    await session.send_tool_response(function_responses=replies)
                continue
            content = response.server_content
            if not content:
                continue
            if content.interrupted:
                await websocket.send_json({'type': 'interrupted'})
                continue
            if content.model_turn:
                for part in content.model_turn.parts:
                    if part.inline_data and part.inline_data.data:
                        await websocket.send_bytes(part.inline_data.data)


@app.websocket('/ws/voice')
async def voice_websocket(websocket: WebSocket):
    token = websocket.query_params.get('session_token', '')
    if not valid_ticket(token):
        print('WebSocket rejected: invalid or expired signed ticket', flush=True)
        await websocket.close(code=1008)
        return
    await websocket.accept()
    project = os.environ.get('GOOGLE_CLOUD_PROJECT')
    location = os.environ.get('GOOGLE_CLOUD_LOCATION')
    if not project or not location:
        await websocket.send_json({'type': 'error', 'message': 'Google Cloud environment not configured'})
        await websocket.close()
        return
    bridge = SharedIncidentBridge()
    bridge.initialize_missing()
    retriever = RunbookRetriever()
    client = genai.Client(vertexai=True, project=project, location=location)
    config = {
        'response_modalities': ['AUDIO'],
        'tools': [{'function_declarations': [INVESTIGATION_TOOL, REMEDIATION_TOOL, VERIFICATION_TOOL]}],
        'system_instruction': (
            'You are OpsPilot AI, a voice-first CloudOps incident response assistant. '
            'Speak concise English or Hindi-English. The synthetic incidents are INC-001 high CPU, '
            'INC-002 memory pressure, INC-003 database connection pool exhaustion. '
            'Ask for an incident ID if none is specified. Investigate using tools before citing metrics. '
            'Ground recommendations in retrieved runbook IDs and sections. '
            'All metrics and remediation are simulated. Do not invent facts or production MTTR claims. '
            'For remediation call request_remediation with the exact incident ID. '
            'If PENDING, immediately ask the operator aloud to Approve or Reject in the dashboard. '
            'No remediation runs before approval. Do not request again while waiting. '
            'Gemini cannot approve or execute actions. When notified, speak the outcome. '
            'Only claim recovery if verification PASSED. Do not remediate already healthy incidents.'
        ),
    }
    watchers = set()
    try:
        async with client.aio.live.connect(model=MODEL, config=config) as session:
            await websocket.send_json({'type': 'connected', 'message': 'Gemini Live connected'})
            tasks = [asyncio.create_task(browser_to_gemini(websocket, session)),
                     asyncio.create_task(gemini_to_browser(websocket, session, bridge, retriever, watchers, token))]
            try:
                done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                for task in done:
                    task.result()
            finally:
                for task in tasks:
                    task.cancel()
                for task in list(watchers):
                    task.cancel()
                await asyncio.gather(*tasks, *list(watchers), return_exceptions=True)
    except WebSocketDisconnect:
        print('Browser disconnected')
    except Exception as exc:
        print('Voice server error:', type(exc).__name__, str(exc)[:180], flush=True)
        with contextlib.suppress(Exception):
            await websocket.send_json({'type': 'error', 'message': 'Voice session error'})
    finally:
        await client.aio.aclose()
