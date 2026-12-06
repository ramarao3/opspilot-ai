"""OpsPilot AI: browser voice, governed simulated remediation, and spoken updates."""

import asyncio
import contextlib
import os
import sqlite3
import time
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from google import genai
from google.genai import types

from incident_tools import INCIDENTS, investigate_incident, verify_incident, reset_demo_incident
from incident_state import load_incident_state, save_incident_state
from incident_metrics import INCIDENT_TIMERS, start_incident, record_investigation, record_recovery
from audit_logger import DB_PATH, log_event
from approval_store import (
    create_approval_request,
    get_approval,
    claim_approved_execution,
    complete_execution,
)

app = FastAPI(title="OpsPilot AI Voice Server")
MODEL = "gemini-live-2.5-flash-native-audio"
INCIDENT_ID = "INC-001"
BASE_DIR = Path(__file__).resolve().parent
APPROVAL_TIMEOUT_SECONDS = 120
APPROVAL_POLL_SECONDS = 0.5

INVESTIGATION_TOOL = {
    "name": "investigate_incident",
    "description": "Retrieve simulated metrics, logs, and findings for incident INC-001.",
    "parameters": {
        "type": "OBJECT",
        "properties": {"incident_id": {"type": "STRING"}},
        "required": ["incident_id"],
    },
}
REMEDIATION_TOOL = {
    "name": "request_remediation",
    "description": (
        "Create a dashboard approval request for a simulated application restart. "
        "Returns PENDING immediately; do not claim execution. "
        "The operator will approve or reject in the dashboard."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "incident_id": {"type": "STRING"},
            "action": {"type": "STRING", "enum": ["restart_application"]},
        },
        "required": ["incident_id", "action"],
    },
}
VERIFICATION_TOOL = {
    "name": "verify_incident",
    "description": "Check current simulated application health and verification status.",
    "parameters": {
        "type": "OBJECT",
        "properties": {"incident_id": {"type": "STRING"}},
        "required": ["incident_id"],
    },
}


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "OpsPilot AI Voice Server"}


@app.get("/voice")
async def voice_page():
    return FileResponse(BASE_DIR / "voice_client.html")


def persist_incident_state(incident_id, extra=None):
    current = INCIDENTS.get(incident_id)
    if current is None:
        return
    state = load_incident_state(incident_id) or {}
    state.update(current)
    if extra:
        state.update(extra)
    save_incident_state(incident_id, state)


def reset_demo_state():
    reset_demo_incident()
    INCIDENT_TIMERS.clear()
    save_incident_state(INCIDENT_ID, INCIDENTS[INCIDENT_ID].copy())
    log_event(INCIDENT_ID, "DEMO_STARTED", {
        "interface": "STREAMLIT_EMBEDDED_VOICE", "data_source": "SIMULATED"
    })
    print("Demo reset to DEGRADED")


def investigate(arguments):
    incident_id = arguments.get("incident_id") or INCIDENT_ID
    if incident_id not in INCIDENTS:
        return {"status": "NOT_FOUND", "incident_id": incident_id}
    start_incident(incident_id)
    result = investigate_incident(incident_id)
    timing = record_investigation(incident_id)
    seconds = timing.get("investigation_seconds")
    result["timing"] = timing
    persist_incident_state(incident_id, {"investigation_seconds": seconds})
    log_event(incident_id, "INVESTIGATION_COMPLETED", {
        "metrics": result.get("metrics"),
        "findings": result.get("findings"),
        "possible_cause": result.get("possible_cause"),
        "investigation_seconds": seconds,
        "data_source": "SIMULATED",
    })
    print("Investigation completed:", incident_id)
    return result


def verify(arguments):
    incident_id = arguments.get("incident_id") or INCIDENT_ID
    result = verify_incident(incident_id)
    if result.get("status") == "NOT_FOUND":
        return result
    timing = {}
    extra = {"verification": result.get("verification")}
    if result.get("verification") == "PASSED":
        timing = record_recovery(incident_id)
        if timing.get("status") == "RECOVERED":
            extra["recovery_seconds"] = timing.get("recovery_seconds")
            result["timing"] = timing
    persist_incident_state(incident_id, extra)
    log_event(incident_id, "RECOVERY_VERIFICATION", {
        "verification": result.get("verification"),
        "metrics": result.get("metrics"),
        "recovery_seconds": timing.get("recovery_seconds"),
        "data_source": "SIMULATED",
    })
    return result


def apply_simulated_restart(incident_id):
    incident = INCIDENTS.get(incident_id)
    if incident is None:
        return {"status": "BLOCKED", "reason": "Unknown incident"}
    incident["metrics"].update({
        "cpu_percent": 35,
        "memory_percent": 58,
        "response_time_ms": 240,
        "http_5xx_percent": 0.2,
    })
    incident["status"] = "HEALTHY"
    return {"status": "EXECUTED", "execution_mode": "SIMULATED"}


def expire_pending_approval(approval_id):
    """Atomically expire a still-pending request, preventing late approval."""
    with sqlite3.connect(DB_PATH, timeout=10) as conn:
        cursor = conn.execute(
            "UPDATE remediation_approvals SET status = 'EXPIRED' "
            "WHERE approval_id = ? AND status = 'PENDING'",
            (approval_id,),
        )
        return cursor.rowcount == 1


def finalize_approved_remediation(approval_id, incident_id, action):
    claim = claim_approved_execution(approval_id)
    if claim.get("status") != "EXECUTING":
        return {"status": "BLOCKED", "reason": claim.get("reason", "Claim failed")}

    execution = apply_simulated_restart(incident_id)
    if execution.get("status") != "EXECUTED":
        return execution

    completion = complete_execution(approval_id)
    if completion.get("status") != "EXECUTED":
        return {"status": "ERROR", "message": "Execution status could not be finalized"}

    persist_incident_state(incident_id)
    log_event(incident_id, "REMEDIATION_EXECUTED", {
        "approval_id": approval_id,
        "action": action,
        "execution_mode": "SIMULATED",
    })
    verified = verify({"incident_id": incident_id})
    return {
        "status": "EXECUTED",
        "action": action,
        "execution_mode": "SIMULATED",
        "verification": verified,
    }


async def notify_gemini(session, message):
    """Send a new conversational update to the active Live session."""
    await session.send_client_content(
        turns=types.Content(role="user", parts=[types.Part(text=message)]),
        turn_complete=True,
    )


async def watch_approval(session, approval_id, incident_id, action):
    started = time.monotonic()
    try:
        while True:
            approval = get_approval(approval_id)
            status = approval.get("status") if approval else "MISSING"

            if status == "APPROVED":
                result = finalize_approved_remediation(approval_id, incident_id, action)
                if result.get("status") == "EXECUTED":
                    verified = result.get("verification", {})
                    seconds = (verified.get("timing") or {}).get("recovery_seconds")
                    timing_text = f" Workflow duration: {seconds} seconds." if seconds is not None else ""
                    message = (
                        "Operator approved the request on the dashboard. "
                        "The simulated restart executed. "
                        f"Recovery verification: {verified.get('verification', 'UNKNOWN')}."
                        f"{timing_text} Speak a concise confirmation. "
                        "Only say recovered if verification PASSED."
                    )
                else:
                    message = f"Remediation was blocked: {result.get('reason', result.get('message', 'unknown error'))}. Explain this briefly."
                await notify_gemini(session, message)
                return

            if status == "DENIED":
                await notify_gemini(session,
                    "The human operator rejected the remediation request in the dashboard. "
                    "No remediation was executed. Tell the engineer this clearly and briefly."
                )
                return

            if status in {"EXPIRED", "MISSING", "EXECUTING", "EXECUTED"}:
                print("Approval watcher ended with state:", status)
                return

            if time.monotonic() - started >= APPROVAL_TIMEOUT_SECONDS:
                if expire_pending_approval(approval_id):
                    log_event(incident_id, "REMEDIATION_APPROVAL_TIMEOUT", {
                        "approval_id": approval_id, "action": action,
                    })
                    await notify_gemini(session,
                        "The dashboard approval request expired without approval. "
                        "No remediation was executed. Tell the engineer briefly."
                    )
                    return
                # A concurrent dashboard decision may have won the race.
                continue

            await asyncio.sleep(APPROVAL_POLL_SECONDS)
    except asyncio.CancelledError:
        raise
    except Exception as error:
        print("Approval watcher error:", error)


async def dispatch_tool(function_call, session, watcher_tasks):
    name = function_call.name
    args = dict(function_call.args or {})
    print("Gemini requested tool:", name)

    if name == "investigate_incident":
        return investigate(args)
    if name == "verify_incident":
        return verify(args)
    if name != "request_remediation":
        return {"status": "ERROR", "message": "Unsupported function"}

    incident_id = args.get("incident_id") or INCIDENT_ID
    action = args.get("action") or ""
    request = create_approval_request(incident_id, action)
    if request.get("status") != "PENDING":
        return request

    approval_id = request["approval_id"]
    log_event(incident_id, "REMEDIATION_REQUESTED", {
        "approval_id": approval_id,
        "action": action,
        "approval_interface": "STREAMLIT_DASHBOARD",
        "execution_mode": "SIMULATED",
    })
    task = asyncio.create_task(watch_approval(session, approval_id, incident_id, action))
    watcher_tasks.add(task)
    task.add_done_callback(watcher_tasks.discard)
    print("Approval pending:", approval_id)
    return {
        "status": "PENDING",
        "approval_id": approval_id,
        "action": action,
        "message": (
            "The dashboard is showing Approve and Reject controls. "
            "Tell the operator aloud that approval is required, then wait. "
            "No remediation has executed."
        ),
    }


async def browser_to_gemini(websocket, session):
    while True:
        message = await websocket.receive()
        if message.get("type") == "websocket.disconnect":
            return
        audio = message.get("bytes")
        if audio:
            await session.send_realtime_input(
                audio=types.Blob(data=audio, mime_type="audio/pcm;rate=16000")
            )


async def gemini_to_browser(websocket, session, watcher_tasks):
    while True:
        async for response in session.receive():
            if response.tool_call:
                replies = []
                for call in response.tool_call.function_calls:
                    try:
                        result = await dispatch_tool(call, session, watcher_tasks)
                    except Exception as error:
                        print("Tool error:", error)
                        result = {"status": "ERROR", "message": "Tool failed"}
                    replies.append(types.FunctionResponse(
                        id=call.id, name=call.name, response=result
                    ))
                if replies:
                    await session.send_tool_response(function_responses=replies)
                continue

            content = response.server_content
            if not content:
                continue
            if content.interrupted:
                await websocket.send_json({"type": "interrupted"})
                continue
            if content.model_turn:
                for part in content.model_turn.parts:
                    if part.inline_data and part.inline_data.data:
                        await websocket.send_bytes(part.inline_data.data)


@app.websocket("/ws/voice")
async def voice_websocket(websocket: WebSocket):
    await websocket.accept()
    project = os.environ.get("GOOGLE_CLOUD_PROJECT")
    location = os.environ.get("GOOGLE_CLOUD_LOCATION")
    if not project or not location:
        await websocket.send_json({"type": "error", "message": "Google Cloud environment not configured"})
        await websocket.close()
        return

    client = genai.Client(vertexai=True, project=project, location=location)
    config = {
        "response_modalities": ["AUDIO"],
        "tools": [{"function_declarations": [
            INVESTIGATION_TOOL, REMEDIATION_TOOL, VERIFICATION_TOOL,
        ]}],
        "system_instruction": (
            "You are OpsPilot AI, a voice-first CloudOps incident response assistant. "
            "Use natural, concise spoken English or Hindi-English. "
            "For the demo payment-service use incident INC-001. "
            "Investigate using the tool before stating monitoring metrics. "
            "All monitoring data and remediation are simulated. "
            "Never invent evidence or claim production MTTR improvements. "
            "When asked to fix or restart, call request_remediation with "
            "incident_id INC-001 and action restart_application. "
            "If the tool returns PENDING, immediately tell the engineer aloud: "
            "'I've requested approval to restart the simulated application. "
            "Please select Approve or Reject in the dashboard. No action has run yet.' "
            "Then wait for the operator decision; do not request the action again. "
            "You cannot approve your own actions. "
            "When a later system update arrives as conversational text, "
            "report its execution and verification outcome through native speech. "
            "Only claim recovery when verification is PASSED. "
            "If rejected or expired, state clearly that no action was taken."
        ),
    }

    watchers = set()
    try:
        reset_demo_state()
        async with client.aio.live.connect(model=MODEL, config=config) as session:
            await websocket.send_json({"type": "connected", "message": "Gemini Live connected"})
            tasks = [
                asyncio.create_task(browser_to_gemini(websocket, session)),
                asyncio.create_task(gemini_to_browser(websocket, session, watchers)),
            ]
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
        print("Browser disconnected")
    except Exception as error:
        print("Voice server error:", error)
        with contextlib.suppress(Exception):
            await websocket.send_json({"type": "error", "message": "Voice session error"})
    finally:
        await client.aio.aclose()
