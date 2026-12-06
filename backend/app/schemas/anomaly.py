"""Anomaly detection Pydantic schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict


class AnomalyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    log_file_id: int
    log_entry_id: Optional[int] = None
    window_start: Optional[datetime] = None
    window_end: Optional[datetime] = None
    is_anomaly: bool
    anomaly_score: float
    raw_decision_score: Optional[float] = None
    severity: str
    model_name: str
    contributing_features: Optional[Dict[str, Any]] = None
    summary: Optional[str] = None
    detected_at: datetime


class PaginatedAnomaliesResponse(BaseModel):
    items: List[AnomalyResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class AnomalyDetectionRunResponse(BaseModel):
    log_file_id: int
    model_available: bool
    model_name: str
    status: str
    message: str
    windows_evaluated: int
    anomalies_detected: int
    anomalies: List[AnomalyResponse]
