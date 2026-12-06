"""Incident management and RAG AI explanation API endpoints."""

from __future__ import annotations

import math
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.security import enforce_rate_limit
from app.db.session import get_db
from app.models.incident import Incident
from app.models.user import User
from app.schemas.anomaly import AnomalyResponse
from app.schemas.incident import (
    IncidentDetailResponse,
    IncidentSummaryResponse,
    IncidentUpdateRequest,
    PaginatedIncidentsResponse,
    StructuredExplanation,
)
from app.schemas.log import LogEntryResponse
from app.services.incident_service import (
    explain_incident_with_rag,
    get_incident_with_details,
)

router = APIRouter(prefix="/incidents", tags=["Incidents"])


@router.get("", response_model=PaginatedIncidentsResponse)
def list_incidents(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    severity: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PaginatedIncidentsResponse:
    query = db.query(Incident).filter(Incident.user_id == current_user.id)
    if status_filter:
        query = query.filter(Incident.status == status_filter.strip().upper())
    if severity:
        query = query.filter(Incident.severity == severity.strip().upper())
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(Incident.title.ilike(term), Incident.description.ilike(term))
        )

    total = query.count()
    total_pages = max(math.ceil(total / page_size), 1)
    offset = (page - 1) * page_size

    rows = (
        query.order_by(Incident.last_occurrence.desc(), Incident.id.desc())
        .offset(offset)
        .limit(page_size)
        .all()
    )
    return PaginatedIncidentsResponse(
        items=[IncidentSummaryResponse.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/{incident_id}", response_model=IncidentDetailResponse)
def get_incident(
    incident_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> IncidentDetailResponse:
    details = get_incident_with_details(db, user_id=current_user.id, incident_id=incident_id)
    if details is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")

    inc = details["incident"]
    base = IncidentSummaryResponse.model_validate(inc).model_dump()
    return IncidentDetailResponse(
        **base,
        ai_explanation=inc.ai_explanation,
        suggested_steps=inc.suggested_steps,
        related_logs=[LogEntryResponse.model_validate(e) for e in details["related_logs"]],
        related_anomalies=[AnomalyResponse.model_validate(a) for a in details["related_anomalies"]],
    )


@router.patch("/{incident_id}", response_model=IncidentSummaryResponse)
def update_incident(
    incident_id: int,
    payload: IncidentUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> IncidentSummaryResponse:
    incident = (
        db.query(Incident)
        .filter(Incident.id == incident_id, Incident.user_id == current_user.id)
        .first()
    )
    if incident is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")

    if payload.status is not None:
        incident.status = payload.status
    if payload.severity is not None:
        incident.severity = payload.severity
    if payload.title is not None:
        incident.title = payload.title.strip()

    db.commit()
    db.refresh(incident)
    return IncidentSummaryResponse.model_validate(incident)


@router.post("/{incident_id}/explain", response_model=StructuredExplanation)
def explain_incident(
    incident_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StructuredExplanation:
    settings = get_settings()
    enforce_rate_limit(request, "incident_explain", settings.RATE_LIMIT_EXPLAIN_PER_MINUTE)

    explanation = explain_incident_with_rag(db=db, user_id=current_user.id, incident_id=incident_id)
    if explanation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    return StructuredExplanation(**explanation)
