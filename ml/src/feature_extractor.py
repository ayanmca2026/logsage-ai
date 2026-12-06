"""Feature engineering shared identically between ML training and FastAPI inference."""

from __future__ import annotations

from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

from ml.src.preprocessing import assign_windows, clean_log_dataframe

FEATURE_COLUMNS: List[str] = [
    "error_count",
    "warning_count",
    "critical_count",
    "total_log_volume",
    "avg_message_length",
    "repeated_message_freq",
    "unique_message_count",
    "avg_time_interval_sec",
    "error_to_total_ratio",
    "max_template_frequency",
]


def extract_window_features(
    raw_df: pd.DataFrame,
    window_seconds: int = 60,
    fallback_batch_size: int = 20,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Compute window-level numerical feature vectors from a log DataFrame.

    Returns:
        features_df: DataFrame with FEATURE_COLUMNS
        meta_df: DataFrame with window metadata (window_id, window_start, window_end,
                 has_alert, dominant_entry_idx, entry_indices, summary_context)
    """
    cleaned, _ = clean_log_dataframe(raw_df)
    if cleaned.empty:
        return pd.DataFrame(columns=FEATURE_COLUMNS), pd.DataFrame()

    windowed = assign_windows(
        cleaned,
        window_seconds=window_seconds,
        fallback_batch_size=fallback_batch_size,
    )

    feature_rows: List[Dict[str, float]] = []
    meta_rows: List[Dict[str, object]] = []

    for window_id, grp in windowed.groupby("window_id", sort=True):
        total_vol = int(len(grp))
        sev_counts = grp["severity"].value_counts()
        err_cnt = int(sev_counts.get("ERROR", 0))
        warn_cnt = int(sev_counts.get("WARNING", 0))
        crit_cnt = int(sev_counts.get("CRITICAL", 0))

        avg_msg_len = float(grp["message_length"].mean()) if total_vol > 0 else 0.0
        tpl_counts = grp["template_hash"].value_counts()
        max_tpl_count = int(tpl_counts.iloc[0]) if not tpl_counts.empty else 1
        unique_msg_cnt = int(grp["template_hash"].nunique())
        repeated_msg_freq = float(max_tpl_count / total_vol) if total_vol > 0 else 0.0
        error_ratio = float((err_cnt + crit_cnt) / total_vol) if total_vol > 0 else 0.0

        ts_series = grp["effective_timestamp"].dropna()
        if len(ts_series) >= 2:
            diffs = ts_series.sort_values().diff().dropna().dt.total_seconds()
            avg_interval = float(diffs.mean()) if not diffs.empty else 0.0
            window_start = ts_series.min().to_pydatetime()
            window_end = ts_series.max().to_pydatetime()
        else:
            avg_interval = 0.0
            window_start = ts_series.iloc[0].to_pydatetime() if len(ts_series) == 1 else None
            window_end = window_start

        feature_rows.append(
            {
                "error_count": float(err_cnt),
                "warning_count": float(warn_cnt),
                "critical_count": float(crit_cnt),
                "total_log_volume": float(total_vol),
                "avg_message_length": float(avg_msg_len),
                "repeated_message_freq": float(repeated_msg_freq),
                "unique_message_count": float(unique_msg_cnt),
                "avg_time_interval_sec": float(max(avg_interval, 0.0)),
                "error_to_total_ratio": float(error_ratio),
                "max_template_frequency": float(max_tpl_count),
            }
        )

        # Pick representative entry (prefer CRITICAL -> ERROR -> WARNING -> first entry)
        sev_priority = {"CRITICAL": 0, "ERROR": 1, "WARNING": 2, "INFO": 3, "DEBUG": 4, "UNKNOWN": 5}
        ranked_grp = grp.assign(_prio=grp["severity"].map(lambda s: sev_priority.get(s, 5))).sort_values("_prio")
        rep_row = ranked_grp.iloc[0]

        has_alert = int(grp["is_alert"].max()) if "is_alert" in grp.columns else 0
        meta_rows.append(
            {
                "window_id": int(window_id),
                "window_start": window_start,
                "window_end": window_end,
                "has_alert": has_alert,
                "representative_line_number": int(rep_row["line_number"]) if "line_number" in rep_row else None,
                "representative_entry_id": int(rep_row["id"]) if "id" in rep_row and pd.notna(rep_row["id"]) else None,
                "representative_message": str(rep_row["message"])[:300],
                "representative_severity": str(rep_row["severity"]),
            }
        )

    features_df = pd.DataFrame(feature_rows, columns=FEATURE_COLUMNS).replace([np.inf, -np.inf], 0.0).fillna(0.0)
    meta_df = pd.DataFrame(meta_rows)
    return features_df, meta_df
