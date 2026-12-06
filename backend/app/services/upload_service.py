"""File upload validation, safe storage, parsing, template mining, and pipeline orchestration."""

from __future__ import annotations

import hashlib
import re
import uuid
from pathlib import Path
from typing import Any, Dict

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.log_entry import LogEntry
from app.models.log_file import LogFile
from app.services.anomaly_service import run_anomaly_detection_for_file
from app.services.grouping_service import extract_templates_batch
from app.services.incident_service import create_or_update_incidents_from_file
from app.services.log_parser_service import parse_log_content

ALLOWED_EXTENSIONS = {".txt", ".log", ".csv", ".json"}


def _sanitize_filename(filename: str) -> str:
    base = Path(filename or "upload.log").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return cleaned[:180] or "upload.log"


async def process_uploaded_log_file(
    db: Session,
    user_id: int,
    upload: UploadFile,
) -> Dict[str, Any]:
    """Validate, store, parse, classify, detect anomalies, and create incidents for an uploaded log file."""
    settings = get_settings()
    original_name = _sanitize_filename(upload.filename or "")
    ext = Path(original_name).suffix.lower()

    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file extension '{ext}'. Allowed formats: TXT, LOG, CSV, JSON.",
        )

    raw_bytes = await upload.read()
    file_size = len(raw_bytes)
    if file_size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    if file_size > settings.max_upload_size_bytes:
        raise HTTPException(
            status_code=getattr(status, "HTTP_413_CONTENT_TOO_LARGE", 413),
            detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
        )

    # Reject binary files containing null bytes
    if b"\x00" in raw_bytes[:4096]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid binary file content. Only UTF-8/text log files are supported.",
        )

    try:
        content_text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        content_text = raw_bytes.decode("latin-1", errors="replace")

    if not content_text.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file contains only whitespace.",
        )

    file_hash = hashlib.sha256(raw_bytes).hexdigest()
    duplicate = (
        db.query(LogFile)
        .filter(LogFile.user_id == user_id, LogFile.file_hash == file_hash)
        .first()
    )
    if duplicate is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Duplicate file detected: '{duplicate.original_filename}' "
                f"(file ID {duplicate.id}) has identical contents."
            ),
        )

    file_format = "txt" if ext in (".txt", ".log") else ext.lstrip(".")
    parse_result = parse_log_content(content_text, file_format=file_format)

    if parse_result.parsed_count == 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "message": "No valid log records could be parsed from the uploaded file.",
                "error_count": parse_result.error_count,
                "errors": [
                    {
                        "line_number": e.line_number,
                        "reason": e.reason,
                        "raw_preview": e.raw_preview,
                    }
                    for e in parse_result.parse_errors[:10]
                ],
            },
        )

    stored_name = f"{user_id}_{uuid.uuid4().hex}_{original_name}"
    storage_path = settings.upload_dir_path / stored_name
    storage_path.write_bytes(raw_bytes)

    log_file = LogFile(
        user_id=user_id,
        original_filename=original_name,
        stored_filename=stored_name,
        storage_path=str(storage_path),
        file_format=file_format,
        file_size_bytes=file_size,
        file_hash=file_hash,
        status="PROCESSED" if parse_result.error_count == 0 else "PROCESSED_WITH_WARNINGS",
        total_lines=parse_result.total_lines,
        parsed_count=parse_result.parsed_count,
        error_count=parse_result.error_count,
        skipped_count=parse_result.skipped_count,
        parse_errors_summary={
            "error_count": parse_result.error_count,
            "skipped_count": parse_result.skipped_count,
            "sample_errors": [
                {
                    "line_number": e.line_number,
                    "reason": e.reason,
                    "raw_preview": e.raw_preview,
                }
                for e in parse_result.parse_errors[:25]
            ],
        },
    )
    db.add(log_file)
    db.flush()

    templates = extract_templates_batch([rec.message for rec in parse_result.records])
    entry_models = []
    for rec, (tpl, tpl_hash) in zip(parse_result.records, templates):
        entry_models.append(
            LogEntry(
                log_file_id=log_file.id,
                user_id=user_id,
                line_number=rec.line_number,
                timestamp=rec.timestamp,
                severity=rec.severity,
                classification_method=rec.classification_method,
                source=rec.source,
                component=rec.component,
                error_code=rec.error_code,
                message=rec.message,
                normalized_template=tpl,
                template_hash=tpl_hash,
                raw_line=rec.raw_line,
            )
        )

    db.add_all(entry_models)
    db.commit()
    db.refresh(log_file)

    anomaly_run = run_anomaly_detection_for_file(
        db=db,
        user_id=user_id,
        log_file=log_file,
        replace_existing=False,
    )
    anomalies = anomaly_run.get("anomalies", [])
    incidents = create_or_update_incidents_from_file(
        db=db,
        user_id=user_id,
        log_file_id=log_file.id,
        anomalies=anomalies,
    )

    return {
        "file": log_file,
        "anomalies_detected": len(anomalies),
        "incidents_created_or_updated": len(incidents),
        "ml_status": anomaly_run["status"],
        "message": (
            f"Parsed {log_file.parsed_count} log entries "
            f"(skipped={log_file.skipped_count}, parse_errors={log_file.error_count}). "
            f"Detected {len(anomalies)} anomaly window(s) and updated {len(incidents)} incident(s)."
        ),
    }
