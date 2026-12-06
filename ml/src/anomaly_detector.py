"""Isolation Forest wrapper and feature-contribution explainer."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

from ml.src.feature_extractor import FEATURE_COLUMNS


class ModelNotTrainedError(RuntimeError):
    """Raised when trained ML artifacts are missing or unreadable."""


@dataclass
class LoadedAnomalyModel:
    model: IsolationForest
    scaler: StandardScaler
    metadata: Dict[str, Any]


def load_artifacts(model_path: Path, scaler_path: Path, metadata_path: Path) -> LoadedAnomalyModel:
    if not model_path.exists() or not scaler_path.exists():
        raise ModelNotTrainedError(
            "Anomaly detection model artifacts are not trained yet. "
            "Run `python ml/scripts/train.py` to train and save the Isolation Forest model."
        )

    model = joblib.load(model_path)
    scaler = joblib.load(scaler_path)
    metadata: Dict[str, Any] = {}
    if metadata_path.exists():
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))

    return LoadedAnomalyModel(model=model, scaler=scaler, metadata=metadata)


def normalize_decision_scores(
    raw_scores: np.ndarray,
    train_score_min: float,
    train_score_max: float,
) -> np.ndarray:
    """Convert IsolationForest decision_function scores into [0, 1] anomaly risk scores.

    In scikit-learn's IsolationForest, negative decision_function values indicate
    anomalies (more negative = stronger anomaly), while positive values indicate normal points.
    We invert and scale against the training score range so 1.0 = most anomalous, 0.0 = normal.
    """
    span = max(train_score_max - train_score_min, 1e-6)
    normalized = (train_score_max - raw_scores) / span
    return np.clip(normalized, 0.0, 1.0)


def extract_contributing_features(
    row_raw: pd.Series,
    row_scaled: np.ndarray,
    top_k: int = 4,
) -> Dict[str, Any]:
    """Identify the features with the largest positive deviation from training baseline."""
    contributions: List[Dict[str, Any]] = []
    for idx, col in enumerate(FEATURE_COLUMNS):
        z_score = float(row_scaled[idx])
        contributions.append(
            {
                "feature": col,
                "value": round(float(row_raw[col]), 4),
                "z_score": round(z_score, 3),
            }
        )

    # Sort by absolute z-score descending, preferring elevated positive values
    contributions.sort(key=lambda item: abs(item["z_score"]), reverse=True)
    return {
        "top_contributors": contributions[:top_k],
        "feature_vector": {col: round(float(row_raw[col]), 4) for col in FEATURE_COLUMNS},
    }
