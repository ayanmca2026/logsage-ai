"""Modular, deterministic rule-based and explicit severity classification engine.

Note: Severity classification uses explicit parsed severity fields when present and
deterministic keyword/pattern rules for unstructured messages. It is intentionally
rule-based rather than ML-based so predictions remain predictable and explainable.
"""

from __future__ import annotations

import re
from typing import Optional, Tuple

VALID_SEVERITIES = ("INFO", "WARNING", "ERROR", "CRITICAL", "DEBUG", "UNKNOWN")

_EXPLICIT_ALIASES = {
    "INFO": "INFO",
    "INFORMATION": "INFO",
    "NOTICE": "INFO",
    "WARN": "WARNING",
    "WARNING": "WARNING",
    "ERR": "ERROR",
    "ERROR": "ERROR",
    "CRITICAL": "CRITICAL",
    "CRIT": "CRITICAL",
    "FATAL": "CRITICAL",
    "SEVERE": "CRITICAL",
    "EMERG": "CRITICAL",
    "EMERGENCY": "CRITICAL",
    "ALERT": "CRITICAL",
    "PANIC": "CRITICAL",
    "DEBUG": "DEBUG",
    "TRACE": "DEBUG",
    "FINE": "DEBUG",
}

_RULE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "CRITICAL",
        re.compile(
            r"(?i)\b(out of memory|oom[- ]?killer|oom|segmentation fault|sigsegv|kernel panic|"
            r"fatal|panic|unrecoverable|service unavailable|database down|data corruption|"
            r"no space left on device|disk full|circuit breaker open|node down)\b"
        ),
    ),
    (
        "ERROR",
        re.compile(
            r"(?i)\b(exception|traceback|failed|failure|error|connection refused|timed out|timeout|"
            r"unauthorized|forbidden|deadlock|broken pipe|connection reset|nullpointer|"
            r"keyerror|valueerror|typeerror|operationalerror|importerror|http\s*50[0-9]|"
            r"status[=:\s]+50[0-9]|502 bad gateway|503 service|504 gateway|invalid token)\b"
        ),
    ),
    (
        "WARNING",
        re.compile(
            r"(?i)\b(warn|warning|deprecated|retry|retrying|slow query|high memory|"
            r"high cpu|latency|threshold|rate limit|throttled|pool exhausted|degraded|"
            r"disk usage above|memory usage|evicting)\b"
        ),
    ),
    (
        "DEBUG",
        re.compile(r"(?i)\b(debug|trace|cache hit|cache miss|sql=|entering method|exiting method)\b"),
    ),
    (
        "INFO",
        re.compile(
            r"(?i)\b(started|listening|connected|completed|succeeded|success|health check|"
            r"initialized|ready|accepted connection|scheduled job|migrated|heartbeat)\b"
        ),
    ),
)


def normalize_explicit_severity(raw_level: Optional[str]) -> Optional[str]:
    """Map raw level tokens (e.g., WARN, FATAL, ERR) to canonical severities."""
    if not raw_level:
        return None
    cleaned = raw_level.strip().strip("[]():").upper()
    return _EXPLICIT_ALIASES.get(cleaned)


def classify_severity(message: str, explicit_level: Optional[str] = None) -> Tuple[str, str]:
    """Classify log severity and return (severity, classification_method).

    classification_method is 'explicit' when derived from an explicit severity field,
    or 'rule_based' when inferred from message keywords/patterns.
    """
    normalized = normalize_explicit_severity(explicit_level)
    if normalized:
        return normalized, "explicit"

    text = (message or "").strip()
    if not text:
        return "UNKNOWN", "rule_based"

    for severity, pattern in _RULE_PATTERNS:
        if pattern.search(text):
            return severity, "rule_based"

    return "UNKNOWN", "rule_based"
