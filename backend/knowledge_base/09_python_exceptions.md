# Common Python Exceptions in Production Services

## Overview
Frequently observed Python runtime exceptions include `KeyError`, `ValueError`, `TypeError`, `AttributeError`, `JSONDecodeError`, `ImportError`, and SQLAlchemy `IntegrityError` / `OperationalError`.

## Common Root Causes
1. `KeyError` / `AttributeError`: Accessing missing keys in external JSON payloads or `None` ORM relationships without `.get()` or null guards.
2. `ValueError` / `JSONDecodeError`: Malformed input files, invalid timestamps, or unexpected enum/numeric strings.
3. `TypeError`: Mixing timezone-naive and timezone-aware `datetime` objects or passing unexpected types to serializers.
4. `IntegrityError`: Duplicate unique constraint violations (e.g., duplicate email or duplicate file hash) not handled cleanly.

## Investigation Steps
1. Inspect the full traceback to pinpoint the exact module, line number, and input data triggering the exception.
2. Check whether the error occurs on edge-case inputs (empty files, missing fields, malformed lines).
3. Verify datetime normalization to UTC-aware objects across parsers, ORM models, and ML windowing.
4. Confirm database constraint violations are caught and mapped to explicit HTTP 409/400 responses.

## Corrective Actions
- Validate external inputs at system boundaries with Pydantic v2 models and explicit try/except parsing.
- Normalize all datetimes to UTC (`timezone.utc`) consistently.
- Handle duplicate constraint errors gracefully and write regression unit tests for every discovered edge case.
