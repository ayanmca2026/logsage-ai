# Application Timeouts & Latency Degradation

## Overview
Timeout errors appear as `TimeoutError`, `ReadTimeout`, `ConnectTimeout`, `upstream timed out`, `deadline exceeded`, or `circuit breaker open`.

## Common Root Causes
1. Missing or overly generous timeouts causing cascading thread/worker starvation when one downstream dependency slows down.
2. Unindexed database queries or N+1 query loops degrading as data volume grows.
3. Synchronous blocking I/O inside an async event loop blocking concurrent requests.
4. External third-party API throttling or regional latency spikes.

## Investigation Steps
1. Separate connect timeouts (network/reachability) from read timeouts (slow downstream processing).
2. Inspect slow query logs and database execution plans (`EXPLAIN ANALYZE`) for sequential scans.
3. Check if async endpoints call blocking libraries without threadpool offloading.
4. Review external API rate-limit headers and retry amplification.

## Corrective Actions
- Enforce explicit connect and read timeouts on every outbound HTTP, cache, and database call.
- Add missing database indexes, paginate list endpoints, and eliminate N+1 queries.
- Implement circuit breakers and bounded exponential backoff with jitter to prevent retry storms.
