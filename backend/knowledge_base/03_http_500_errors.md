# HTTP 500, 502, 503, and 504 Server Errors

## Overview
HTTP 5xx responses indicate server-side failures: `500 Internal Server Error` (unhandled exception), `502 Bad Gateway` (invalid upstream response), `503 Service Unavailable` (overload or maintenance), and `504 Gateway Timeout` (upstream did not respond in time).

## Common Root Causes
1. Unhandled application exception triggered by unexpected payload shape, null field, or external dependency failure (500).
2. Reverse proxy (Nginx/ALB/Ingress) unable to reach application worker or worker crashed mid-request (502).
3. Worker pool saturation, health check failure, or downstream circuit breaker tripped (503).
4. Slow database query or external API stall exceeding proxy read timeout (504).

## Investigation Steps
1. Trace the failing request ID or endpoint path across reverse proxy logs and application stack traces.
2. Identify whether 5xx errors correlate with a recent deployment, traffic surge, or a specific upstream dependency.
3. Check worker process restarts (OOM kills or segfaults often manifest as 502 at the proxy layer).
4. Measure p95/p99 endpoint latency leading up to 503/504 spikes.

## Corrective Actions
- Add defensive input validation (Pydantic schemas) and structured global exception handlers returning safe error payloads.
- Tune worker concurrency, readiness probes, and graceful shutdown drain timeouts.
- Offload slow work (emails, PDF generation, bulk exports) to background workers or queues.
