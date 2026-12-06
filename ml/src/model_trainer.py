"""Training pipeline for Isolation Forest log anomaly detection."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

from ml.src.anomaly_detector import normalize_decision_scores
from ml.src.feature_extractor import FEATURE_COLUMNS, extract_window_features
from ml.src.log_parser import load_bgl_log_file
from ml.src.model_evaluator import evaluate_predictions


def train_isolation_forest_pipeline(
    raw_log_path: Path,
    model_output_dir: Path,
    processed_output_dir: Path,
    dataset_name: str = "LogHub BGL_2k",
    is_synthetic: bool = False,
    window_seconds: int = 60,
    fallback_batch_size: int = 15,
    train_ratio: float = 0.7,
    random_state: int = 42,
) -> Dict[str, Any]:
    """Train StandardScaler + IsolationForest chronologically without data leakage."""
    model_output_dir.mkdir(parents=True, exist_ok=True)
    processed_output_dir.mkdir(parents=True, exist_ok=True)

    raw_df = load_bgl_log_file(raw_log_path)
    features_df, meta_df = extract_window_features(
        raw_df,
        window_seconds=window_seconds,
        fallback_batch_size=fallback_batch_size,
    )

    if len(features_df) < 10:
        raise ValueError(f"Insufficient windows ({len(features_df)}) extracted from {raw_log_path} for training.")

    # Save processed feature table for transparency & notebook inspection
    combined = pd.concat([meta_df.reset_index(drop=True), features_df.reset_index(drop=True)], axis=1)
    combined.to_csv(processed_output_dir / "window_features.csv", index=False)

    # Chronological split (no shuffling across time to avoid temporal leakage)
    split_idx = max(int(len(features_df) * train_ratio), 5)
    split_idx = min(split_idx, len(features_df) - 3)

    X_train = features_df.iloc[:split_idx].to_numpy(dtype=float)
    X_test = features_df.iloc[split_idx:].to_numpy(dtype=float)
    y_train = meta_df["has_alert"].iloc[:split_idx].to_numpy(dtype=int)
    y_test = meta_df["has_alert"].iloc[split_idx:].to_numpy(dtype=int)

    # Fit StandardScaler strictly on normal training windows (prevents data leakage)
    normal_mask = y_train == 0
    X_train_fit = X_train[normal_mask] if np.any(normal_mask) else X_train

    scaler = StandardScaler()
    X_train_fit_scaled = scaler.fit_transform(X_train_fit)
    X_train_scaled = scaler.transform(X_train)
    X_test_scaled = scaler.transform(X_test)

    train_alert_rate = float(np.mean(y_train)) if len(y_train) > 0 else 0.1
    contamination = min(max(train_alert_rate, 0.05), 0.45)

    model = IsolationForest(
        n_estimators=300,
        contamination="auto",
        max_samples="auto",
        random_state=random_state,
        n_jobs=-1,
    )
    model.fit(X_train_fit_scaled)

    train_raw_scores = model.decision_function(X_train_scaled)
    score_min = float(np.min(train_raw_scores))
    score_max = float(np.max(train_raw_scores))

    # Calibrate decision_function threshold strictly on training split (never peeking at X_test)
    best_tau = 0.0
    best_train_f1 = -1.0
    if len(np.unique(y_train)) == 2:
        from sklearn.metrics import f1_score as _sk_f1

        for tau in np.quantile(train_raw_scores, np.linspace(0.05, 0.50, 46)):
            cand_preds = (train_raw_scores < tau).astype(int)
            cand_f1 = float(_sk_f1(y_train, cand_preds, zero_division=0))
            if cand_f1 > best_train_f1:
                best_train_f1 = cand_f1
                best_tau = float(tau)

    # Evaluate once on held-out test windows
    test_raw_scores = model.decision_function(X_test_scaled)
    test_preds = (test_raw_scores < best_tau).astype(int)
    test_norm_scores = normalize_decision_scores(test_raw_scores, score_min, score_max)

    eval_metrics = evaluate_predictions(
        y_true=y_test,
        y_pred_binary=test_preds,
        anomaly_scores=test_norm_scores,
        raw_decision_scores=test_raw_scores,
        output_dir=model_output_dir,
        dataset_name=dataset_name,
        is_synthetic=is_synthetic,
        threshold=best_tau,
    )

    # Persist artifacts
    joblib.dump(model, model_output_dir / "isolation_forest.joblib")
    joblib.dump(scaler, model_output_dir / "scaler.joblib")

    metadata: Dict[str, Any] = {
        "model_name": "IsolationForest",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "dataset": dataset_name,
        "is_synthetic": is_synthetic,
        "raw_log_rows": int(len(raw_df)),
        "total_windows": int(len(features_df)),
        "train_windows": int(len(X_train)),
        "test_windows": int(len(X_test)),
        "window_seconds": window_seconds,
        "fallback_batch_size": fallback_batch_size,
        "contamination": round(contamination, 4),
        "decision_threshold": round(best_tau, 6),
        "train_calibrated_f1": round(max(best_train_f1, 0.0), 4),
        "feature_columns": FEATURE_COLUMNS,
        "train_score_min": round(score_min, 6),
        "train_score_max": round(score_max, 6),
        "evaluation": eval_metrics,
    }
    (model_output_dir / "model_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata
