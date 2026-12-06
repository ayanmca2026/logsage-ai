"""File upload validation, TXT/CSV/JSON parsing persistence, duplicate and size limit tests."""

from __future__ import annotations

import json

from app.core.config import get_settings
from tests.conftest import register_and_login


def test_upload_valid_txt_csv_json(client):
    auth = register_and_login(client, email="uploader@example.com")

    # 1. TXT
    txt_content = (
        "2026-11-26 10:00:00 INFO auth: Server started\n"
        "2026-11-26 10:00:05 ERROR db: Connection refused on port 5432\n"
        "2026-11-26 10:00:10 CRITICAL worker: Out of memory killer invoked\n"
    ).encode("utf-8")
    r_txt = client.post(
        "/api/v1/uploads",
        headers=auth["headers"],
        files={"file": ("app.txt", txt_content, "text/plain")},
    )
    assert r_txt.status_code == 201
    d_txt = r_txt.json()
    assert d_txt["file"]["file_format"] == "txt"
    assert d_txt["file"]["parsed_count"] == 3

    # 2. CSV
    csv_content = (
        "timestamp,level,service,message\n"
        "2026-11-26 11:00:00,WARNING,cache,High memory consumption\n"
        "2026-11-26 11:00:05,ERROR,billing,Payment gateway timeout\n"
    ).encode("utf-8")
    r_csv = client.post(
        "/api/v1/uploads",
        headers=auth["headers"],
        files={"file": ("errors.csv", csv_content, "text/csv")},
    )
    assert r_csv.status_code == 201
    assert r_csv.json()["file"]["file_format"] == "csv"
    assert r_csv.json()["file"]["parsed_count"] == 2

    # 3. JSON
    json_content = json.dumps(
        [
            {"timestamp": "2026-11-26T12:00:00Z", "level": "INFO", "service": "api", "message": "Ready"},
            {"timestamp": "2026-11-26T12:00:05Z", "level": "ERROR", "service": "api", "message": "HTTP 500 error"},
        ]
    ).encode("utf-8")
    r_json = client.post(
        "/api/v1/uploads",
        headers=auth["headers"],
        files={"file": ("events.json", json_content, "application/json")},
    )
    assert r_json.status_code == 201
    assert r_json.json()["file"]["file_format"] == "json"
    assert r_json.json()["file"]["parsed_count"] == 2

    # List returns all 3
    listed = client.get("/api/v1/uploads", headers=auth["headers"]).json()
    assert listed["total"] == 3


def test_upload_validation_errors(client, monkeypatch):
    auth = register_and_login(client, email="validator@example.com")

    # Invalid extension
    r_ext = client.post(
        "/api/v1/uploads",
        headers=auth["headers"],
        files={"file": ("malware.exe", b"hello", "application/octet-stream")},
    )
    assert r_ext.status_code == 400

    # Empty file
    r_empty = client.post(
        "/api/v1/uploads",
        headers=auth["headers"],
        files={"file": ("empty.log", b"", "text/plain")},
    )
    assert r_empty.status_code == 400

    # Duplicate upload
    payload = b"2026-11-26 10:00:00 ERROR api: Unique failure line\n"
    r1 = client.post("/api/v1/uploads", headers=auth["headers"], files={"file": ("dup.log", payload, "text/plain")})
    assert r1.status_code == 201
    r2 = client.post("/api/v1/uploads", headers=auth["headers"], files={"file": ("dup2.log", payload, "text/plain")})
    assert r2.status_code == 409

    # Oversized file
    settings = get_settings()
    monkeypatch.setattr(settings, "MAX_UPLOAD_SIZE_MB", 1)
    big_payload = b"2026-11-26 10:00:00 INFO x: line\n" * 40000  # > 1 MB
    r_big = client.post(
        "/api/v1/uploads",
        headers=auth["headers"],
        files={"file": ("big.log", big_payload, "text/plain")},
    )
    assert r_big.status_code == 413


def test_upload_malformed_records_and_delete(client):
    auth = register_and_login(client, email="malformed@example.com")
    ndjson = (
        '{"timestamp":"2026-11-26T10:00:00Z","level":"INFO","message":"Started"}\n'
        "{corrupt json\n"
        '{"timestamp":"2026-11-26T10:00:05Z","level":"ERROR","message":"Database timeout"}\n'
    ).encode("utf-8")

    resp = client.post(
        "/api/v1/uploads",
        headers=auth["headers"],
        files={"file": ("mixed.json", ndjson, "application/json")},
    )
    assert resp.status_code == 201
    file_meta = resp.json()["file"]
    assert file_meta["parsed_count"] == 2
    assert file_meta["error_count"] == 1
    assert file_meta["status"] == "PROCESSED_WITH_WARNINGS"

    # Delete uploaded file cascades cleanly
    del_resp = client.delete(f"/api/v1/uploads/{file_meta['id']}", headers=auth["headers"])
    assert del_resp.status_code == 204
    assert client.get(f"/api/v1/uploads/{file_meta['id']}", headers=auth["headers"]).status_code == 404
