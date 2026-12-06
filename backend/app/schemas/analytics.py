"""Dashboard analytics Pydantic schemas."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel

from app.schemas.log import ErrorGroupResponse


class AnalyticsOverviewResponse(BaseModel):
    total_uploaded_files: int
    total_processed_logs: int
    total_info_logs: int
    total_warning_logs: int
    total_error_logs: int
    total_critical_logs: int
    total_debug_logs: int
    total_unknown_logs: int
    total_detected_anomalies: int
    total_open_incidents: int
    total_investigating_incidents: int
    total_resolved_incidents: int
    total_closed_incidents: int
    ml_model_ready: bool
    ml_model_status: str


class TrendPoint(BaseModel):
    bucket: str
    total_logs: int
    error_logs: int
    critical_logs: int
    warning_logs: int
    anomalies: int


class AnalyticsTrendsResponse(BaseModel):
    trends: List[TrendPoint]
    common_error_patterns: List[ErrorGroupResponse]


class SeverityBucket(BaseModel):
    severity: str
    count: int


class AnalyticsSeverityResponse(BaseModel):
    log_severity_distribution: List[SeverityBucket]
    incident_severity_distribution: List[SeverityBucket]
