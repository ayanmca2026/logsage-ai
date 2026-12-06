"""Incident PDF report generation, history, and download API endpoints."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.report import Report
from app.models.user import User
from app.schemas.incident import ReportListResponse, ReportResponse
from app.services.report_service import generate_incident_pdf_report

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("", response_model=ReportListResponse)
def list_reports(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReportListResponse:
    reports = (
        db.query(Report)
        .filter(Report.user_id == current_user.id)
        .order_by(Report.generated_at.desc())
        .all()
    )
    return ReportListResponse(
        items=[ReportResponse.model_validate(r) for r in reports],
        total=len(reports),
    )


@router.get("/{incident_id}", response_model=ReportResponse)
def get_or_generate_incident_report(
    incident_id: int,
    regenerate: bool = Query(default=True),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReportResponse:
    if not regenerate:
        existing = (
            db.query(Report)
            .filter(Report.incident_id == incident_id, Report.user_id == current_user.id)
            .order_by(Report.generated_at.desc())
            .first()
        )
        if existing is not None and Path(existing.file_path).exists():
            return ReportResponse.model_validate(existing)

    report = generate_incident_pdf_report(db=db, user_id=current_user.id, incident_id=incident_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    return ReportResponse.model_validate(report)


@router.get("/{incident_id}/download")
def download_incident_report(
    incident_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FileResponse:
    report = generate_incident_pdf_report(db=db, user_id=current_user.id, incident_id=incident_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")

    pdf_path = Path(report.file_path)
    if not pdf_path.exists():
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Generated PDF file could not be located on disk.",
        )

    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=f"logsage_incident_{incident_id}_report.pdf",
    )
