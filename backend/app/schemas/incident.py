"""Incident management, AI explanation, and report Pydantic schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.anomaly import AnomalyResponse
from app.schemas.log import LogEntryResponse

IncidentStatusType = Literal["OPEN", "INVESTIGATING", "RESOLVED", "CLOSED"]


class RetrievedDocSnippet(BaseModel):
    source: str
    title: str
    score: float
    excerpt: str


class StructuredExplanation(BaseModel):
    incident_summary: str
    possible_root_causes: List[str]
    supporting_log_evidence: List[str]
    retrieved_documentation: List[RetrievedDocSnippet]
    recommended_investigation_steps: List[str]
    suggested_corrective_actions: List[str]
    confidence_statement: str
    generation_mode: str  # "llm" | "rule_based_fallback"
    model_used: str


class IncidentUpdateRequest(BaseModel):
    status: Optional[IncidentStatusType] = None
    severity: Optional[Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]] = None
    title: Optional[str] = Field(default=None, min_length=3, max_length=255)


class IncidentSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    log_file_id: Optional[int] = None
    title: str
    description: str
    fingerprint: str
    severity: str
    status: str
    source: Optional[str] = None
    occurrence_count: int
    first_occurrence: datetime
    last_occurrence: datetime
    explanation_mode: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class IncidentDetailResponse(IncidentSummaryResponse):
    ai_explanation: Optional[Dict[str, Any]] = None
    suggested_steps: Optional[List[str]] = None
    related_logs: List[LogEntryResponse] = []
    related_anomalies: List[AnomalyResponse] = []


class PaginatedIncidentsResponse(BaseModel):
    items: List[IncidentSummaryResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class ReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    incident_id: int
    title: str
    file_path: str
    summary_snapshot: Optional[Dict[str, Any]] = None
    generated_at: datetime


class ReportListResponse(BaseModel):
    items: List[ReportResponse]
    total: int
