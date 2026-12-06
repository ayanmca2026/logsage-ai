# Memory Issues, Leaks, and OOM Kills

## Overview
Memory anomalies manifest as `MemoryError`, `Out of memory`, `OOMKilled` (exit code 137), `high memory consumption`, or heavy garbage collection pauses.

## Common Root Causes
1. Unbounded in-memory caches, global lists, or large file buffers held in RAM without eviction.
2. Loading entire uploaded files, datasets, or database result sets into memory instead of streaming/chunking.
3. ML model or embedding model loaded repeatedly per request instead of singleton/app-startup caching.
4. Container memory limits set too low for peak concurrent request memory.

## Investigation Steps
1. Check container/OS exit codes (`137` indicates SIGKILL by Linux OOM killer) and memory RSS trend before failure.
2. Profile memory allocations (`tracemalloc` in Python) around endpoints handling uploads, pandas DataFrames, or ML inference.
3. Verify large models (e.g., SentenceTransformer, FAISS index) are loaded once and shared safely across requests.
4. Inspect queue/cache growth rates over uptime.

## Corrective Actions
- Stream large files and paginate database queries instead of `.all()` on unbounded tables.
- Apply `maxsize` / TTL bounds to all in-memory caches (`functools.lru_cache` or `TTLCache`).
- Configure appropriate container memory requests/limits and horizontal scaling thresholds.
