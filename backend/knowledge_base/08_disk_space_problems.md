# Disk Space Exhaustion & Storage Errors

## Overview
Storage failures manifest as `OSError: [Errno 28] No space left on device`, `disk full`, `disk usage above threshold`, `read-only file system`, or failed log/report writes.

## Common Root Causes
1. Unbounded retention of uploaded log files, generated PDF reports, or unrotated application log files.
2. Temporary files or orphaned artifacts accumulating in `/tmp` or local storage directories.
3. Database WAL / transaction logs growing unchecked on a shared volume.
4. Inode exhaustion from millions of small files even when block capacity appears available.

## Investigation Steps
1. Check filesystem block and inode utilization (`df -h` and `df -i`) on persistent storage mounts.
2. Identify largest directories (`du -sh`) across uploads, reports, database volumes, and container logs.
3. Verify whether file deletion endpoints cleanly remove files from disk as well as database records.
4. Inspect log rotation configuration (Docker `json-file` max-size / logrotate).

## Corrective Actions
- Enforce upload size limits (`MAX_UPLOAD_SIZE_MB`) and deduplicate identical uploads via content hashing.
- Implement scheduled cleanup/retention policies for expired reports and temporary artifacts.
- Use durable external object storage (S3/GCS) or dedicated persistent volumes in production deployments.
