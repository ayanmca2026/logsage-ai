"""Inference module for scoring parsed log records with the trained Isolation Forest."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd

from ml.src.anomaly_detector import (
    ModelNotTrainedError,
    extract_contributing_features,
    load_artifacts,
    normalize_decision_scores,
)
from ml.src.feature_extractor import FEATURE_COLUMNS, extract_window_features


def _score_to_severity(score: float) -> str:
    if score >= 0.85:
        return "CRITICAL"
    if score >= 0.65:
        return "HIGH"
    if score >= 0.45:
        return "MEDIUM"
    return "LOW"


def predict_log_anomalies(
    records_df: pd.DataFrame,
    model_path: Path,
    scaler_path: Path,
    metadata_path: Path,
) -> Dict[str, Any]:
    """Run Isolation Forest inference over window features extracted from parsed logs."""
    loaded = load_artifacts(model_path, scaler_path, metadata_path)
    window_seconds = int(loaded.metadata.get("window_seconds", 60))
    fallback_batch_size = int(loaded.metadata.get("fallback_batch_size", 15))

    features_df, meta_df = extract_window_features(
        records_df,
        window_seconds=window_seconds,
        fallback_batch_size=fallback_batch_size,
    )
    if features_df.empty:
        return {
            "model_name": loaded.metadata.get("model_name", "IsolationForest"),
            "windows_evaluated": 0,
            "anomalies": [],
        }

    X = features_df[FEATURE_COLUMNS].to_numpy(dtype=float)
    X_scaled = loaded.scaler.transform(X)

    raw_scores = loaded.model.decision_function(X_scaled)
    threshold = float(loaded.metadata.get("decision_threshold", 0.0))
    train_min = float(loaded.metadata.get("train_score_min", -0.35))
    train_max = float(loaded.metadata.get("train_score_max", 0.25))
    norm_scores = normalize_decision_scores(raw_scores, train_min, train_max)

    results: List[Dict[str, Any]] = []
    for idx in range(len(features_df)):
        is_anom = bool(raw_scores[idx] < threshold)
        score = round(float(norm_scores[idx]), 4)
        raw_score = round(float(raw_scores[idx]), 5)
        meta_row = meta_df.iloc[idx]
        feat_row = features_df.iloc[idx]

        if is_anom:
            contributors = extract_contributing_features(feat_row, X_scaled[idx])
            raw_entry_id = meta_row["representative_entry_id"]
            entry_id = int(raw_entry_id) if pd.notna(raw_entry_id) else None
            win_start = meta_row["window_start"]
            win_end = meta_row["window_end"]
            results.append(
                {
                    "window_id": int(meta_row["window_id"]),
                    "window_start": win_start.to_pydatetime() if hasattr(win_start, "to_pydatetime") else win_start,
                    "window_end": win_end.to_pydatetime() if hasattr(win_end, "to_pydatetime") else win_end,
                    "log_entry_id": entry_id,
                    "is_anomaly": True,
                    "anomaly_score": score,
                    "raw_decision_score": raw_score,
                    "severity": _score_to_severity(score),
                    "model_name": loaded.metadata.get("model_name", "IsolationForest"),
                    "contributing_features": contributors,
                    "summary": (
                        f"Anomalous window detected (errors={int(feat_row['error_count'])}, "
                        f"critical={int(feat_row['critical_count'])}, "
                        f"volume={int(feat_row['total_log_volume'])}): "
                        f"{meta_row['representative_message'][:180]}"
                    ),
                }
            )

    return {
        "model_name": loaded.metadata.get("model_name", "IsolationForest"),
        "windows_evaluated": int(len(features_df)),
        "anomalies": results,
    }
