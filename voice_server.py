import asyncio
import os
import time

from pathlib import Path

from fastapi import (
    FastAPI,
    WebSocket,
    WebSocketDisconnect,
)

from fastapi.responses import FileResponse

from google import genai
from google.genai import types

from incident_tools import (
    INCIDENTS,
    investigate_incident,
    verify_incident,
    reset_demo_incident,
)

from incident_state import (
    load_incident_state,
    save_incident_state,
)

from incident_metrics import (
    INCIDENT_TIMERS,
    start_incident,
    record_investigation,
    record_recovery,
)

from audit_logger import log_event

from approval_store import (
    create_approval_request,
    get_approval,
    claim_approved_execution,
    complete_execution,
)


# ============================================================
# APPLICATION CONFIGURATION
# ============================================================

app = FastAPI(
    title="OpsPilot AI Voice Server",
    description=(
        "Gemini Live-powered, voice-first "
        "CloudOps incident-response backend"
    ),
)

MODEL = "gemini-live-2.5-flash-native-audio"

INCIDENT_ID = "INC-001"

BASE_DIR = Path(__file__).resolve().parent

APPROVAL_TIMEOUT_SECONDS = 120

APPROVAL_POLL_SECONDS = 0.5


# ============================================================
# GEMINI TOOL DECLARATIONS
# ============================================================

INVESTIGATION_TOOL = {
    "name": "investigate_incident",
    "description": (
        "Retrieve simulated monitoring metrics, logs, "
        "and diagnostic findings for a CloudOps incident. "
        "Use INC-001 for the demo production payment-service."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "incident_id": {
                "type": "STRING",
                "description": (
                    "Incident identifier such as INC-001."
                ),
            }
        },
        "required": [
            "incident_id"
        ],
    },
}


REMEDIATION_TOOL = {
    "name": "request_remediation",
    "description": (
        "Request dashboard-based human approval for a "
        "simulated application restart. The function waits "
        "for an operator to approve or reject the action. "
        "It executes only after explicit approval."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "incident_id": {
                "type": "STRING",
                "description": (
                    "Incident identifier such as INC-001."
                ),
            },
            "action": {
                "type": "STRING",
                "enum": [
                    "restart_application"
                ],
                "description": (
                    "Allowlisted simulated remediation action."
                ),
            },
        },
        "required": [
            "incident_id",
            "action",
        ],
    },
}


VERIFICATION_TOOL = {
    "name": "verify_incident",
    "description": (
        "Verify the current simulated application health. "
        "Call this before reporting recovery."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "incident_id": {
                "type": "STRING",
                "description": (
                    "Incident identifier such as INC-001."
                ),
            }
        },
        "required": [
            "incident_id"
        ],
    },
}


# ============================================================
# HTTP ENDPOINTS
# ============================================================

@app.get("/health")
async def health():

    return {
        "status": "healthy",
        "service": "OpsPilot AI Voice Server",
    }


@app.get("/voice")
async def voice_page():

    return FileResponse(
        BASE_DIR / "voice_client.html"
    )


# ============================================================
# SHARED INCIDENT STATE
# ============================================================

def persist_incident_state(
    incident_id,
    additional_fields=None,
):
    """
    Merge the current in-memory incident with SQLite state.

    Existing values such as investigation_seconds and
    recovery_seconds are preserved unless explicitly updated.
    """

    current_incident = INCIDENTS.get(
        incident_id
    )

    if current_incident is None:
        return

    persisted_state = (
        load_incident_state(incident_id)
        or {}
    )

    persisted_state.update(
        current_incident
    )

    if additional_fields:
        persisted_state.update(
            additional_fields
        )

    save_incident_state(
        incident_id,
        persisted_state,
    )


def reset_demo_state():
    """
    Start a clean simulated demonstration.
    """

    reset_demo_incident()

    INCIDENT_TIMERS.clear()

    save_incident_state(
        INCIDENT_ID,
        INCIDENTS[INCIDENT_ID].copy(),
    )

    log_event(
        INCIDENT_ID,
        "DEMO_STARTED",
        {
            "message": (
                "New browser-based OpsPilot AI "
                "demonstration started"
            ),
            "interface": "STREAMLIT_EMBEDDED_VOICE",
            "data_source": "SIMULATED",
        },
    )

    print(
        "Demo incident reset to DEGRADED."
    )


# ============================================================
# INCIDENT INVESTIGATION
# ============================================================

def handle_investigation(arguments):

    incident_id = arguments.get(
        "incident_id",
        INCIDENT_ID,
    )

    print(
        "\nInvestigating incident:",
        incident_id,
    )

    timer_result = start_incident(
        incident_id
    )

    if (
        timer_result.get("status")
        == "ALREADY_STARTED"
    ):
        print(
            "Incident timer already started."
        )

    result = investigate_incident(
        incident_id
    )

    if result.get("status") == "NOT_FOUND":
        return result

    timing = record_investigation(
        incident_id
    )

    investigation_seconds = timing.get(
        "investigation_seconds"
    )

    result["timing"] = timing

    persist_incident_state(
        incident_id,
        {
            "investigation_seconds":
                investigation_seconds,
        },
    )

    log_event(
        incident_id,
        "INVESTIGATION_COMPLETED",
        {
            "metrics": result.get(
                "metrics"
            ),
            "logs": result.get(
                "logs"
            ),
            "findings": result.get(
                "findings"
            ),
            "possible_cause": result.get(
                "possible_cause"
            ),
            "investigation_seconds":
                investigation_seconds,
            "data_source": "SIMULATED",
        },
    )

    print(
        "Investigation completed:",
        incident_id,
    )

    print(
        "Investigation duration:",
        investigation_seconds,
        "seconds",
    )

    return result


# ============================================================
# RECOVERY VERIFICATION
# ============================================================

def handle_verification(arguments):

    incident_id = arguments.get(
        "incident_id",
        INCIDENT_ID,
    )

    result = verify_incident(
        incident_id
    )

    if result.get("status") == "NOT_FOUND":
        return result

    verification = result.get(
        "verification"
    )

    additional_fields = {
        "verification": verification,
    }

    timing = {}

    if verification == "PASSED":

        timing = record_recovery(
            incident_id
        )

        if (
            timing.get("status")
            == "RECOVERED"
        ):

            recovery_seconds = timing.get(
                "recovery_seconds"
            )

            additional_fields[
                "recovery_seconds"
            ] = recovery_seconds

            result["timing"] = timing

            print(
                "Prototype recovery duration:",
                recovery_seconds,
                "seconds",
            )

    persist_incident_state(
        incident_id,
        additional_fields,
    )

    log_event(
        incident_id,
        "RECOVERY_VERIFICATION",
        {
            "verification": verification,
            "status": result.get(
                "status"
            ),
            "metrics": result.get(
                "metrics"
            ),
            "recovery_seconds": timing.get(
                "recovery_seconds"
            ),
            "data_source": "SIMULATED",
        },
    )

    print(
        "Recovery verification:",
        verification,
    )

    return result


# ============================================================
# SIMULATED REMEDIATION
# ============================================================

def apply_simulated_restart(incident_id):
    """
    Deterministically update the synthetic incident metrics.

    No real application or cloud resource is modified.
    """

    incident = INCIDENTS.get(
        incident_id
    )

    if incident is None:

        return {
            "status": "BLOCKED",
            "reason": "Incident not found",
        }

    incident["metrics"].update({
        "cpu_percent": 35,
        "memory_percent": 58,
        "response_time_ms": 240,
        "http_5xx_percent": 0.2,
    })

    incident["status"] = "HEALTHY"

    return {
        "incident_id": incident_id,
        "action": "restart_application",
        "status": "EXECUTED",
        "execution_mode": "SIMULATED",
        "message": (
            "Simulated application restart completed. "
            "Recovery must still be verified."
        ),
    }


async def wait_for_operator_decision(
    approval_id,
):
    """
    Poll the SQLite approval store.

    The decision can be made only through the dashboard.
    """

    started_at = time.monotonic()

    while True:

        approval = get_approval(
            approval_id
        )

        if approval is None:

            return {
                "status": "ERROR",
                "reason": (
                    "Approval request was not found."
                ),
            }

        status = approval.get(
            "status"
        )

        if status in {
            "APPROVED",
            "DENIED",
        }:

            return approval

        if (
            time.monotonic() - started_at
            >= APPROVAL_TIMEOUT_SECONDS
        ):

            return {
                "approval_id": approval_id,
                "status": "TIMEOUT",
                "reason": (
                    "Operator approval was not received "
                    "within 120 seconds."
                ),
            }

        await asyncio.sleep(
            APPROVAL_POLL_SECONDS
        )


async def handle_remediation(arguments):

    incident_id = arguments.get(
        "incident_id",
        INCIDENT_ID,
    )

    action = arguments.get(
        "action",
        "",
    )

    request = create_approval_request(
        incident_id,
        action,
    )

    if request.get("status") != "PENDING":
        return request

    approval_id = request[
        "approval_id"
    ]

    log_event(
        incident_id,
        "REMEDIATION_REQUESTED",
        {
            "approval_id": approval_id,
            "action": action,
            "approval_interface": (
                "STREAMLIT_DASHBOARD"
            ),
            "execution_mode": "SIMULATED",
        },
    )

    print(
        "\nRemediation approval requested."
    )

    print(
        "Approval ID:",
        approval_id,
    )

    print(
        "Waiting for dashboard decision..."
    )

    decision = await wait_for_operator_decision(
        approval_id
    )

    decision_status = decision.get(
        "status"
    )

    if decision_status == "DENIED":

        print(
            "Operator rejected remediation."
        )

        return {
            "approval_id": approval_id,
            "incident_id": incident_id,
            "action": action,
            "status": "DENIED",
            "message": (
                "The operator rejected remediation. "
                "No action was performed."
            ),
        }

    if decision_status == "TIMEOUT":

        print(
            "Approval request timed out."
        )

        log_event(
            incident_id,
            "REMEDIATION_APPROVAL_TIMEOUT",
            {
                "approval_id": approval_id,
                "action": action,
            },
        )

        return {
            "approval_id": approval_id,
            "incident_id": incident_id,
            "action": action,
            "status": "TIMEOUT",
            "message": (
                "Operator approval was not received "
                "before the request timed out. "
                "No action was performed."
            ),
        }

    if decision_status != "APPROVED":

        return {
            "approval_id": approval_id,
            "incident_id": incident_id,
            "action": action,
            "status": "BLOCKED",
            "message": (
                "A valid human approval is required."
            ),
        }

    # Atomically change APPROVED to EXECUTING.
    # This prevents reuse of the same approval.
    claim = claim_approved_execution(
        approval_id
    )

    if claim.get("status") != "EXECUTING":

        return {
            "approval_id": approval_id,
            "incident_id": incident_id,
            "action": action,
            "status": "BLOCKED",
            "message": claim.get(
                "reason",
                "Approval could not be claimed.",
            ),
        }

    execution = apply_simulated_restart(
        incident_id
    )

    if execution.get("status") != "EXECUTED":

        return execution

    completion = complete_execution(
        approval_id
    )

    if completion.get("status") != "EXECUTED":

        return {
            "approval_id": approval_id,
            "incident_id": incident_id,
            "action": action,
            "status": "ERROR",
            "message": (
                "Simulated action ran, but execution "
                "status could not be finalized."
            ),
        }

    persist_incident_state(
        incident_id
    )

    log_event(
        incident_id,
        "REMEDIATION_EXECUTED",
        {
            "approval_id": approval_id,
            "action": action,
            "execution_mode": "SIMULATED",
        },
    )

    print(
        "Simulated remediation executed."
    )

    # Verification occurs automatically after execution.
    verification_result = handle_verification({
        "incident_id": incident_id,
    })

    return {
        "approval_id": approval_id,
        "incident_id": incident_id,
        "action": action,
        "status": "EXECUTED",
        "execution_mode": "SIMULATED",
        "message": (
            "Human-approved simulated restart completed."
        ),
        "verification": verification_result,
    }


# ============================================================
# GEMINI TOOL DISPATCH
# ============================================================

async def execute_tool(function_call):

    tool_name = function_call.name

    arguments = dict(
        function_call.args or {}
    )

    print(
        "\nGemini requested tool:",
        tool_name,
    )

    if tool_name == "investigate_incident":

        return handle_investigation(
            arguments
        )

    if tool_name == "request_remediation":

        return await handle_remediation(
            arguments
        )

    if tool_name == "verify_incident":

        return handle_verification(
            arguments
        )

    return {
        "status": "ERROR",
        "message": "Unsupported function",
    }


# ============================================================
# BROWSER TO GEMINI AUDIO
# ============================================================

async def browser_to_gemini(
    websocket,
    session,
):

    while True:

        message = await websocket.receive()

        if (
            message.get("type")
            == "websocket.disconnect"
        ):

            print(
                "Browser disconnected."
            )

            return

        audio_data = message.get(
            "bytes"
        )

        if audio_data:

            await session.send_realtime_input(
                audio=types.Blob(
                    data=audio_data,
                    mime_type=(
                        "audio/pcm;rate=16000"
                    ),
                )
            )

        text_message = message.get(
            "text"
        )

        if text_message:

            print(
                "Browser control message:",
                text_message,
            )


# ============================================================
# GEMINI TO BROWSER
# ============================================================

async def gemini_to_browser(
    websocket,
    session,
):

    while True:

        async for response in session.receive():

            # ------------------------------------------------
            # FUNCTION CALLING
            # ------------------------------------------------

            if response.tool_call:

                function_responses = []

                for function_call in (
                    response.tool_call.function_calls
                ):

                    try:

                        result = await execute_tool(
                            function_call
                        )

                    except Exception as error:

                        print(
                            "Tool execution error:",
                            error,
                        )

                        result = {
                            "status": "ERROR",
                            "message": (
                                "The requested CloudOps "
                                "operation failed."
                            ),
                        }

                    function_responses.append(
                        types.FunctionResponse(
                            id=function_call.id,
                            name=function_call.name,
                            response=result,
                        )
                    )

                if function_responses:

                    await session.send_tool_response(
                        function_responses=(
                            function_responses
                        )
                    )

                continue

            # ------------------------------------------------
            # NATIVE AUDIO RESPONSE
            # ------------------------------------------------

            content = response.server_content

            if not content:
                continue

            if content.interrupted:

                await websocket.send_json({
                    "type": "interrupted",
                })

                continue

            if content.model_turn:

                for part in (
                    content.model_turn.parts
                ):

                    if (
                        part.inline_data
                        and part.inline_data.data
                    ):

                        await websocket.send_bytes(
                            part.inline_data.data
                        )


# ============================================================
# WEBSOCKET ENDPOINT
# ============================================================

@app.websocket("/ws/voice")
async def voice_websocket(
    websocket: WebSocket,
):

    await websocket.accept()

    print(
        "\nBrowser connected to OpsPilot AI."
    )

    project_id = os.environ.get(
        "GOOGLE_CLOUD_PROJECT"
    )

    location = os.environ.get(
        "GOOGLE_CLOUD_LOCATION"
    )

    if not project_id or not location:

        await websocket.send_json({
            "type": "error",
            "message": (
                "Google Cloud project or location "
                "is not configured."
            ),
        })

        await websocket.close()

        return

    client = genai.Client(
        vertexai=True,
        project=project_id,
        location=location,
    )

    config = {
        "response_modalities": [
            "AUDIO"
        ],

        "tools": [
            {
                "function_declarations": [
                    INVESTIGATION_TOOL,
                    REMEDIATION_TOOL,
                    VERIFICATION_TOOL,
                ]
            }
        ],

        "system_instruction": (
            "You are OpsPilot AI, a voice-first CloudOps "
            "incident-response assistant for hands-busy "
            "on-call engineers. "

            "Support natural English and Hindi-English "
            "conversation. "

            "Keep spoken replies concise and operational. "

            "For the demo payment-service incident, use "
            "incident identifier INC-001. "

            "When the engineer asks you to investigate, call "
            "investigate_incident before reporting metrics. "

            "Use only tool-returned monitoring evidence. "

            "Monitoring data and remediation are simulated. "

            "Distinguish possible causes from confirmed causes. "

            "Do not invent metrics, logs, actions, approvals, "
            "or verification outcomes. "

            "When the engineer asks to fix, restart, remediate, "
            "or proceed with the recommended action, call "
            "request_remediation using incident INC-001 and "
            "action restart_application. "

            "The request_remediation tool waits for a human "
            "operator to approve or reject the action through "
            "the Streamlit dashboard. "

            "You cannot approve your own remediation request. "

            "While approval is pending, do not claim that the "
            "action has executed. "

            "If the tool returns DENIED or TIMEOUT, clearly say "
            "that no action was performed. "

            "If the tool returns EXECUTED, use the returned "
            "verification evidence before reporting recovery. "

            "Only report recovery when verification is PASSED. "

            "If asked separately to verify health, call "
            "verify_incident. "

            "Report timing values accurately when present. "

            "Do not describe prototype timing as production "
            "MTTR improvement."
        ),
    }

    try:

        # Starting the browser voice session starts a
        # clean demonstration.
        reset_demo_state()

        print(
            "Connecting to Gemini Live..."
        )

        async with client.aio.live.connect(
            model=MODEL,
            config=config,
        ) as session:

            print(
                "Gemini Live session established."
            )

            await websocket.send_json({
                "type": "connected",
                "message": (
                    "OpsPilot AI connected to Gemini Live"
                ),
            })

            tasks = [
                asyncio.create_task(
                    browser_to_gemini(
                        websocket,
                        session,
                    )
                ),

                asyncio.create_task(
                    gemini_to_browser(
                        websocket,
                        session,
                    )
                ),
            ]

            try:

                done, pending = await asyncio.wait(
                    tasks,
                    return_when=(
                        asyncio.FIRST_COMPLETED
                    ),
                )

                for task in done:
                    task.result()

            finally:

                for task in tasks:
                    task.cancel()

                await asyncio.gather(
                    *tasks,
                    return_exceptions=True,
                )

    except WebSocketDisconnect:

        print(
            "Browser WebSocket disconnected."
        )

    except Exception as error:

        print(
            "OpsPilot AI voice server error:",
            error,
        )

        try:

            await websocket.send_json({
                "type": "error",
                "message": (
                    "Voice session encountered an error."
                ),
            })

        except Exception:
            pass

    finally:

        await client.aio.aclose()

        print(
            "Gemini Live client closed."
        )