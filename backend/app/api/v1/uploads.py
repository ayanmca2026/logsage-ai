"""Log upload management API endpoints."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.log_file import LogFile
from app.models.user import User
from app.schemas.log import LogFileListResponse, LogFileResponse, UploadResponse
from app.services.upload_service import process_uploaded_log_file

router = APIRouter(prefix="/uploads", tags=["Uploads"])


@router.post("", response_model=UploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_log_file(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> UploadResponse:
    result = await process_uploaded_log_file(db=db, user_id=current_user.id, upload=file)
    return UploadResponse(
        file=LogFileResponse.model_validate(result["file"]),
        anomalies_detected=result["anomalies_detected"],
        incidents_created_or_updated=result["incidents_created_or_updated"],
        ml_status=result["ml_status"],
        message=result["message"],
    )


@router.get("", response_model=LogFileListResponse)
def list_uploaded_files(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LogFileListResponse:
    files = (
        db.query(LogFile)
        .filter(LogFile.user_id == current_user.id)
        .order_by(LogFile.created_at.desc())
        .all()
    )
    return LogFileListResponse(
        items=[LogFileResponse.model_validate(f) for f in files],
        total=len(files),
    )


@router.get("/{file_id}", response_model=LogFileResponse)
def get_uploaded_file(
    file_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LogFileResponse:
    log_file = (
        db.query(LogFile)
        .filter(LogFile.id == file_id, LogFile.user_id == current_user.id)
        .first()
    )
    if log_file is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Log file not found.")
    return LogFileResponse.model_validate(log_file)


@router.delete("/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_uploaded_file(
    file_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    log_file = (
        db.query(LogFile)
        .filter(LogFile.id == file_id, LogFile.user_id == current_user.id)
        .first()
    )
    if log_file is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Log file not found.")

    stored = Path(log_file.storage_path)
    if stored.exists() and stored.is_file():
        stored.unlink(missing_ok=True)

    db.delete(log_file)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
