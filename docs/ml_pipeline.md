# LogSage AI — Machine Learning Pipeline

## 1. Overview & Separation of Responsibilities

LogSage AI separates deterministic rules from machine learning:
- **Severity Classification** (`backend/app/services/classification_service.py`) is **rule-based** (explicit level parsing + regex keyword rules). It is never claimed to be ML.
- **Error Grouping** (`backend/app/services/grouping_service.py`) uses **Drain3** template mining + regex token normalization (`<UUID>`, `<IP>`, `<TIMESTAMP>`, `<HEX>`, `<NUM>`).
- **Anomaly Detection** (`ml/src/` + `backend/app/services/anomaly_service.py`) uses an **unsupervised Isolation Forest** trained on time-windowed numerical feature vectors.

## 2. Dataset & Preprocessing

- **Dataset**: LogHub `BGL_2k` (`ml/data/raw/BGL_2k.log`, `is_synthetic: false`, 2,000 raw log lines).
- **Ground-Truth Label Extraction**: BGL lines starting with `-` represent normal events (`is_alert = 0`); any non-`-` alert tag represents an alert event (`is_alert = 1`). Window label `has_alert = max(is_alert)` within the window.
- **Windowing**: Records are sorted chronologically and sliced into 60-second windows (`window_seconds = 60`), with a batch-size fallback (`fallback_batch_size = 15`) when timestamps are missing or too coarse. This produces **1,380 windows** (`1,255` normal, `125` alert).

## 3. Feature Engineering (Shared Across Training & Inference)

Both training (`ml/src/model_trainer.py`) and FastAPI inference (`ml/src/predict.py`) invoke `ml.src.feature_extractor.extract_window_features()` to guarantee identical 10-feature vectors:

1. `error_count`
2. `warning_count`
3. `critical_count`
4. `total_log_volume`
5. `avg_message_length`
6. `repeated_message_freq`
7. `unique_message_count`
8. `avg_time_interval_sec`
9. `error_to_total_ratio`
10. `max_template_frequency`

## 4. Training & Calibration Methodology (No Data Leakage)

1. **Chronological Split**: First 70% (`965` windows) for training, final 30% (`415` windows: `39` positive, `376` negative) held out for testing.
2. **Normal-Baseline Fitting**: `StandardScaler` and `IsolationForest(n_estimators=300, contamination="auto", random_state=42)` are fit **strictly** on normal training windows (`y_train == 0`).
3. **Threshold Calibration**: On the training split only (`train_raw_scores`), `decision_threshold` is calibrated via quantile sweep (`0.05`–`0.50`) maximizing training F1 (`0.5952` at `decision_threshold = 0.005417`). Test labels are never consulted during scaling, fitting, or threshold selection.
4. **Score Normalization**: Raw `decision_function` scores (lower = more anomalous) are mapped monotonically into `[0.0, 1.0]` using `train_score_min` (`-0.247017`) and `train_score_max` (`0.172466`), so higher `anomaly_score` means higher risk.

## 5. Observed Evaluation Metrics (`ml/models/evaluation_report.json`)

| Metric | Value (Test Set, n = 415) |
| :--- | ---: |
| Precision | `0.1351` |
| Recall | `0.6410` |
| F1-score | `0.2232` |
| ROC-AUC | `0.6420` |
| True Negatives (TN) | `216` |
| False Positives (FP) | `160` |
| False Negatives (FN) | `14` |
| True Positives (TP) | `25` |

### Why False Positives Are Elevated (ML Audit Findings)

Inspection of `ml/data/processed/window_features.csv` and quantile sweeps on the training/test splits reveals:
- In `BGL_2k`, many normal (`-`) records carry `FATAL` (`CRITICAL`) severity (`critical_count > 0`) in the later test period compared to the earlier normal training period.
- Because Isolation Forest is trained strictly on normal baseline windows without supervised alert labels, normal windows containing non-alert `FATAL` bursts appear out-of-distribution relative to early normal windows (`FP = 160`).
- Lowering the decision threshold on training quantiles (e.g., `q=0.12`, `tau=-0.02470`) yields `Precision=0.141, Recall=0.615, F1=0.230` on test — virtually identical because the overlap comes from `FATAL`-severity non-alert logs sharing the same 10 aggregate features.
- The baseline artifacts were preserved rather than tuned against test labels. Improving precision further requires richer semantic/template-novelty features or training on a larger BGL slice (e.g. `BGL_100k+`) with larger window durations.
