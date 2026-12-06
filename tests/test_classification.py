"""Tests for rule-based and explicit severity classification."""

from __future__ import annotations

from app.services.classification_service import (
    VALID_SEVERITIES,
    classify_severity,
    normalize_explicit_severity,
)


def test_explicit_severity_normalization():
    assert normalize_explicit_severity("INFO") == "INFO"
    assert normalize_explicit_severity("[WARN]") == "WARNING"
    assert normalize_explicit_severity("fatal") == "CRITICAL"
    assert normalize_explicit_severity("err") == "ERROR"
    assert normalize_explicit_severity("trace") == "DEBUG"
    assert normalize_explicit_severity("custom_unknown") is None


def test_classify_uses_explicit_level_first():
    sev, method = classify_severity("Everything is fine", explicit_level="ERROR")
    assert sev == "ERROR"
    assert method == "explicit"


def test_classify_rule_based_severities():
    cases = [
        ("Out of memory: oom-killer invoked on worker", "CRITICAL"),
        ("Database connection refused on port 5432", "ERROR"),
        ("High memory consumption detected at 88%", "WARNING"),
        ("DEBUG entering method process_batch sql=SELECT 1", "DEBUG"),
        ("Application server started and listening on 8000", "INFO"),
        ("Opaque message without recognizable level markers", "UNKNOWN"),
        ("", "UNKNOWN"),
    ]
    for msg, expected in cases:
        sev, method = classify_severity(msg)
        assert sev in VALID_SEVERITIES
        assert sev == expected
        assert method == "rule_based"
