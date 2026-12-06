"""Backend anomaly detection service integrating the trained Isolation Forest pipeline."""

from __future__ import annotations

import logging
import sys
from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

import pandas as pd
from sqlalchemy.orm import Session

from app.core.config import REPO_ROOT, get_settings
from app.models.anomaly import Anomaly
from app.models.log_entry import LogEntry
from app.models.log_file import LogFile

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ml.src.anomaly_detector import ModelNotTrainedError
from ml.src.predict import predict_log_anomalies

logger = logging.getLogger(__name__)


def get_ml_model_status() -> Tuple[bool, str]:
    """Return whether trained Isolation Forest artifacts exist and a human-readable status."""
    settings = get_settings()
    if settings.ml_model_path.exists() and settings.ml_scaler_path.exists():
        return True, "Isolation Forest model loaded and ready"
    return (
        False,
        "ML model not trained yet. Run `python ml/scripts/train.py` to train the Isolation Forest model.",
    )


def run_anomaly_detection_for_file(
    db: Session,
    user_id: int,
    log_file: LogFile,
    replace_existing: bool = True,
) -> Dict[str, Any]:
    """Run Isolation Forest predictions on a user's LogFile and persist Anomaly records."""
    settings = get_settings()
    entries = (
        db.query(LogEntry)
        .filter(LogEntry.log_file_id == log_file.id, LogEntry.user_id == user_id)
        .order_by(LogEntry.line_number.asc())
        .all()
    )

    if not entries:
        return {
            "log_file_id": log_file.id,
            "model_available": get_ml_model_status()[0],
            "model_name": "IsolationForest",
            "status": "no_entries",
            "message": "No parsed log entries available for anomaly detection.",
            "windows_evaluated": 0,
            "anomalies_detected": 0,
            "anomalies": [],
        }

    records_df = pd.DataFrame(
        [
            {
                "id": e.id,
                "line_number": e.line_number,
                "timestamp": e.timestamp or e.created_at,
                "severity": e.severity,
                "message": e.message,
                "malformed": False,
            }
            for e in entries
        ]
    )

    try:
        prediction = predict_log_anomalies(
            records_df=records_df,
            model_path=settings.ml_model_path,
            scaler_path=settings.ml_scaler_path,
            metadata_path=settings.ml_metadata_path,
        )
    except ModelNotTrainedError as exc:
        logger.warning("Anomaly detection skipped in degraded mode: %s", exc)
        return {
            "log_file_id": log_file.id,
            "model_available": False,
            "model_name": "IsolationForest",
            "status": "model_not_trained",
            "message": str(exc),
            "windows_evaluated": 0,
            "anomalies_detected": 0,
            "anomalies": [],
        }

    if replace_existing:
        db.query(Anomaly).filter(
            Anomaly.log_file_id == log_file.id,
            Anomaly.user_id == user_id,
        ).delete(synchronize_session=False)

    created_anomalies: List[Anomaly] = []
    now = datetime.now(timezone.utc)
    for item in prediction["anomalies"]:
        raw_entry_id = item.get("log_entry_id")
        anomaly = Anomaly(
            user_id=user_id,
            log_file_id=log_file.id,
            log_entry_id=int(raw_entry_id) if raw_entry_id is not None else None,
            window_start=item.get("window_start"),
            window_end=item.get("window_end"),
            is_anomaly=True,
            anomaly_score=float(item["anomaly_score"]),
            raw_decision_score=float(item["raw_decision_score"]) if item.get("raw_decision_score") is not None else None,
            severity=str(item["severity"]),
            model_name=item.get("model_name", "IsolationForest"),
            contributing_features=item.get("contributing_features"),
            summary=item.get("summary"),
            detected_at=now,
        )
        db.add(anomaly)
        created_anomalies.append(anomaly)

    db.commit()
    for anom in created_anomalies:
        db.refresh(anom)

    return {
        "log_file_id": log_file.id,
        "model_available": True,
        "model_name": prediction["model_name"],
        "status": "completed",
        "message": f"Evaluated {prediction['windows_evaluated']} window(s); detected {len(created_anomalies)} anomaly window(s).",
        "windows_evaluated": prediction["windows_evaluated"],
        "anomalies_detected": len(created_anomalies),
        "anomalies": created_anomalies,
    }
