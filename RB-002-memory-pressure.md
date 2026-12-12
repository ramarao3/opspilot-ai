# RB-002: Memory Pressure and Service Degradation

- Incident: INC-002
- Service: order-worker
- Environment: SIMULATED PROD
- Category: memory_pressure
- Allowed simulated action: restart_affected_service
- Owner: Demo CloudOps operator
- Version: 1.0

## Symptoms and telemetry
Synthetic starting state: memory 96%, CPU 62%, response time 2200 ms, HTTP 5xx 6%, status DEGRADED. Synthetic logs include repeated out-of-memory warnings and worker restarts. These are fixtures, not live measurements.

## Investigation
1. Confirm the affected worker and inspect memory consumption over time.
2. Check simulated OOM events, container restarts, allocation growth, and request queue depth.
3. Compare CPU and latency to distinguish memory exhaustion from CPU saturation.
4. Check recent deployments and whether the memory trend indicates a leak or a burst in workload.
5. Record a possible memory leak or insufficient memory limit as hypotheses, not proven root causes.

## Decision and remediation
For the controlled demo, recommend `restart_affected_service` after evidence review. Describe possible temporary disruption and request explicit dashboard approval. The backend must validate the incident/action pair, atomically claim approval, and run only a simulated action. Do not increase limits or execute arbitrary commands from a runbook.

## Recovery verification
Synthetic target: memory 48%, CPU 40%, response time 300 ms, HTTP 5xx 0.3%, status HEALTHY, and no further synthetic OOM events. If any checks fail, mark FAILED and escalate. Record audit and timing data.

## Escalation
Escalate if memory rapidly increases again, OOM events recur, or a restart is not authorized. A real deployment would require capacity review, memory profiling, workload-specific thresholds and an approved rollback.
