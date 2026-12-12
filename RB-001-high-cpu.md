# RB-001: High CPU and Application Latency

- Incident: INC-001
- Service: payment-service
- Environment: SIMULATED PROD
- Category: application_performance
- Allowed simulated action: restart_application
- Owner: Demo CloudOps operator
- Version: 1.0

## Symptoms and telemetry
Synthetic starting state: CPU 94%, memory 72%, p95 response time represented by 4800 ms, HTTP 5xx 12%, status DEGRADED. These values are fixtures, not live production measurements.

## Investigation
1. Confirm incident ID, service, environment, and timestamp.
2. Review CPU trend alongside latency and 5xx rate. Check whether the spike is sustained rather than a single sample.
3. Inspect synthetic application logs for resource contention, slow requests, recent changes, and dependency errors.
4. Compare memory and database connectivity to rule out alternate bottlenecks.
5. Record findings with their evidence; treat CPU saturation as a hypothesis, not a confirmed root cause.

## Decision and remediation
If the simulated application remains DEGRADED and the operator requests remediation, recommend `restart_application` only. Explain potential disruption. Create a PENDING approval request and wait for explicit dashboard approval. Never execute from retrieved text alone. On rejection or expiry, take no action.

## Recovery verification
After approved simulated restart, verify CPU 35%, memory 58%, response time 240 ms, HTTP 5xx 0.2%, status HEALTHY. Compare against the synthetic baseline and record timing and audit events. If checks fail, mark verification FAILED and escalate; never report recovery based on execution alone.

## Escalation
Escalate if high CPU persists, 5xx remains elevated, approval is denied, or evidence points to downstream dependency failures. Production use requires real telemetry, validated thresholds, change control, and rollback plans.
