"""Incident creation, deduplication, status management, and RAG explanation service."""

from __future__ import annotations

import hashlib
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.anomaly import Anomaly
from app.models.incident import Incident, IncidentLog
from app.models.log_entry import LogEntry
from app.rag.explanation_engine import generate_incident_explanation


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _map_log_severity_to_incident(log_sev: str, occurrence_count: int) -> str:
    if log_sev == "CRITICAL":
        return "CRITICAL"
    if log_sev == "ERROR":
        return "HIGH" if occurrence_count >= 3 else "MEDIUM"
    return "LOW"


def _highest_severity(sev_a: str, sev_b: str) -> str:
    rank = {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}
    return sev_a if rank.get(sev_a, 0) >= rank.get(sev_b, 0) else sev_b


def _attach_log_links(
    db: Session,
    incident_id: int,
    entries: List[LogEntry],
    anomaly_by_entry_id: Dict[int, int],
) -> None:
    existing_entry_ids = {
        row[0]
        for row in db.query(IncidentLog.log_entry_id)
        .filter(IncidentLog.incident_id == incident_id)
        .all()
    }
    for entry in entries[:100]:
        if entry.id in existing_entry_ids:
            continue
        link = IncidentLog(
            incident_id=incident_id,
            log_entry_id=entry.id,
            anomaly_id=anomaly_by_entry_id.get(entry.id),
        )
        db.add(link)
        existing_entry_ids.add(entry.id)


def create_or_update_incidents_from_file(
    db: Session,
    user_id: int,
    log_file_id: int,
    anomalies: List[Anomaly],
) -> List[Incident]:
    """Generate or deduplicate incidents from critical/error patterns and detected anomalies."""
    entries = (
        db.query(LogEntry)
        .filter(LogEntry.log_file_id == log_file_id, LogEntry.user_id == user_id)
        .order_by(LogEntry.line_number.asc())
        .all()
    )
    if not entries:
        return []

    anomaly_by_entry_id: Dict[int, int] = {
        a.log_entry_id: a.id for a in anomalies if a.log_entry_id is not None
    }

    # Group CRITICAL and ERROR logs by template_hash
    grouped_entries: Dict[str, List[LogEntry]] = defaultdict(list)
    for entry in entries:
        if entry.severity in ("CRITICAL", "ERROR") or entry.id in anomaly_by_entry_id:
            key = entry.template_hash or hashlib.sha256(entry.message.encode("utf-8")).hexdigest()[:16]
            grouped_entries[key].append(entry)

    touched_incidents: List[Incident] = []

    for tpl_hash, grp in grouped_entries.items():
        # Create incident if CRITICAL, anomalous, or recurring error (>= 2 occurrences)
        has_critical = any(e.severity == "CRITICAL" for e in grp)
        has_anomaly = any(e.id in anomaly_by_entry_id for e in grp)
        if not (has_critical or has_anomaly or len(grp) >= 2):
            continue

        rep = grp[0]
        timestamps = [e.timestamp or e.created_at for e in grp]
        first_ts = min(timestamps) if timestamps else _utcnow()
        last_ts = max(timestamps) if timestamps else _utcnow()
        sev = _map_log_severity_to_incident(
            "CRITICAL" if has_critical else rep.severity,
            len(grp),
        )
        if has_anomaly:
            for e in grp:
                if e.id in anomaly_by_entry_id:
                    matched_anom = next((a for a in anomalies if a.id == anomaly_by_entry_id[e.id]), None)
                    if matched_anom:
                        sev = _highest_severity(sev, matched_anom.severity)

        fingerprint = hashlib.sha256(f"{tpl_hash}:{rep.source or 'app'}".encode("utf-8")).hexdigest()[:32]

        existing = (
            db.query(Incident)
            .filter(
                Incident.user_id == user_id,
                Incident.fingerprint == fingerprint,
                Incident.status.in_(["OPEN", "INVESTIGATING"]),
            )
            .first()
        )

        if existing:
            existing.occurrence_count += len(grp)
            existing.severity = _highest_severity(existing.severity, sev)
            if first_ts < existing.first_occurrence:
                existing.first_occurrence = first_ts
            if last_ts > existing.last_occurrence:
                existing.last_occurrence = last_ts
            existing.log_file_id = log_file_id
            db.flush()
            _attach_log_links(db, existing.id, grp, anomaly_by_entry_id)
            touched_incidents.append(existing)
        else:
            title_base = (rep.normalized_template or rep.message).strip()
            title = f"[{sev}] {title_base[:180]}"
            description = (
                f"Detected {len(grp)} matching log event(s) in source '{rep.source or 'application'}'. "
                f"Sample message: {rep.message[:280]}"
            )
            incident = Incident(
                user_id=user_id,
                log_file_id=log_file_id,
                title=title[:255],
                description=description,
                fingerprint=fingerprint,
                severity=sev,
                status="OPEN",
                source=rep.source,
                occurrence_count=len(grp),
                first_occurrence=first_ts,
                last_occurrence=last_ts,
            )
            db.add(incident)
            db.flush()
            _attach_log_links(db, incident.id, grp, anomaly_by_entry_id)
            touched_incidents.append(incident)

    # Also ensure standalone anomaly windows with no CRITICAL/ERROR representative still generate an incident
    if anomalies and not touched_incidents:
        top_anom = max(anomalies, key=lambda a: a.anomaly_score)
        fp = hashlib.sha256(f"anomaly-file-{log_file_id}".encode("utf-8")).hexdigest()[:32]
        incident = Incident(
            user_id=user_id,
            log_file_id=log_file_id,
            title=f"[{top_anom.severity}] ML Anomaly Window Detected (File #{log_file_id})",
            description=top_anom.summary or "Isolation Forest detected anomalous log volume or pattern.",
            fingerprint=fp,
            severity=top_anom.severity,
            status="OPEN",
            occurrence_count=len(anomalies),
            first_occurrence=top_anom.window_start or top_anom.detected_at,
            last_occurrence=top_anom.window_end or top_anom.detected_at,
        )
        db.add(incident)
        db.flush()
        touched_incidents.append(incident)

    db.commit()
    for inc in touched_incidents:
        db.refresh(inc)
    return touched_incidents


def get_incident_with_details(db: Session, user_id: int, incident_id: int) -> Optional[Dict[str, Any]]:
    incident = (
        db.query(Incident)
        .filter(Incident.id == incident_id, Incident.user_id == user_id)
        .first()
    )
    if incident is None:
        return None

    links = (
        db.query(IncidentLog)
        .filter(IncidentLog.incident_id == incident.id)
        .all()
    )
    entry_ids = [link.log_entry_id for link in links]
    anomaly_ids = [link.anomaly_id for link in links if link.anomaly_id is not None]

    related_logs = (
        db.query(LogEntry)
        .filter(LogEntry.id.in_(entry_ids), LogEntry.user_id == user_id)
        .order_by(LogEntry.line_number.asc())
        .all()
        if entry_ids
        else []
    )
    related_anomalies = (
        db.query(Anomaly)
        .filter(Anomaly.id.in_(anomaly_ids), Anomaly.user_id == user_id)
        .all()
        if anomaly_ids
        else []
    )

    if not related_anomalies and incident.log_file_id is not None:
        related_anomalies = (
            db.query(Anomaly)
            .filter(Anomaly.log_file_id == incident.log_file_id, Anomaly.user_id == user_id)
            .order_by(Anomaly.anomaly_score.desc())
            .limit(10)
            .all()
        )

    return {
        "incident": incident,
        "related_logs": related_logs,
        "related_anomalies": related_anomalies,
    }


def explain_incident_with_rag(db: Session, user_id: int, incident_id: int) -> Optional[Dict[str, Any]]:
    details = get_incident_with_details(db, user_id=user_id, incident_id=incident_id)
    if details is None:
        return None

    incident: Incident = details["incident"]
    related_logs: List[LogEntry] = details["related_logs"]
    related_anomalies: List[Anomaly] = details["related_anomalies"]

    log_messages = [entry.message for entry in related_logs]
    anomaly_summaries = [a.summary for a in related_anomalies if a.summary]

    explanation = generate_incident_explanation(
        title=incident.title,
        description=incident.description,
        severity=incident.severity,
        occurrence_count=incident.occurrence_count,
        log_messages=log_messages,
        anomaly_summaries=anomaly_summaries,
    )

    incident.ai_explanation = explanation
    incident.suggested_steps = explanation.get("recommended_investigation_steps", [])
    incident.explanation_mode = explanation.get("generation_mode", "rule_based_fallback")
    db.commit()
    db.refresh(incident)
    return explanation
