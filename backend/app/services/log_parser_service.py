"""Structured and unstructured log parser supporting TXT/LOG, CSV, and JSON."""

from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.core.security import redact_sensitive_text
from app.services.classification_service import classify_severity

# Common timestamp formats encountered in application & system logs
_TIMESTAMP_FORMATS = (
    "%Y-%m-%d %H:%M:%S,%f",
    "%Y-%m-%d %H:%M:%S.%f",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S.%fZ",
    "%Y-%m-%dT%H:%M:%SZ",
    "%Y-%m-%dT%H:%M:%S.%f",
    "%Y-%m-%dT%H:%M:%S",
    "%Y/%m/%d %H:%M:%S",
    "%d/%b/%Y:%H:%M:%S %z",
    "%Y-%m-%d-%H.%M.%S.%f",
)

# Regex patterns for text log lines
_BRACKETED_RE = re.compile(
    r"^\[(?P<ts>[^\]]+)\]\s+\[(?P<level>[A-Za-z]+)\]\s*(?:\[(?P<source>[^\]]+)\]\s*)?(?P<message>.+)$"
)
_STANDARD_RE = re.compile(
    r"^(?P<ts>\d{4}[-/]\d{2}[-/]\d{2}[T\s]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?)\s+"
    r"(?P<level>INFO|WARN|WARNING|ERROR|ERR|CRITICAL|CRIT|FATAL|SEVERE|DEBUG|TRACE)\b[\s:\-\|]*"
    r"(?:(?P<source>[A-Za-z0-9_.-]+):\s+)?(?P<message>.+)$",
    re.IGNORECASE,
)
_TS_ONLY_RE = re.compile(
    r"^(?P<ts>\d{4}[-/]\d{2}[-/]\d{2}[T\s]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?)\s+(?P<message>.+)$"
)
_SYSLOG_RE = re.compile(
    r"^(?P<month>[A-Z][a-z]{2})\s+(?P<day>\d{1,2})\s+(?P<time>\d{2}:\d{2}:\d{2})\s+"
    r"(?P<host>\S+)\s+(?P<source>[A-Za-z0-9_.-]+)(?:\[\d+\])?:\s*"
    r"(?:(?P<level>INFO|WARN|WARNING|ERROR|CRITICAL|FATAL|DEBUG)[:\s]+)?(?P<message>.+)$",
    re.IGNORECASE,
)
_BGL_RE = re.compile(
    r"^(?P<alert>\S+)\s+(?P<epoch>\d{9,12})\s+\d{4}\.\d{2}\.\d{2}\s+\S+\s+"
    r"(?P<precise_ts>\d{4}-\d{2}-\d{2}-\d{2}\.\d{2}\.\d{2}\.\d+)\s+\S+\s+"
    r"(?P<subsys>\S+)\s+(?P<component>\S+)\s+(?P<level>[A-Z]+)\s+(?P<message>.+)$"
)
_ERROR_CODE_RE = re.compile(r"\b(HTTP\s*[45]\d{2}|ERR[-_ ]?[A-Z0-9]{2,}|[A-Z][a-zA-Z]+Error|[A-Z][a-zA-Z]+Exception|E\d{3,5})\b")
_KV_RE = re.compile(r'(\w+)=("([^"]*)"|(\S+))')


@dataclass
class ParsedLogRecord:
    line_number: int
    timestamp: Optional[datetime]
    severity: str
    classification_method: str
    source: Optional[str]
    component: Optional[str]
    error_code: Optional[str]
    message: str
    raw_line: str


@dataclass
class ParseErrorItem:
    line_number: int
    reason: str
    raw_preview: str


@dataclass
class LogParseResult:
    records: List[ParsedLogRecord] = field(default_factory=list)
    total_lines: int = 0
    parsed_count: int = 0
    error_count: int = 0
    skipped_count: int = 0
    parse_errors: List[ParseErrorItem] = field(default_factory=list)

    def add_error(self, line_number: int, reason: str, raw: str) -> None:
        self.error_count += 1
        if len(self.parse_errors) < 50:
            preview = redact_sensitive_text(raw.strip())[:200]
            self.parse_errors.append(
                ParseErrorItem(line_number=line_number, reason=reason, raw_preview=preview)
            )


def parse_timestamp(value: Any) -> Optional[datetime]:
    """Parse common timestamp strings or epoch numbers into UTC-aware datetimes."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        try:
            # Handle milliseconds vs seconds
            ts_val = float(value)
            if ts_val > 1e12:
                ts_val /= 1000.0
            return datetime.fromtimestamp(ts_val, tz=timezone.utc)
        except (OSError, ValueError, OverflowError):
            return None

    text = str(value).strip()
    if not text:
        return None

    # ISO-8601 fast path
    iso_candidate = text.replace("Z", "+00:00").replace(",", ".")
    try:
        dt = datetime.fromisoformat(iso_candidate)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        pass

    for fmt in _TIMESTAMP_FORMATS:
        try:
            dt = datetime.strptime(text, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except ValueError:
            continue

    # Numeric string epoch
    if re.fullmatch(r"\d{10}(?:\.\d+)?", text):
        try:
            return datetime.fromtimestamp(float(text), tz=timezone.utc)
        except (OSError, ValueError):
            return None

    return None


def _extract_error_code(message: str, explicit_code: Optional[str] = None) -> Optional[str]:
    if explicit_code and str(explicit_code).strip():
        return str(explicit_code).strip()[:64]
    match = _ERROR_CODE_RE.search(message or "")
    return match.group(1)[:64] if match else None


def _build_record_from_dict(data: Dict[str, Any], line_number: int, raw_text: str) -> ParsedLogRecord:
    ts_raw = (
        data.get("timestamp")
        or data.get("time")
        or data.get("ts")
        or data.get("@timestamp")
        or data.get("datetime")
        or data.get("date")
    )
    level_raw = (
        data.get("level")
        or data.get("severity")
        or data.get("log_level")
        or data.get("loglevel")
        or data.get("status_level")
    )
    source = data.get("source") or data.get("service") or data.get("logger") or data.get("host") or data.get("app")
    component = data.get("component") or data.get("module") or data.get("subsystem")
    error_code = data.get("error_code") or data.get("code") or data.get("status_code")
    msg_raw = (
        data.get("message")
        or data.get("msg")
        or data.get("log")
        or data.get("error")
        or data.get("detail")
    )
    if msg_raw is None or str(msg_raw).strip() == "":
        raise ValueError("Missing required log message field.")

    message = redact_sensitive_text(str(msg_raw).strip())
    severity, method = classify_severity(message, str(level_raw) if level_raw is not None else None)
    parsed_ts = parse_timestamp(ts_raw)
    if ts_raw not in (None, "") and parsed_ts is None:
        # Timestamp was present but unparseable — keep record with None timestamp only if message is valid
        pass

    return ParsedLogRecord(
        line_number=line_number,
        timestamp=parsed_ts,
        severity=severity,
        classification_method=method,
        source=str(source).strip()[:128] if source else None,
        component=str(component).strip()[:128] if component else None,
        error_code=_extract_error_code(message, str(error_code) if error_code is not None else None),
        message=message,
        raw_line=redact_sensitive_text(raw_text)[:2000],
    )


def _parse_text_line(line: str, line_number: int) -> ParsedLogRecord:
    stripped = line.strip()
    if "\x00" in stripped:
        raise ValueError("Null bytes detected in log line.")

    # 1. Embedded JSON line
    if stripped.startswith("{") and stripped.endswith("}"):
        try:
            payload = json.loads(stripped)
            if not isinstance(payload, dict):
                raise ValueError("JSON line is not an object.")
            return _build_record_from_dict(payload, line_number, stripped)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Malformed JSON log line: {exc.msg}") from exc

    # 2. BGL LogHub format
    bgl_match = _BGL_RE.match(stripped)
    if bgl_match:
        ts = parse_timestamp(bgl_match.group("precise_ts")) or parse_timestamp(int(bgl_match.group("epoch")))
        msg = redact_sensitive_text(bgl_match.group("message").strip())
        sev, method = classify_severity(msg, bgl_match.group("level"))
        return ParsedLogRecord(
            line_number=line_number,
            timestamp=ts,
            severity=sev,
            classification_method=method,
            source=bgl_match.group("subsys")[:128],
            component=bgl_match.group("component")[:128],
            error_code=_extract_error_code(msg),
            message=msg,
            raw_line=redact_sensitive_text(stripped)[:2000],
        )

    # 3. Bracketed [ts] [level] [source] message
    br_match = _BRACKETED_RE.match(stripped)
    if br_match:
        ts = parse_timestamp(br_match.group("ts"))
        msg = redact_sensitive_text(br_match.group("message").strip())
        sev, method = classify_severity(msg, br_match.group("level"))
        source = br_match.group("source")
        return ParsedLogRecord(
            line_number=line_number,
            timestamp=ts,
            severity=sev,
            classification_method=method,
            source=source.strip()[:128] if source else None,
            component=None,
            error_code=_extract_error_code(msg),
            message=msg,
            raw_line=redact_sensitive_text(stripped)[:2000],
        )

    # 4. Standard ISO/space format: YYYY-MM-DD HH:MM:SS LEVEL message
    std_match = _STANDARD_RE.match(stripped)
    if std_match:
        ts = parse_timestamp(std_match.group("ts"))
        msg = redact_sensitive_text(std_match.group("message").strip())
        sev, method = classify_severity(msg, std_match.group("level"))
        source = std_match.group("source")
        return ParsedLogRecord(
            line_number=line_number,
            timestamp=ts,
            severity=sev,
            classification_method=method,
            source=source.strip()[:128] if source else None,
            component=None,
            error_code=_extract_error_code(msg),
            message=msg,
            raw_line=redact_sensitive_text(stripped)[:2000],
        )

    # 5. Syslog format
    sys_match = _SYSLOG_RE.match(stripped)
    if sys_match:
        year = datetime.now(timezone.utc).year
        ts_str = f"{year} {sys_match.group('month')} {sys_match.group('day')} {sys_match.group('time')}"
        try:
            ts = datetime.strptime(ts_str, "%Y %b %d %H:%M:%S").replace(tzinfo=timezone.utc)
        except ValueError:
            ts = None
        msg = redact_sensitive_text(sys_match.group("message").strip())
        sev, method = classify_severity(msg, sys_match.group("level"))
        return ParsedLogRecord(
            line_number=line_number,
            timestamp=ts,
            severity=sev,
            classification_method=method,
            source=sys_match.group("source")[:128],
            component=sys_match.group("host")[:128],
            error_code=_extract_error_code(msg),
            message=msg,
            raw_line=redact_sensitive_text(stripped)[:2000],
        )

    # 6. Key-value logfmt line (e.g., timestamp=... level=... msg=...)
    kv_pairs = {m.group(1).lower(): (m.group(3) if m.group(3) is not None else m.group(4)) for m in _KV_RE.finditer(stripped)}
    if kv_pairs and any(k in kv_pairs for k in ("msg", "message", "level", "severity")):
        return _build_record_from_dict(kv_pairs, line_number, stripped)

    # 7. Timestamp + unstructured message
    ts_match = _TS_ONLY_RE.match(stripped)
    if ts_match:
        ts = parse_timestamp(ts_match.group("ts"))
        msg = redact_sensitive_text(ts_match.group("message").strip())
        sev, method = classify_severity(msg, None)
        return ParsedLogRecord(
            line_number=line_number,
            timestamp=ts,
            severity=sev,
            classification_method=method,
            source=None,
            component=None,
            error_code=_extract_error_code(msg),
            message=msg,
            raw_line=redact_sensitive_text(stripped)[:2000],
        )

    # 8. Unstructured plain text fallback (reject pure binary/garbage lines)
    printable_ratio = sum(1 for ch in stripped if ch.isprintable()) / max(len(stripped), 1)
    if printable_ratio < 0.8:
        raise ValueError("Line contains non-printable binary characters.")

    msg = redact_sensitive_text(stripped)
    sev, method = classify_severity(msg, None)
    return ParsedLogRecord(
        line_number=line_number,
        timestamp=None,
        severity=sev,
        classification_method=method,
        source=None,
        component=None,
        error_code=_extract_error_code(msg),
        message=msg,
        raw_line=msg[:2000],
    )


def parse_log_content(content: str, file_format: str) -> LogParseResult:
    """Parse log file text according to format ('txt', 'log', 'csv', 'json')."""
    result = LogParseResult()
    fmt = file_format.lower().lstrip(".")

    if fmt in ("txt", "log"):
        lines = content.splitlines()
        result.total_lines = len(lines)
        for idx, line in enumerate(lines, start=1):
            if not line.strip():
                result.skipped_count += 1
                continue
            try:
                record = _parse_text_line(line, idx)
                result.records.append(record)
                result.parsed_count += 1
            except ValueError as exc:
                result.add_error(idx, str(exc), line)
        return result

    if fmt == "csv":
        lines = content.splitlines()
        result.total_lines = max(len(lines) - 1, 0) if lines else 0
        reader = csv.DictReader(io.StringIO(content))
        if not reader.fieldnames:
            result.add_error(1, "CSV file is missing a header row.", content[:120])
            return result

        normalized_fields = {f.strip().lower() for f in reader.fieldnames if f}
        if not normalized_fields.intersection({"message", "msg", "log", "error", "detail"}):
            result.add_error(
                1,
                "CSV header must include a message column (e.g., message, msg, log, or error).",
                ",".join(reader.fieldnames),
            )
            return result

        for idx, row in enumerate(reader, start=2):
            if not row or all((v is None or str(v).strip() == "") for v in row.values()):
                result.skipped_count += 1
                continue
            lowered_row = {str(k).strip().lower(): v for k, v in row.items() if k is not None}
            try:
                record = _build_record_from_dict(lowered_row, idx, json.dumps(lowered_row, default=str))
                result.records.append(record)
                result.parsed_count += 1
            except ValueError as exc:
                result.add_error(idx, str(exc), str(row))
        return result

    if fmt == "json":
        stripped = content.strip()
        if not stripped:
            return result

        # Try standard JSON document (list or {"logs": [...]})
        try:
            parsed = json.loads(stripped)
            if isinstance(parsed, dict):
                for key in ("logs", "records", "entries", "items", "events"):
                    if isinstance(parsed.get(key), list):
                        parsed = parsed[key]
                        break
                else:
                    parsed = [parsed]
            if not isinstance(parsed, list):
                result.total_lines = 1
                result.add_error(1, "JSON root must be an array of log objects or a log object.", stripped[:120])
                return result

            result.total_lines = len(parsed)
            for idx, item in enumerate(parsed, start=1):
                if not isinstance(item, dict):
                    result.add_error(idx, "JSON entry is not an object.", str(item))
                    continue
                try:
                    record = _build_record_from_dict(item, idx, json.dumps(item, default=str))
                    result.records.append(record)
                    result.parsed_count += 1
                except ValueError as exc:
                    result.add_error(idx, str(exc), json.dumps(item, default=str))
            return result
        except json.JSONDecodeError:
            # Fallback to JSON Lines (NDJSON)
            lines = content.splitlines()
            result.total_lines = len(lines)
            for idx, line in enumerate(lines, start=1):
                if not line.strip():
                    result.skipped_count += 1
                    continue
                try:
                    item = json.loads(line)
                    if not isinstance(item, dict):
                        result.add_error(idx, "NDJSON line is not a JSON object.", line)
                        continue
                    record = _build_record_from_dict(item, idx, line)
                    result.records.append(record)
                    result.parsed_count += 1
                except (json.JSONDecodeError, ValueError) as exc:
                    result.add_error(idx, f"Malformed JSON line: {exc}", line)
            return result

    raise ValueError(f"Unsupported log format: {file_format}")
