"""Log explorer and error-grouping API endpoints."""

from __future__ import annotations

import math
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.log_entry import LogEntry
from app.models.user import User
from app.schemas.log import ErrorGroupResponse, LogEntryResponse, PaginatedLogsResponse
from app.services.grouping_service import group_error_entries

router = APIRouter(prefix="/logs", tags=["Logs"])


@router.get("", response_model=PaginatedLogsResponse)
def list_logs(
    file_id: Optional[int] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    source: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PaginatedLogsResponse:
    query = db.query(LogEntry).filter(LogEntry.user_id == current_user.id)

    if file_id is not None:
        query = query.filter(LogEntry.log_file_id == file_id)
    if severity:
        query = query.filter(LogEntry.severity == severity.strip().upper())
    if source:
        query = query.filter(LogEntry.source.ilike(f"%{source.strip()}%"))
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                LogEntry.message.ilike(term),
                LogEntry.source.ilike(term),
                LogEntry.error_code.ilike(term),
            )
        )
    if start_date is not None:
        query = query.filter(LogEntry.timestamp >= start_date)
    if end_date is not None:
        query = query.filter(LogEntry.timestamp <= end_date)

    total = query.count()
    total_pages = max(math.ceil(total / page_size), 1)
    offset = (page - 1) * page_size

    rows = (
        query.order_by(LogEntry.id.desc())
        .offset(offset)
        .limit(page_size)
        .all()
    )

    return PaginatedLogsResponse(
        items=[LogEntryResponse.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/groups", response_model=List[ErrorGroupResponse])
def list_error_groups(
    file_id: Optional[int] = Query(default=None),
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[ErrorGroupResponse]:
    query = db.query(LogEntry).filter(
        LogEntry.user_id == current_user.id,
        LogEntry.severity.in_(["CRITICAL", "ERROR", "WARNING"]),
    )
    if file_id is not None:
        query = query.filter(LogEntry.log_file_id == file_id)

    entries = query.order_by(LogEntry.id.desc()).limit(2000).all()
    grouped = group_error_entries(entries, limit=limit)
    return [ErrorGroupResponse(**g) for g in grouped]


@router.get("/{log_id}", response_model=LogEntryResponse)
def get_log_entry(
    log_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LogEntryResponse:
    entry = (
        db.query(LogEntry)
        .filter(LogEntry.id == log_id, LogEntry.user_id == current_user.id)
        .first()
    )
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Log entry not found.")
    return LogEntryResponse.model_validate(entry)
