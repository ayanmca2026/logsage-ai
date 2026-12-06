"""Error grouping and log template extraction service using Drain3 + regex normalization.

Note: Grouping uses Drain3 template mining and deterministic message normalization
(exact/template matching), not semantic vector clustering.
"""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional, Tuple

from drain3 import TemplateMiner
from drain3.template_miner_config import TemplateMinerConfig

_UUID_RE = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
_IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?\b")
_HEX_RE = re.compile(r"\b0x[0-9a-fA-F]+\b")
_TS_RE = re.compile(r"\b\d{4}[-/]\d{2}[-/]\d{2}[T\s]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?Z?\b")
_NUM_RE = re.compile(r"\b\d+(?:\.\d+)?\b")
_ID_ASSIGN_RE = re.compile(r"(?i)\b(id|user_id|request_id|trace_id|session_id|order_id|port|pid)=([^\s,;]+)")


def normalize_message_tokens(message: str) -> str:
    """Replace variable values (UUIDs, IPs, timestamps, hex values, numbers) with placeholders."""
    text = (message or "").strip()
    text = _UUID_RE.sub("<UUID>", text)
    text = _TS_RE.sub("<TIMESTAMP>", text)
    text = _IP_RE.sub("<IP>", text)
    text = _HEX_RE.sub("<HEX>", text)
    text = _ID_ASSIGN_RE.sub(r"\1=<ID>", text)
    text = _NUM_RE.sub("<NUM>", text)
    text = re.sub(r"\s+", " ", text)
    return text


def _build_template_miner() -> TemplateMiner:
    config = TemplateMinerConfig()
    config.drain_sim_th = 0.5
    config.drain_depth = 4
    config.drain_max_children = 100
    config.profiling_enabled = False
    return TemplateMiner(config=config)


def extract_templates_batch(messages: Iterable[str]) -> List[Tuple[str, str]]:
    """Extract (normalized_template, template_hash) pairs for a sequence of messages using Drain3."""
    miner = _build_template_miner()
    results: List[Tuple[str, str]] = []
    for msg in messages:
        pre_normalized = normalize_message_tokens(msg)
        res = miner.add_log_message(pre_normalized)
        template = res["template_mined"] if res and "template_mined" in res else pre_normalized
        template_hash = hashlib.sha256(template.encode("utf-8")).hexdigest()[:16]
        results.append((template, template_hash))
    return results


def group_error_entries(entries: Iterable[Any], limit: int = 10) -> List[Dict[str, Any]]:
    """Group error/warning/critical log entries by template_hash and rank by occurrence count."""
    groups: Dict[str, Dict[str, Any]] = {}
    severity_rank = {"CRITICAL": 4, "ERROR": 3, "WARNING": 2, "INFO": 1, "DEBUG": 0, "UNKNOWN": 0}

    for entry in entries:
        t_hash = getattr(entry, "template_hash", None)
        template = getattr(entry, "normalized_template", None)
        message = getattr(entry, "message", "")
        if not t_hash or not template:
            template = normalize_message_tokens(message)
            t_hash = hashlib.sha256(template.encode("utf-8")).hexdigest()[:16]

        ts: Optional[datetime] = getattr(entry, "timestamp", None) or getattr(entry, "created_at", None)
        sev = getattr(entry, "severity", "UNKNOWN")
        src = getattr(entry, "source", None)

        if t_hash not in groups:
            groups[t_hash] = {
                "template_hash": t_hash,
                "normalized_template": template,
                "sample_message": message,
                "severity": sev,
                "source": src,
                "occurrence_count": 0,
                "first_occurrence": ts,
                "latest_occurrence": ts,
            }

        grp = groups[t_hash]
        grp["occurrence_count"] += 1
        if severity_rank.get(sev, 0) > severity_rank.get(grp["severity"], 0):
            grp["severity"] = sev
        if not grp["source"] and src:
            grp["source"] = src
        if ts is not None:
            if grp["first_occurrence"] is None or ts < grp["first_occurrence"]:
                grp["first_occurrence"] = ts
            if grp["latest_occurrence"] is None or ts > grp["latest_occurrence"]:
                grp["latest_occurrence"] = ts

    ranked = sorted(groups.values(), key=lambda g: g["occurrence_count"], reverse=True)
    return ranked[:limit]
