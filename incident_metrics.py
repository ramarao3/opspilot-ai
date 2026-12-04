import time
from datetime import datetime, timezone


INCIDENT_TIMERS = {}


def start_incident(incident_id: str) -> dict:
    """Start timing an incident investigation."""

    if incident_id in INCIDENT_TIMERS:
        return {
            "status": "ALREADY_STARTED",
            "incident_id": incident_id,
        }

    INCIDENT_TIMERS[incident_id] = {
        "start_time": time.perf_counter(),
        "started_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "investigation_seconds": None,
        "recovery_seconds": None,
    }

    return {
        "incident_id": incident_id,
        "status": "STARTED",
    }


def record_investigation(incident_id: str) -> dict:
    """Record elapsed investigation time."""

    timer = INCIDENT_TIMERS.get(incident_id)

    if timer is None:
        return {
            "status": "NOT_STARTED",
        }

    if timer["investigation_seconds"] is None:
        timer["investigation_seconds"] = round(
            time.perf_counter() - timer["start_time"],
            2,
        )

    return {
        "incident_id": incident_id,
        "investigation_seconds": timer["investigation_seconds"],
    }


def record_recovery(incident_id: str) -> dict:
    """Record recovery time after successful verification."""

    timer = INCIDENT_TIMERS.get(incident_id)

    if timer is None:
        return {
            "status": "NOT_STARTED",
        }

    if timer["recovery_seconds"] is None:
        timer["recovery_seconds"] = round(
            time.perf_counter() - timer["start_time"],
            2,
        )

    return {
        "incident_id": incident_id,
        "status": "RECOVERED",
        "investigation_seconds": timer["investigation_seconds"],
        "recovery_seconds": timer["recovery_seconds"],
        "measurement_type": "SIMULATED_INCIDENT",
    }


if __name__ == "__main__":

    start_incident("INC-001")

    time.sleep(1)

    print(record_investigation("INC-001"))

    time.sleep(1)

    print(record_recovery("INC-001"))