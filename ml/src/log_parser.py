"""LogHub BGL and generic log parsing utilities for the ML pipeline."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd

_BGL_LINE_RE = re.compile(
    r"^(?P<alert_tag>\S+)\s+(?P<epoch>\d+)\s+(?P<date>\d{4}\.\d{2}\.\d{2})\s+"
    r"(?P<node>\S+)\s+(?P<precise_ts>\d{4}-\d{2}-\d{2}-\d{2}\.\d{2}\.\d{2}\.\d+)\s+"
    r"(?P<node_repeat>\S+)\s+(?P<subsystem>\S+)\s+(?P<component>\S+)\s+"
    r"(?P<level>[A-Za-z]+)\s+(?P<message>.*)$"
)

_SEVERITY_MAP: Dict[str, str] = {
    "INFO": "INFO",
    "WARN": "WARNING",
    "WARNING": "WARNING",
    "ERROR": "ERROR",
    "ERR": "ERROR",
    "FATAL": "CRITICAL",
    "SEVERE": "CRITICAL",
    "CRITICAL": "CRITICAL",
    "DEBUG": "DEBUG",
}


def normalize_bgl_severity(raw_level: str) -> str:
    return _SEVERITY_MAP.get((raw_level or "").strip().upper(), "UNKNOWN")


def parse_bgl_timestamp(precise_ts: str, epoch_str: str) -> Optional[datetime]:
    try:
        return datetime.strptime(precise_ts, "%Y-%m-%d-%H.%M.%S.%f").replace(tzinfo=timezone.utc)
    except ValueError:
        try:
            return datetime.fromtimestamp(int(epoch_str), tz=timezone.utc)
        except (OSError, ValueError):
            return None


def load_bgl_log_file(file_path: Path) -> pd.DataFrame:
    """Parse a raw LogHub BGL log file into a structured DataFrame.

    Returns a DataFrame with columns:
    ['line_number', 'alert_tag', 'is_alert', 'timestamp', 'node', 'subsystem', 'component', 'severity', 'message', 'malformed']
    """
    rows: List[Dict[str, object]] = []
    with file_path.open("r", encoding="utf-8", errors="replace") as fh:
        for idx, line in enumerate(fh, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            match = _BGL_LINE_RE.match(stripped)
            if not match:
                rows.append(
                    {
                        "line_number": idx,
                        "alert_tag": "MALFORMED",
                        "is_alert": 0,
                        "timestamp": None,
                        "node": None,
                        "subsystem": None,
                        "component": None,
                        "severity": "UNKNOWN",
                        "message": stripped,
                        "malformed": True,
                    }
                )
                continue

            alert_tag = match.group("alert_tag")
            ts = parse_bgl_timestamp(match.group("precise_ts"), match.group("epoch"))
            rows.append(
                {
                    "line_number": idx,
                    "alert_tag": alert_tag,
                    "is_alert": 0 if alert_tag == "-" else 1,
                    "timestamp": ts,
                    "node": match.group("node"),
                    "subsystem": match.group("subsystem"),
                    "component": match.group("component"),
                    "severity": normalize_bgl_severity(match.group("level")),
                    "message": match.group("message").strip(),
                    "malformed": ts is None,
                }
            )

    return pd.DataFrame(rows)
