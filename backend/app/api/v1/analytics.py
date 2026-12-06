"""Dashboard analytics API endpoints backed by real PostgreSQL aggregations."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.anomaly import Anomaly
from app.models.incident import Incident
from app.models.log_entry import LogEntry
from app.models.log_file import LogFile
from app.models.user import User
from app.schemas.analytics import (
    AnalyticsOverviewResponse,
    AnalyticsSeverityResponse,
    AnalyticsTrendsResponse,
    SeverityBucket,
    TrendPoint,
)
from app.schemas.log import ErrorGroupResponse
from app.services.anomaly_service import get_ml_model_status
from app.services.grouping_service import group_error_entries

router = APIRouter(prefix="/analytics", tags=["Analytics"])


def _apply_log_filters(
    query,
    user_id: int,
    file_id: Optional[int],
    severity: Optional[str],
    start_date: Optional[datetime],
    end_date: Optional[datetime],
):
    query = query.filter(LogEntry.user_id == user_id)
    if file_id is not None:
        query = query.filter(LogEntry.log_file_id == file_id)
    if severity:
        query = query.filter(LogEntry.severity == severity.strip().upper())
    if start_date is not None:
        query = query.filter(LogEntry.timestamp >= start_date)
    if end_date is not None:
        query = query.filter(LogEntry.timestamp <= end_date)
    return query


@router.get("/overview", response_model=AnalyticsOverviewResponse)
def get_analytics_overview(
    file_id: Optional[int] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AnalyticsOverviewResponse:
    file_query = db.query(LogFile).filter(LogFile.user_id == current_user.id)
    if file_id is not None:
        file_query = file_query.filter(LogFile.id == file_id)
    total_files = file_query.count()

    log_base = _apply_log_filters(
        db.query(LogEntry.severity, func.count(LogEntry.id)),
        user_id=current_user.id,
        file_id=file_id,
        severity=severity,
        start_date=start_date,
        end_date=end_date,
    )
    sev_rows = log_base.group_by(LogEntry.severity).all()
    sev_counts: Dict[str, int] = {str(sev): int(cnt) for sev, cnt in sev_rows}
    total_logs = sum(sev_counts.values())

    anom_query = db.query(Anomaly).filter(Anomaly.user_id == current_user.id)
    if file_id is not None:
        anom_query = anom_query.filter(Anomaly.log_file_id == file_id)
    total_anomalies = anom_query.count()

    inc_query = db.query(Incident.status, func.count(Incident.id)).filter(
        Incident.user_id == current_user.id
    )
    if file_id is not None:
        inc_query = inc_query.filter(Incident.log_file_id == file_id)
    if severity:
        inc_query = inc_query.filter(Incident.severity == severity.strip().upper())
    inc_rows = inc_query.group_by(Incident.status).all()
    inc_counts: Dict[str, int] = {str(st): int(cnt) for st, cnt in inc_rows}

    ml_ready, ml_status = get_ml_model_status()

    return AnalyticsOverviewResponse(
        total_uploaded_files=total_files,
        total_processed_logs=total_logs,
        total_info_logs=sev_counts.get("INFO", 0),
        total_warning_logs=sev_counts.get("WARNING", 0),
        total_error_logs=sev_counts.get("ERROR", 0),
        total_critical_logs=sev_counts.get("CRITICAL", 0),
        total_debug_logs=sev_counts.get("DEBUG", 0),
        total_unknown_logs=sev_counts.get("UNKNOWN", 0),
        total_detected_anomalies=total_anomalies,
        total_open_incidents=inc_counts.get("OPEN", 0),
        total_investigating_incidents=inc_counts.get("INVESTIGATING", 0),
        total_resolved_incidents=inc_counts.get("RESOLVED", 0),
        total_closed_incidents=inc_counts.get("CLOSED", 0),
        ml_model_ready=ml_ready,
        ml_model_status=ml_status,
    )


@router.get("/trends", response_model=AnalyticsTrendsResponse)
def get_analytics_trends(
    file_id: Optional[int] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AnalyticsTrendsResponse:
    entries = (
        _apply_log_filters(
            db.query(LogEntry),
            user_id=current_user.id,
            file_id=file_id,
            severity=severity,
            start_date=start_date,
            end_date=end_date,
        )
        .order_by(LogEntry.timestamp.asc(), LogEntry.id.asc())
        .limit(5000)
        .all()
    )

    anom_query = db.query(Anomaly).filter(Anomaly.user_id == current_user.id)
    if file_id is not None:
        anom_query = anom_query.filter(Anomaly.log_file_id == file_id)
    anomalies = anom_query.all()

    buckets: Dict[str, Dict[str, int]] = defaultdict(
        lambda: {"total_logs": 0, "error_logs": 0, "critical_logs": 0, "warning_logs": 0, "anomalies": 0}
    )

    for entry in entries:
        ts = entry.timestamp or entry.created_at
        bucket_key = ts.strftime("%Y-%m-%d %H:%M")
        buckets[bucket_key]["total_logs"] += 1
        if entry.severity == "ERROR":
            buckets[bucket_key]["error_logs"] += 1
        elif entry.severity == "CRITICAL":
            buckets[bucket_key]["critical_logs"] += 1
        elif entry.severity == "WARNING":
            buckets[bucket_key]["warning_logs"] += 1

    for anom in anomalies:
        ts = anom.window_start or anom.detected_at
        bucket_key = ts.strftime("%Y-%m-%d %H:%M")
        buckets[bucket_key]["anomalies"] += 1

    trend_points: List[TrendPoint] = [
        TrendPoint(bucket=k, **buckets[k])
        for k in sorted(buckets.keys())[-30:]
    ]

    error_entries = [e for e in entries if e.severity in ("CRITICAL", "ERROR", "WARNING")]
    grouped = group_error_entries(error_entries, limit=8)

    return AnalyticsTrendsResponse(
        trends=trend_points,
        common_error_patterns=[ErrorGroupResponse(**g) for g in grouped],
    )


@router.get("/severity", response_model=AnalyticsSeverityResponse)
def get_analytics_severity(
    file_id: Optional[int] = Query(default=None),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AnalyticsSeverityResponse:
    log_query = _apply_log_filters(
        db.query(LogEntry.severity, func.count(LogEntry.id)),
        user_id=current_user.id,
        file_id=file_id,
        severity=None,
        start_date=start_date,
        end_date=end_date,
    )
    log_rows = dict(log_query.group_by(LogEntry.severity).all())

    inc_query = db.query(Incident.severity, func.count(Incident.id)).filter(
        Incident.user_id == current_user.id
    )
    if file_id is not None:
        inc_query = inc_query.filter(Incident.log_file_id == file_id)
    inc_rows = dict(inc_query.group_by(Incident.severity).all())

    log_order = ("CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG", "UNKNOWN")
    inc_order = ("CRITICAL", "HIGH", "MEDIUM", "LOW")

    return AnalyticsSeverityResponse(
        log_severity_distribution=[
            SeverityBucket(severity=s, count=int(log_rows.get(s, 0))) for s in log_order
        ],
        incident_severity_distribution=[
            SeverityBucket(severity=s, count=int(inc_rows.get(s, 0))) for s in inc_order
        ],
    )
