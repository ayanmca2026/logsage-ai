"""Machine learning Isolation Forest loading, scoring semantics, and API tests."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from ml.src.anomaly_detector import load_artifacts, normalize_decision_scores
from ml.src.feature_extractor import FEATURE_COLUMNS, extract_window_features
from ml.src.predict import predict_log_anomalies
from tests.conftest import REPO_ROOT, register_and_login


def test_saved_ml_artifacts_load_and_match_feature_columns():
    model_path = REPO_ROOT / "ml" / "models" / "isolation_forest.joblib"
    scaler_path = REPO_ROOT / "ml" / "models" / "scaler.joblib"
    meta_path = REPO_ROOT / "ml" / "models" / "model_metadata.json"

    loaded = load_artifacts(model_path, scaler_path, meta_path)
    assert loaded.metadata["feature_columns"] == FEATURE_COLUMNS
    assert loaded.scaler.n_features_in_ == len(FEATURE_COLUMNS)


def test_normalize_decision_scores_semantics():
    # Lower raw decision scores indicate higher anomaly risk -> higher normalized score
    raw = np.array([-0.20, 0.0, 0.15])
    norm = normalize_decision_scores(raw, train_score_min=-0.25, train_score_max=0.17)
    assert np.all(norm >= 0.0) and np.all(norm <= 1.0)
    assert norm[0] > norm[1] > norm[2]


def test_predict_log_anomalies_and_missing_model_degraded_mode(client, tmp_path, monkeypatch):
    model_path = REPO_ROOT / "ml" / "models" / "isolation_forest.joblib"
    scaler_path = REPO_ROOT / "ml" / "models" / "scaler.joblib"
    meta_path = REPO_ROOT / "ml" / "models" / "model_metadata.json"

    rows = [
        {
            "id": i,
            "line_number": i,
            "timestamp": f"2026-11-26T10:0{i // 10}:{i % 60:02d}Z",
            "severity": "CRITICAL" if i >= 12 else "INFO",
            "message": "Out of memory kernel panic" if i >= 12 else "Health check ok",
            "malformed": False,
        }
        for i in range(1, 20)
    ]
    df = pd.DataFrame(rows)
    feats, _ = extract_window_features(df, window_seconds=60, fallback_batch_size=15)
    assert list(feats.columns) == FEATURE_COLUMNS

    pred = predict_log_anomalies(df, model_path, scaler_path, meta_path)
    assert pred["windows_evaluated"] >= 1
    assert pred["model_name"] == "IsolationForest"

    # API upload + explicit re-detection
    auth = register_and_login(client, email="mltester@example.com")
    log_lines = "\n".join(
        f"2026-11-26 10:0{i // 10}:{i % 60:02d} {'CRITICAL' if i >= 8 else 'INFO'} svc: "
        f"{'Out of memory killer invoked' if i >= 8 else 'Heartbeat ok'}"
        for i in range(1, 16)
    ).encode("utf-8")

    up_resp = client.post(
        "/api/v1/uploads",
        headers=auth["headers"],
        files={"file": ("ml_test.log", log_lines, "text/plain")},
    )
    assert up_resp.status_code == 201
    file_id = up_resp.json()["file"]["id"]

    detect_resp = client.post(f"/api/v1/anomalies/detect/{file_id}", headers=auth["headers"])
    assert detect_resp.status_code == 200
    d_body = detect_resp.json()
    assert d_body["model_available"] is True
    assert d_body["windows_evaluated"] >= 1

    list_resp = client.get("/api/v1/anomalies", headers=auth["headers"])
    assert list_resp.status_code == 200
    assert "items" in list_resp.json()

    # Missing model path produces safe degraded response rather than 500 crash
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "ML_MODEL_PATH", str(tmp_path / "missing_model.joblib"))
    degraded_resp = client.post(f"/api/v1/anomalies/detect/{file_id}", headers=auth["headers"])
    assert degraded_resp.status_code == 200
    assert degraded_resp.json()["model_available"] is False
    assert degraded_resp.json()["status"] == "model_not_trained"
