from datetime import datetime, timezone


INCIDENTS = {
    "INC-001": {
        "application": "payment-service",
        "environment": "PROD",
        "status": "DEGRADED",
        "metrics": {
            "cpu_percent": 94,
            "memory_percent": 72,
            "response_time_ms": 4800,
            "http_5xx_percent": 12,
        },
        "logs": [
            "ERROR: Application request timeout",
            "WARN: CPU utilization exceeded 90%",
            "ERROR: HTTP 503 Service Unavailable",
        ],
    }
}


def investigate_incident(incident_id: str) -> dict:
    """Retrieve simulated monitoring evidence for an incident."""

    incident = INCIDENTS.get(incident_id)

    if incident is None:
        return {
            "incident_id": incident_id,
            "status": "NOT_FOUND",
            "message": "Incident not found",
        }

    metrics = incident["metrics"]

    findings = []

    if metrics["cpu_percent"] > 90:
        findings.append("Critical CPU utilization detected")

    if metrics["response_time_ms"] > 2000:
        findings.append("Application response time is elevated")

    if metrics["http_5xx_percent"] > 5:
        findings.append("High HTTP server error rate detected")

    return {
        "incident_id": incident_id,
        "application": incident["application"],
        "environment": incident["environment"],
        "status": incident["status"],
        "metrics": metrics,
        "logs": incident["logs"],
        "findings": findings,
        "possible_cause": (
            "CPU saturation may be contributing to "
            "application latency and HTTP errors."
        ),
        "investigated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "data_source": "SIMULATED",
    }

def verify_incident(incident_id: str) -> dict:
    """Verify simulated application health after remediation."""

    incident = INCIDENTS.get(incident_id)

    if incident is None:
        return {
            "status": "NOT_FOUND",
            "message": "Incident not found"
        }

    metrics = incident["metrics"]

    healthy = (
        metrics["cpu_percent"] < 80
        and metrics["response_time_ms"] < 2000
        and metrics["http_5xx_percent"] < 5
    )

    return {
        "incident_id": incident_id,
        "application": incident["application"],
        "status": "RECOVERED" if healthy else "DEGRADED",
        "metrics": metrics.copy(),
        "verification": "PASSED" if healthy else "FAILED",
        "data_source": "SIMULATED",
    }

def reset_demo_incident() -> dict:
    """Restore the simulated incident to its initial state."""

    INCIDENTS["INC-001"] = {
        "application": "payment-service",
        "environment": "PROD",
        "status": "DEGRADED",
        "metrics": {
            "cpu_percent": 94,
            "memory_percent": 72,
            "response_time_ms": 4800,
            "http_5xx_percent": 12,
        },
        "logs": [
            "ERROR: Application request timeout",
            "WARN: CPU utilization exceeded 90%",
            "ERROR: HTTP 503 Service Unavailable",
        ],
    }

    return {
        "incident_id": "INC-001",
        "status": "RESET",
        "data_source": "SIMULATED",
    }

if __name__ == "__main__":

    import json

    result = investigate_incident("INC-001")

    print(json.dumps(result, indent=2))