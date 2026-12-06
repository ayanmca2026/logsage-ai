"""Model evaluation utilities for Isolation Forest on labeled LogHub windows."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)


def evaluate_predictions(
    y_true: np.ndarray,
    y_pred_binary: np.ndarray,
    anomaly_scores: np.ndarray,
    raw_decision_scores: np.ndarray,
    output_dir: Path,
    dataset_name: str,
    is_synthetic: bool,
    threshold: float = 0.0,
) -> Dict[str, Any]:
    """Compute real evaluation metrics and save evaluation report + diagnostic plot."""
    output_dir.mkdir(parents=True, exist_ok=True)

    precision = float(precision_score(y_true, y_pred_binary, zero_division=0))
    recall = float(recall_score(y_true, y_pred_binary, zero_division=0))
    f1 = float(f1_score(y_true, y_pred_binary, zero_division=0))
    cm = confusion_matrix(y_true, y_pred_binary, labels=[0, 1])
    tn, fp, fn, tp = (int(cm[0, 0]), int(cm[0, 1]), int(cm[1, 0]), int(cm[1, 1]))

    roc_auc: float | None = None
    if len(np.unique(y_true)) == 2:
        roc_auc = float(roc_auc_score(y_true, anomaly_scores))

    report_text = classification_report(
        y_true,
        y_pred_binary,
        labels=[0, 1],
        target_names=["normal", "anomaly"],
        zero_division=0,
    )

    metrics: Dict[str, Any] = {
        "dataset": dataset_name,
        "is_synthetic": is_synthetic,
        "test_windows": int(len(y_true)),
        "test_positive_windows": int(np.sum(y_true == 1)),
        "test_negative_windows": int(np.sum(y_true == 0)),
        "decision_threshold": round(threshold, 6),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1_score": round(f1, 4),
        "roc_auc": round(roc_auc, 4) if roc_auc is not None else None,
        "confusion_matrix": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
        "classification_report": report_text,
        "score_semantics": (
            f"IsolationForest decision_function returns signed scores where values below threshold ({threshold:.4f}) "
            "indicate anomalies and values above indicate normal behavior. "
            "Normalized anomaly_score maps this to [0.0, 1.0] where higher values represent higher anomaly severity."
        ),
    }

    report_path = output_dir / "evaluation_report.json"
    report_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    # Save diagnostic figure (confusion matrix + decision score histogram)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    im = axes[0].imshow(cm, cmap="Blues")
    axes[0].set_title("Confusion Matrix (Test Windows)")
    axes[0].set_xticks([0, 1])
    axes[0].set_yticks([0, 1])
    axes[0].set_xticklabels(["Normal", "Anomaly"])
    axes[0].set_yticklabels(["Normal", "Anomaly"])
    axes[0].set_xlabel("Predicted")
    axes[0].set_ylabel("Actual")
    for i in range(2):
        for j in range(2):
            axes[0].text(j, i, str(cm[i, j]), ha="center", va="center", color="black")
    fig.colorbar(im, ax=axes[0], fraction=0.046, pad=0.04)

    normal_scores = raw_decision_scores[y_true == 0]
    anomaly_raw = raw_decision_scores[y_true == 1]
    if len(normal_scores) > 0:
        axes[1].hist(normal_scores, bins=15, alpha=0.65, label="Normal", color="#3b82f6")
    if len(anomaly_raw) > 0:
        axes[1].hist(anomaly_raw, bins=15, alpha=0.65, label="Alert/Anomaly", color="#ef4444")
    axes[1].axvline(threshold, color="#111827", linestyle="--", linewidth=1.2, label=f"Threshold ({threshold:.3f})")
    axes[1].set_title("Isolation Forest Decision Score Distribution")
    axes[1].set_xlabel("decision_function score (<0 = anomaly)")
    axes[1].set_ylabel("Window count")
    axes[1].legend()

    plt.tight_layout()
    fig.savefig(output_dir / "evaluation_plot.png", dpi=140)
    plt.close(fig)

    return metrics
