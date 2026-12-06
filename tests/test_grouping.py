"""Tests for Drain3 template extraction and recurring error grouping."""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

from app.services.grouping_service import (
    extract_templates_batch,
    group_error_entries,
    normalize_message_tokens,
)


def test_normalize_message_tokens_masks_variables():
    msg = (
        "2026-11-26 10:30:22 Request 550e8400-e29b-41d4-a716-446655440000 "
        "from 192.168.1.42:8080 user_id=9876 failed with 0xdeadbeef after 450 ms"
    )
    norm = normalize_message_tokens(msg)
    assert "<UUID>" in norm
    assert "<IP>" in norm
    assert "<TIMESTAMP>" in norm
    assert "<HEX>" in norm
    assert "user_id=<ID>" in norm
    assert "9876" not in norm
    assert "450" not in norm


def test_extract_templates_groups_similar_messages():
    messages = [
        "Database connection refused on host 10.0.0.1 port 5432",
        "Database connection refused on host 10.0.0.2 port 5432",
        "Timeout waiting for upstream payment-api after 3000 ms",
    ]
    templates = extract_templates_batch(messages)
    assert len(templates) == 3
    assert templates[0][1] == templates[1][1]
    assert templates[0][1] != templates[2][1]


def test_group_error_entries_aggregates_counts_and_times():
    t1 = datetime(2026, 11, 26, 10, 0, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 11, 26, 10, 5, 0, tzinfo=timezone.utc)
    t3 = datetime(2026, 11, 26, 10, 2, 0, tzinfo=timezone.utc)
    entries = [
        SimpleNamespace(
            template_hash="abc123",
            normalized_template="Connection refused to <IP>",
            message="Connection refused to 10.0.0.1",
            severity="ERROR",
            source="db",
            timestamp=t1,
            created_at=t1,
        ),
        SimpleNamespace(
            template_hash="abc123",
            normalized_template="Connection refused to <IP>",
            message="Connection refused to 10.0.0.2",
            severity="CRITICAL",
            source="db",
            timestamp=t2,
            created_at=t2,
        ),
        SimpleNamespace(
            template_hash="def456",
            normalized_template="Cache miss",
            message="Cache miss",
            severity="WARNING",
            source="cache",
            timestamp=t3,
            created_at=t3,
        ),
    ]
    groups = group_error_entries(entries, limit=5)
    assert len(groups) == 2
    assert groups[0]["template_hash"] == "abc123"
    assert groups[0]["occurrence_count"] == 2
    assert groups[0]["severity"] == "CRITICAL"
    assert groups[0]["first_occurrence"] == t1
    assert groups[0]["latest_occurrence"] == t2
