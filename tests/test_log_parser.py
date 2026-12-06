"""Tests for multi-format log parsing (TXT, CSV, JSON, malformed tracking)."""

from __future__ import annotations

import json

from app.services.log_parser_service import parse_log_content, parse_timestamp


def test_parse_timestamp_formats():
    assert parse_timestamp("2026-11-26 10:30:22") is not None
    assert parse_timestamp("2026-11-26T10:30:22Z") is not None
    assert parse_timestamp("2026-11-26-10.30.22.123456") is not None
    assert parse_timestamp(1764153022) is not None
    assert parse_timestamp("not-a-timestamp") is None


def test_parse_txt_multiple_formats_and_malformed():
    content = "\n".join(
        [
            "2026-11-26 10:30:22 ERROR db-service: Database connection refused.",
            "[2026-11-26 10:30:25] [WARNING] [cache] High memory consumption.",
            '{"timestamp":"2026-11-26T10:30:30","level":"INFO","message":"Health check succeeded"}',
            "",
            "unstructured message without timestamp or level",
            "   ",
        ]
    )
    res = parse_log_content(content, file_format="txt")
    assert res.total_lines == 6
    assert res.parsed_count == 4
    assert res.skipped_count == 2
    assert res.error_count == 0
    assert res.records[0].severity == "ERROR"
    assert res.records[0].source == "db-service"
    assert res.records[1].severity == "WARNING"
    assert res.records[1].source == "cache"
    assert res.records[2].severity == "INFO"
    assert res.records[3].timestamp is None
    assert res.records[3].severity == "UNKNOWN"


def test_parse_csv_with_missing_message_row():
    csv_text = (
        "timestamp,level,service,message\n"
        "2026-11-26 10:00:00,ERROR,auth-api,Invalid token signature HTTP 500\n"
        "2026-11-26 10:00:05,INFO,auth-api,\n"
        "2026-11-26 10:00:10,CRITICAL,billing,Out of memory killer triggered\n"
    )
    res = parse_log_content(csv_text, file_format="csv")
    assert res.parsed_count == 2
    assert res.error_count == 1
    assert res.records[0].severity == "ERROR"
    assert res.records[0].source == "auth-api"
    assert res.records[1].severity == "CRITICAL"


def test_parse_json_array_and_malformed_items():
    payload = [
        {"timestamp": "2026-11-26T10:30:22Z", "level": "ERROR", "service": "api", "message": "Connection timeout"},
        {"timestamp": "2026-11-26T10:30:23Z", "level": "INFO"},  # missing message
        "invalid-item",
    ]
    res = parse_log_content(json.dumps(payload), file_format="json")
    assert res.parsed_count == 1
    assert res.error_count == 2
    assert res.records[0].severity == "ERROR"
    assert res.records[0].source == "api"


def test_parse_ndjson_with_bad_line():
    ndjson = (
        '{"timestamp":"2026-11-26T10:00:00Z","level":"INFO","message":"Started"}\n'
        "{bad json line\n"
        '{"timestamp":"2026-11-26T10:00:02Z","level":"ERROR","message":"Database failure"}\n'
    )
    res = parse_log_content(ndjson, file_format="json")
    assert res.parsed_count == 2
    assert res.error_count == 1
    assert len(res.parse_errors) == 1
