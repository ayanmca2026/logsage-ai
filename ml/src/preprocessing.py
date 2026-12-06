"""Data cleaning, template normalization, and time-window slicing for ML training & inference."""

from __future__ import annotations

import hashlib
import re
from typing import Tuple

import pandas as pd

_UUID_RE = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
_IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?\b")
_HEX_RE = re.compile(r"\b0x[0-9a-fA-F]+\b")
_NUM_RE = re.compile(r"\b\d+(?:\.\d+)?\b")


def normalize_message(message: str) -> str:
    text = (message or "").strip()
    text = _UUID_RE.sub("<UUID>", text)
    text = _IP_RE.sub("<IP>", text)
    text = _HEX_RE.sub("<HEX>", text)
    text = _NUM_RE.sub("<NUM>", text)
    return re.sub(r"\s+", " ", text)


def compute_template_hash(template: str) -> str:
    return hashlib.sha256(template.encode("utf-8")).hexdigest()[:16]


def clean_log_dataframe(df: pd.DataFrame) -> Tuple[pd.DataFrame, int]:
    """Clean missing/malformed rows and add normalized template columns.

    Returns (cleaned_df, dropped_count).
    """
    if df.empty:
        return df.copy(), 0

    initial_len = len(df)
    cleaned = df.copy()
    if "malformed" in cleaned.columns:
        cleaned = cleaned[~cleaned["malformed"].fillna(False)]
    cleaned = cleaned[cleaned["message"].notna() & (cleaned["message"].astype(str).str.strip() != "")]

    if "timestamp" in cleaned.columns:
        cleaned["timestamp"] = pd.to_datetime(cleaned["timestamp"], utc=True, errors="coerce")

    cleaned["severity"] = cleaned["severity"].fillna("UNKNOWN").astype(str).str.upper()
    cleaned["message"] = cleaned["message"].astype(str)
    cleaned["message_length"] = cleaned["message"].str.len()
    cleaned["normalized_template"] = cleaned["message"].map(normalize_message)
    cleaned["template_hash"] = cleaned["normalized_template"].map(compute_template_hash)

    if "timestamp" in cleaned.columns and cleaned["timestamp"].notna().any():
        cleaned = cleaned.sort_values("timestamp", kind="mergesort")

    cleaned = cleaned.reset_index(drop=True)
    dropped_count = initial_len - len(cleaned)
    return cleaned, dropped_count


def assign_windows(df: pd.DataFrame, window_seconds: int = 60, fallback_batch_size: int = 20) -> pd.DataFrame:
    """Assign each log record to a deterministic time window (or batch window if timestamps are absent)."""
    if df.empty:
        return df.copy()

    windowed = df.copy()
    has_valid_ts = "timestamp" in windowed.columns and windowed["timestamp"].notna().sum() >= 2

    if has_valid_ts:
        valid_mask = windowed["timestamp"].notna()
        # Fill missing timestamps via forward/backward fill so rows remain ordered
        filled_ts = windowed["timestamp"].ffill().bfill()
        windowed["effective_timestamp"] = filled_ts
        epoch_sec = (filled_ts - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds()
        windowed["window_id"] = (epoch_sec // window_seconds).astype(int)
        # If every record falls into too few windows (< 3) despite many rows, sub-slice by batch size
        if windowed["window_id"].nunique() < 3 and len(windowed) >= fallback_batch_size * 3:
            windowed["window_id"] = windowed.index // fallback_batch_size
    else:
        windowed["effective_timestamp"] = pd.NaT
        windowed["window_id"] = windowed.index // fallback_batch_size

    return windowed
