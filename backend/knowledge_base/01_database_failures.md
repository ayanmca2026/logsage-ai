# Database Connection Failures & Pool Exhaustion

## Overview
Database connection failures typically surface as `connection refused`, `OperationalError`, `could not connect to server`, `FATAL: remaining connection slots are reserved`, or `QueuePool limit of size X overflow Y reached`.

## Common Root Causes
1. Database server unreachable due to crash, restart, or network ACL/security-group rule blocking port 5432/3306.
2. Connection pool exhaustion caused by unclosed sessions, long-running transactions, or traffic spikes exceeding `max_connections`.
3. Invalid or rotated database credentials, expired TLS certificates, or mismatched `DATABASE_URL`.
4. Deadlocks or lock contention causing queries to stall until connection timeout.

## Investigation Steps
1. Verify database server health and readiness probes (`pg_isready` or managed DB status dashboard).
2. Inspect active connections and long-running queries (`SELECT pid, state, query_start, query FROM pg_stat_activity`).
3. Check application pool metrics (`pool_size`, `max_overflow`, `pool_timeout`) and confirm sessions are closed in `finally` blocks.
4. Review recent schema migrations or credential rotations coinciding with the `first_occurrence` timestamp.

## Corrective Actions
- Ensure every DB session uses a context manager or FastAPI `yield` dependency that closes on completion/exception.
- Introduce connection pooling (e.g., PgBouncer or tuned SQLAlchemy `pool_size` + `pool_pre_ping=True`).
- Add retry with exponential backoff for transient startup/failover errors and enforce `statement_timeout`.
