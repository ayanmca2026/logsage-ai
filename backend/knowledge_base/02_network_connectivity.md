# Network Connectivity Errors & Socket Resets

## Overview
Network connectivity errors appear as `ConnectionResetError`, `BrokenPipeError`, `ECONNREFUSED`, `ECONNRESET`, `NameResolutionError`, or `Temporary failure in name resolution`.

## Common Root Causes
1. Upstream service crashed, restarted during rolling deployment, or closed idle keep-alive sockets prematurely.
2. DNS resolution failure or stale DNS cache inside containers/pods.
3. Firewall, VPC routing, or Kubernetes NetworkPolicy blocking egress/ingress traffic.
4. MTU mismatch or ephemeral port exhaustion under high outbound connection churn.

## Investigation Steps
1. Check whether the target host/port is reachable from the failing service instance and verify DNS resolution.
2. Correlate `Connection reset by peer` timestamps with upstream pod/container restarts or autoscaling events.
3. Inspect TCP socket states (`ESTABLISHED`, `TIME_WAIT`, `CLOSE_WAIT`) and connection reuse settings.
4. Verify TLS handshake compatibility and certificate validity for HTTPS upstream calls.

## Corrective Actions
- Reuse persistent HTTP connection pools (`httpx.AsyncClient` / `requests.Session`) instead of opening new sockets per request.
- Configure bounded retries with jitter for idempotent requests and graceful shutdown hooks on upstream services.
- Align client keep-alive timeout slightly below upstream/load-balancer idle timeout.
