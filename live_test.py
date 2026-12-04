import asyncio
import os
import contextlib

import sounddevice as sd

from google import genai
from google.genai import types

from incident_tools import (
    INCIDENTS,
    investigate_incident,
    verify_incident,
    reset_demo_incident,
)

from remediation_tools import (
    request_remediation,
    approve_remediation,
    execute_remediation,
)

from incident_metrics import (
    INCIDENT_TIMERS,
    start_incident,
    record_investigation,
    record_recovery,
)

from incident_state import (
    save_incident_state,
    load_incident_state,
)

from audit_logger import log_event


# ============================================================
# CONFIGURATION
# ============================================================

MODEL = "gemini-live-2.5-flash-native-audio"

INCIDENT_ID = "INC-001"

INPUT_RATE = 16000
OUTPUT_RATE = 24000
CHUNK_SIZE = 1024


# ============================================================
# GEMINI TOOL DECLARATIONS
# ============================================================

INVESTIGATION_TOOL = {
    "name": "investigate_incident",
    "description": (
        "Retrieve simulated monitoring metrics, logs, "
        "and diagnostic findings for a CloudOps incident. "
        "Use INC-001 for the demo production payment service."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "incident_id": {
                "type": "STRING",
                "description": "Incident identifier such as INC-001",
            }
        },
        "required": ["incident_id"],
    },
}


REMEDIATION_TOOL = {
    "name": "request_remediation",
    "description": (
        "Request human approval to restart the simulated "
        "production application. This function requires "
        "explicit operator confirmation before execution."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "incident_id": {
                "type": "STRING",
            },
            "action": {
                "type": "STRING",
                "enum": ["restart_application"],
            },
        },
        "required": ["incident_id", "action"],
    },
}


VERIFICATION_TOOL = {
    "name": "verify_incident",
    "description": (
        "Verify simulated application health after remediation. "
        "Returns current metrics and recovery verification status."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "incident_id": {
                "type": "STRING",
            }
        },
        "required": ["incident_id"],
    },
}


# ============================================================
# SQLITE STATE MANAGEMENT
# ============================================================

def persist_incident_state(
    incident_id,
    additional_fields=None,
):
    """
    Merge current application state with existing SQLite state.

    Preserves investigation and recovery measurements
    across remediation and verification updates.
    """

    previous_state = load_incident_state(incident_id) or {}

    current_state = INCIDENTS.get(incident_id)

    if current_state is None:
        return

    previous_state.update(current_state)

    if additional_fields:
        previous_state.update(additional_fields)

    save_incident_state(
        incident_id,
        previous_state,
    )


# ============================================================
# INCIDENT INVESTIGATION
# ============================================================

def handle_investigation(arguments):

    incident_id = arguments.get(
        "incident_id", INCIDENT_ID
    )

    print(f"\nInvestigating incident: {incident_id}")

    start_incident(incident_id)

    result = investigate_incident(incident_id)

    if result.get("status") == "NOT_FOUND":
        return result

    timing = record_investigation(incident_id)

    investigation_seconds = timing.get(
        "investigation_seconds"
    )

    result["timing"] = timing

    # Persist investigation duration without losing
    # existing incident state.
    persist_incident_state(
        incident_id,
        {
            "investigation_seconds": investigation_seconds,
        },
    )

    log_event(
        incident_id,
        "INVESTIGATION_COMPLETED",
        {
            "metrics": result.get("metrics"),
            "findings": result.get("findings"),
            "investigation_seconds": investigation_seconds,
            "data_source": "SIMULATED",
        },
    )

    print(
        "Investigation duration:",
        investigation_seconds,
        "seconds",
    )

    return result


# ============================================================
# HUMAN APPROVAL AND REMEDIATION
# ============================================================

async def handle_remediation(arguments):

    incident_id = arguments.get("incident_id", "")
    action = arguments.get("action", "")

    request = request_remediation(
        incident_id=incident_id,
        action=action,
    )

    if request.get("status") != "PENDING":
        return request

    approval_id = request["approval_id"]

    log_event(
        incident_id,
        "REMEDIATION_REQUESTED",
        {
            "approval_id": approval_id,
            "action": action,
        },
    )

    print("\n" + "=" * 55)
    print("HUMAN APPROVAL REQUIRED")
    print("=" * 55)

    print(f"Incident: {incident_id}")
    print(f"Action: {action}")
    print("Execution Mode: SIMULATED")

    print("=" * 55)

    decision = await asyncio.to_thread(
        input,
        "Approve remediation? Type YES or NO: ",
    )

    # Only explicit YES is accepted.
    if decision.strip() != "YES":

        approval = approve_remediation(
            approval_id,
            False,
        )

        log_event(
            incident_id,
            "REMEDIATION_DENIED",
            {
                "approval_id": approval_id,
                "action": action,
            },
        )

        return {
            "status": "DENIED",
            "approval": approval,
            "message": "Operator rejected remediation.",
        }

    approval = approve_remediation(
        approval_id,
        True,
    )

    if approval.get("status") != "APPROVED":
        return approval

    log_event(
        incident_id,
        "REMEDIATION_APPROVED",
        {
            "approval_id": approval_id,
            "action": action,
            "approval_method": "TERMINAL_CONFIRMATION",
        },
    )

    execution = execute_remediation(approval_id)

    if execution.get("status") == "EXECUTED":

        # Preserve investigation_seconds while updating
        # the simulated application metrics.
        persist_incident_state(incident_id)

        log_event(
            incident_id,
            "REMEDIATION_EXECUTED",
            {
                "approval_id": approval_id,
                "action": action,
                "execution_mode": "SIMULATED",
            },
        )

        print("\nSimulated remediation executed.")

    return execution


# ============================================================
# RECOVERY VERIFICATION
# ============================================================

def handle_verification(arguments):

    incident_id = arguments.get(
        "incident_id", INCIDENT_ID
    )

    result = verify_incident(incident_id)

    if result.get("status") == "NOT_FOUND":
        return result

    timing = {}

    additional_fields = {
        "verification": result.get("verification"),
    }

    if result.get("verification") == "PASSED":

        timing = record_recovery(incident_id)

        if timing.get("status") == "RECOVERED":

            recovery_seconds = timing.get(
                "recovery_seconds"
            )

            additional_fields["recovery_seconds"] = (
                recovery_seconds
            )

            result["timing"] = timing

            print(
                "Prototype recovery duration:",
                recovery_seconds,
                "seconds",
            )

    # Preserve investigation duration and all previous
    # SQLite fields during verification.
    persist_incident_state(
        incident_id,
        additional_fields,
    )

    log_event(
        incident_id,
        "RECOVERY_VERIFICATION",
        {
            "verification": result.get("verification"),
            "metrics": result.get("metrics"),
            "recovery_seconds": timing.get(
                "recovery_seconds"
            ),
            "data_source": "SIMULATED",
        },
    )

    print(
        "Recovery verification:",
        result.get("verification"),
    )

    return result


# ============================================================
# MICROPHONE AUDIO STREAM
# ============================================================

async def send_audio(session):

    with sd.RawInputStream(
        samplerate=INPUT_RATE,
        blocksize=CHUNK_SIZE,
        channels=1,
        dtype="int16",
    ) as microphone:

        print("\nMicrophone ready.")
        print("Speak to OpsPilot AI.")

        while True:

            audio_data, overflowed = await asyncio.to_thread(
                microphone.read,
                CHUNK_SIZE,
            )

            if overflowed:
                print("Warning: Microphone input overflow.")

            await session.send_realtime_input(
                audio=types.Blob(
                    data=bytes(audio_data),
                    mime_type="audio/pcm;rate=16000",
                )
            )


# ============================================================
# GEMINI RESPONSE AND FUNCTION CALL HANDLING
# ============================================================

async def receive_audio(session, audio_queue):
    while True:

        async for response in session.receive():

            # ----------------------------------------------------
            # FUNCTION CALLING
            # ----------------------------------------------------

            if response.tool_call:

                function_responses = []

                for function_call in response.tool_call.function_calls:

                    print(
                        "\nGemini requested tool:",
                        function_call.name,
                    )

                    arguments = dict(
                        function_call.args or {}
                    )

                    try:

                        if function_call.name == "investigate_incident":

                            result = handle_investigation(
                                arguments
                            )

                        elif function_call.name == "request_remediation":

                            result = await handle_remediation(
                                arguments
                            )

                        elif function_call.name == "verify_incident":

                            result = handle_verification(
                                arguments
                            )

                        else:

                            result = {
                                "status": "ERROR",
                                "message": "Unsupported function",
                            }

                    except Exception as error:

                        print(
                            "Tool execution error:",
                            error,
                        )

                        result = {
                            "status": "ERROR",
                            "message": "Tool execution failed.",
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
                        function_responses=function_responses
                    )

                continue

            # ----------------------------------------------------
            # AUDIO RESPONSE
            # ----------------------------------------------------

            content = response.server_content

            if not content:
                continue

            if content.interrupted:

                while not audio_queue.empty():

                    try:
                        audio_queue.get_nowait()

                    except asyncio.QueueEmpty:
                        break

                continue

            if content.model_turn:

                for part in content.model_turn.parts:

                    if part.inline_data and part.inline_data.data:

                        await audio_queue.put(
                            part.inline_data.data
                        )


# ============================================================
# SPEAKER AUDIO OUTPUT
# ============================================================

async def play_audio(audio_queue):

    with sd.RawOutputStream(
        samplerate=OUTPUT_RATE,
        channels=1,
        dtype="int16",
    ) as speaker:

        while True:

            audio = await audio_queue.get()

            await asyncio.to_thread(
                speaker.write,
                audio,
            )


# ============================================================
# APPLICATION STARTUP
# ============================================================

async def main():

    project_id = os.environ.get(
        "GOOGLE_CLOUD_PROJECT"
    )

    location = os.environ.get(
        "GOOGLE_CLOUD_LOCATION"
    )

    if not project_id or not location:

        raise RuntimeError(
            "Google Cloud project or location is missing."
        )

    # --------------------------------------------------------
    # RESET DEMO
    # --------------------------------------------------------

    reset_demo_incident()

    INCIDENT_TIMERS.clear()

    # A fresh demo must not inherit old timing or
    # verification fields.
    save_incident_state(
        INCIDENT_ID,
        INCIDENTS[INCIDENT_ID].copy(),
    )

    log_event(
        INCIDENT_ID,
        "DEMO_STARTED",
        {
            "message": "New OpsPilot AI demo started",
            "data_source": "SIMULATED",
        },
    )

    print("\nDemo incident reset successfully.")

    # --------------------------------------------------------
    # GEMINI CLIENT
    # --------------------------------------------------------

    client = genai.Client(
        vertexai=True,
        project=project_id,
        location=location,
    )

    config = {
        "response_modalities": ["AUDIO"],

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
            "incident response assistant. "

            "You support English and Hindi-English conversation. "

            "When the engineer requests investigation of the "
            "demo production payment service, call "
            "investigate_incident with INC-001. "

            "Always use tool evidence for incident findings. "

            "Monitoring data is simulated. "

            "Distinguish possible causes from confirmed causes. "

            "When remediation is requested, call "
            "request_remediation. "

            "Human approval is mandatory. "

            "Never claim remediation was executed unless "
            "the tool confirms execution. "

            "After successful remediation, call verify_incident "
            "before reporting recovery. "

            "Only report successful recovery when verification "
            "returns PASSED. "

            "If verification fails, explain that the incident "
            "remains unresolved. "

            "Report investigation and recovery timings accurately "
            "when available. "

            "Never claim production MTTR improvements. "

            "Keep spoken responses concise and conversational."
        ),
    }

    audio_queue = asyncio.Queue(maxsize=100)

    try:

        print("\nConnecting to Gemini Live...")

        async with client.aio.live.connect(
            model=MODEL,
            config=config,
        ) as session:

            print("\nGemini Live connected successfully!")
            print("Press Ctrl+C to stop.")

            tasks = [
                asyncio.create_task(
                    send_audio(session)
                ),
                asyncio.create_task(
                    receive_audio(session, audio_queue)
                ),
                asyncio.create_task(
                    play_audio(audio_queue)
                ),
            ]

            try:
                done, pending = await asyncio.wait(
                    tasks,
                    return_when=asyncio.FIRST_COMPLETED,
                )

                for task in done:
                    task.result()

            finally:
                for task in tasks:
                    task.cancel()

                with contextlib.suppress(
                    asyncio.CancelledError
                ):
                    await asyncio.gather(
                        *tasks,
                        return_exceptions=True,
                    )

    finally:
        await client.aio.aclose()


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":

    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        print("\nOpsPilot AI stopped.")

    except Exception as error:
        print("\nApplication error:", error)