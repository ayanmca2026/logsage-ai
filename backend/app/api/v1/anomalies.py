"""Anomaly detection API endpoints."""

from __future__ import annotations

import math
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.anomaly import Anomaly
from app.models.log_file import LogFile
from app.models.user import User
from app.schemas.anomaly import (
    AnomalyDetectionRunResponse,
    AnomalyResponse,
    PaginatedAnomaliesResponse,
)
from app.services.anomaly_service import run_anomaly_detection_for_file
from app.services.incident_service import create_or_update_incidents_from_file

router = APIRouter(prefix="/anomalies", tags=["Anomalies"])


@router.post("/detect/{file_id}", response_model=AnomalyDetectionRunResponse)
def detect_anomalies(
    file_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AnomalyDetectionRunResponse:
    log_file = (
        db.query(LogFile)
        .filter(LogFile.id == file_id, LogFile.user_id == current_user.id)
        .first()
    )
    if log_file is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Log file not found.")

    result = run_anomaly_detection_for_file(
        db=db,
        user_id=current_user.id,
        log_file=log_file,
        replace_existing=True,
    )
    if result["anomalies"]:
        create_or_update_incidents_from_file(
            db=db,
            user_id=current_user.id,
            log_file_id=log_file.id,
            anomalies=result["anomalies"],
        )

    return AnomalyDetectionRunResponse(
        log_file_id=result["log_file_id"],
        model_available=result["model_available"],
        model_name=result["model_name"],
        status=result["status"],
        message=result["message"],
        windows_evaluated=result["windows_evaluated"],
        anomalies_detected=result["anomalies_detected"],
        anomalies=[AnomalyResponse.model_validate(a) for a in result["anomalies"]],
    )


@router.get("", response_model=PaginatedAnomaliesResponse)
def list_anomalies(
    file_id: Optional[int] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PaginatedAnomaliesResponse:
    query = db.query(Anomaly).filter(Anomaly.user_id == current_user.id)
    if file_id is not None:
        query = query.filter(Anomaly.log_file_id == file_id)
    if severity:
        query = query.filter(Anomaly.severity == severity.strip().upper())

    total = query.count()
    total_pages = max(math.ceil(total / page_size), 1)
    offset = (page - 1) * page_size

    rows = (
        query.order_by(Anomaly.anomaly_score.desc(), Anomaly.detected_at.desc())
        .offset(offset)
        .limit(page_size)
        .all()
    )
    return PaginatedAnomaliesResponse(
        items=[AnomalyResponse.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/{anomaly_id}", response_model=AnomalyResponse)
def get_anomaly(
    anomaly_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AnomalyResponse:
    anomaly = (
        db.query(Anomaly)
        .filter(Anomaly.id == anomaly_id, Anomaly.user_id == current_user.id)
        .first()
    )
    if anomaly is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Anomaly not found.")
    return AnomalyResponse.model_validate(anomaly)
