# High CPU Utilization & Contention

## Overview
CPU saturation typically surfaces as `high cpu`, `CPU throttling`, `event loop lag`, `health check timeout`, or sudden request latency spikes across all endpoints.

## Common Root Causes
1. Tight polling loops, inefficient regex backtracking (ReDoS), or unoptimized O(N^2) data processing on large logs.
2. Synchronous CPU-bound tasks (password hashing bursts, ML training/embedding generation, PDF rendering) running on the main web worker thread.
3. Insufficient worker count or aggressive container CPU CFS quota throttling.
4. Infinite retry loops triggered by failing downstream requests.

## Investigation Steps
1. Capture CPU flamegraphs or Python `cProfile` / `py-spy` samples during high-CPU windows.
2. Check regex complexity against long malformed log lines to rule out catastrophic backtracking.
3. Correlate CPU spikes with specific API endpoints (e.g., `/uploads`, `/anomalies/detect`, `/explain`).
4. Inspect container CPU throttling metrics (`nr_throttled`).

## Corrective Actions
- Anchor regular expressions and bound input line lengths before matching.
- Offload CPU-heavy tasks to worker processes or dedicated background queues, keeping web workers responsive.
- Batch embedding and database bulk inserts rather than running per-row operations.
