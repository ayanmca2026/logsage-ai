"""Train the Isolation Forest anomaly detection model on the downloaded LogHub dataset."""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ml.scripts.download_dataset import DATASET_INFO_PATH, download_bgl_dataset
from ml.src.model_trainer import train_isolation_forest_pipeline


def main() -> None:
    raw_path = download_bgl_dataset()
    dataset_name = "LogHub BGL_2k"
    is_synthetic = False
    if DATASET_INFO_PATH.exists():
        info = json.loads(DATASET_INFO_PATH.read_text(encoding="utf-8"))
        dataset_name = info.get("dataset_name", dataset_name)
        is_synthetic = bool(info.get("is_synthetic", False))
        raw_path = Path(info.get("file_path", raw_path))

    model_dir = REPO_ROOT / "ml" / "models"
    processed_dir = REPO_ROOT / "ml" / "data" / "processed"

    metadata = train_isolation_forest_pipeline(
        raw_log_path=raw_path,
        model_output_dir=model_dir,
        processed_output_dir=processed_dir,
        dataset_name=dataset_name,
        is_synthetic=is_synthetic,
    )

    ev = metadata["evaluation"]
    print("=== Isolation Forest Training Complete ===")
    print(f"Dataset        : {metadata['dataset']} (synthetic={metadata['is_synthetic']})")
    print(f"Total windows  : {metadata['total_windows']} (train={metadata['train_windows']}, test={metadata['test_windows']})")
    print(f"Contamination  : {metadata['contamination']}")
    print(f"Precision      : {ev['precision']}")
    print(f"Recall         : {ev['recall']}")
    print(f"F1-score       : {ev['f1_score']}")
    print(f"ROC-AUC        : {ev['roc_auc']}")
    print(f"Confusion Mat  : {ev['confusion_matrix']}")
    print(f"Artifacts saved: {model_dir}")


if __name__ == "__main__":
    main()
