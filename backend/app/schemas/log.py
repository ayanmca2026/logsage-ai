"""Log file upload and log entry Pydantic schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict


class ParseErrorDetail(BaseModel):
    line_number: int
    reason: str
    raw_preview: str


class LogFileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    original_filename: str
    file_format: str
    file_size_bytes: int
    file_hash: str
    status: str
    total_lines: int
    parsed_count: int
    error_count: int
    skipped_count: int
    parse_errors_summary: Optional[Dict[str, Any]] = None
    created_at: datetime


class UploadResponse(BaseModel):
    file: LogFileResponse
    anomalies_detected: int = 0
    incidents_created_or_updated: int = 0
    ml_status: str = "completed"
    message: str


class LogFileListResponse(BaseModel):
    items: List[LogFileResponse]
    total: int


class LogEntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    log_file_id: int
    line_number: int
    timestamp: Optional[datetime] = None
    severity: str
    classification_method: str
    source: Optional[str] = None
    component: Optional[str] = None
    error_code: Optional[str] = None
    message: str
    normalized_template: Optional[str] = None
    template_hash: Optional[str] = None
    created_at: datetime


class PaginatedLogsResponse(BaseModel):
    items: List[LogEntryResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class ErrorGroupResponse(BaseModel):
    template_hash: str
    normalized_template: str
    sample_message: str
    severity: str
    source: Optional[str] = None
    occurrence_count: int
    first_occurrence: Optional[datetime] = None
    latest_occurrence: Optional[datetime] = None
