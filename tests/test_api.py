"""End-to-end API, analytics, pagination, and PDF report generation tests."""

from __future__ import annotations

from tests.conftest import register_and_login


def test_health_and_end_to_end_analytics_reports(client):
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"

    ready = client.get("/ready")
    assert ready.status_code == 200
    assert ready.json()["database"] == "connected"
    assert ready.json()["ml_model_ready"] is True
    assert ready.json()["knowledge_base_ready"] is True

    auth = register_and_login(client, email="e2e@example.com")

    log_lines = "\n".join(
        [
            "2026-11-26 09:00:00 INFO api: Application booted",
            "2026-11-26 09:00:05 WARNING cache: High memory usage 85%",
            "2026-11-26 09:00:10 ERROR worker: HTTP 500 Internal Server Error",
            "2026-11-26 09:00:15 ERROR worker: HTTP 500 Internal Server Error",
            "2026-11-26 09:00:20 CRITICAL db: Database down - no connections left",
        ]
    ).encode("utf-8")

    up = client.post(
        "/api/v1/uploads",
        headers=auth["headers"],
        files={"file": ("e2e.log", log_lines, "text/plain")},
    )
    assert up.status_code == 201
    file_id = up.json()["file"]["id"]

    # Logs pagination and filtering
    logs_p1 = client.get(f"/api/v1/logs?file_id={file_id}&page=1&page_size=2", headers=auth["headers"]).json()
    assert logs_p1["total"] == 5
    assert len(logs_p1["items"]) == 2
    assert logs_p1["total_pages"] == 3

    err_logs = client.get("/api/v1/logs?severity=ERROR", headers=auth["headers"]).json()
    assert err_logs["total"] == 2

    groups = client.get(f"/api/v1/logs/groups?file_id={file_id}", headers=auth["headers"]).json()
    assert len(groups) >= 1

    # Analytics endpoints
    overview = client.get("/api/v1/analytics/overview", headers=auth["headers"]).json()
    assert overview["total_uploaded_files"] == 1
    assert overview["total_processed_logs"] == 5
    assert overview["total_error_logs"] == 2
    assert overview["total_critical_logs"] == 1

    trends = client.get("/api/v1/analytics/trends", headers=auth["headers"]).json()
    assert len(trends["trends"]) >= 1
    assert len(trends["common_error_patterns"]) >= 1

    sev_dist = client.get("/api/v1/analytics/severity", headers=auth["headers"]).json()
    assert len(sev_dist["log_severity_distribution"]) == 6

    # Incidents + Explain + Report PDF generation & download
    inc_id = client.get("/api/v1/incidents", headers=auth["headers"]).json()["items"][0]["id"]
    assert client.post(f"/api/v1/incidents/{inc_id}/explain", headers=auth["headers"]).status_code == 200

    gen_report = client.get(f"/api/v1/reports/{inc_id}", headers=auth["headers"])
    assert gen_report.status_code == 200
    assert gen_report.json()["incident_id"] == inc_id

    report_list = client.get("/api/v1/reports", headers=auth["headers"]).json()
    assert report_list["total"] >= 1

    pdf_resp = client.get(f"/api/v1/reports/{inc_id}/download", headers=auth["headers"])
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF")


def test_production_config_normalization_and_cors_guard():
    from app.core.config import Settings

    s = Settings(
        ENVIRONMENT="production",
        SECRET_KEY="a-very-secure-production-secret-key-at-least-32-chars",
        DATABASE_URL="postgres://user:pass@db.example.com:5432/prod_db",
        CORS_ORIGINS="*, https://logsage.vercel.app",
    )
    assert s.DATABASE_URL.startswith("postgresql+psycopg2://")
    assert s.cors_origins_list == ["https://logsage.vercel.app"]
