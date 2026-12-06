"""ReportLab PDF incident report generation and history tracking service."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import redact_sensitive_text
from app.models.report import Report
from app.services.incident_service import get_incident_with_details


def _fmt_dt(dt: datetime | None) -> str:
    if dt is None:
        return "N/A"
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def generate_incident_pdf_report(db: Session, user_id: int, incident_id: int) -> Report | None:
    """Render a professional ReportLab PDF report for an incident and store a Report record."""
    details = get_incident_with_details(db, user_id=user_id, incident_id=incident_id)
    if details is None:
        return None

    incident = details["incident"]
    related_logs = details["related_logs"]
    related_anomalies = details["related_anomalies"]

    settings = get_settings()
    generated_at = datetime.now(timezone.utc)
    filename = f"incident_{incident.id}_{generated_at.strftime('%Y%m%d%H%M%S')}.pdf"
    output_path: Path = settings.report_dir_path / filename

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=LETTER,
        rightMargin=0.65 * inch,
        leftMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "LogSageTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=6,
    )
    subtitle_style = ParagraphStyle(
        "LogSageSub",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#475569"),
        spaceAfter=14,
    )
    section_style = ParagraphStyle(
        "LogSageSection",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#1e3a8a"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "LogSageBody",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#1e293b"),
    )

    story: List[Any] = []
    story.append(Paragraph("LogSage AI — Incident Investigation Report", title_style))
    story.append(
        Paragraph(
            f"Intelligent Application Log Analyzer &amp; Incident Platform | Generated: {_fmt_dt(generated_at)}",
            subtitle_style,
        )
    )

    meta_rows = [
        ["Incident ID", f"INC-{incident.id}", "Status", incident.status],
        ["Severity", incident.severity, "Occurrences", str(incident.occurrence_count)],
        ["First Occurrence", _fmt_dt(incident.first_occurrence), "Last Occurrence", _fmt_dt(incident.last_occurrence)],
        ["Source", escape(incident.source or "application"), "Detected At", _fmt_dt(incident.created_at)],
    ]
    meta_table = Table(meta_rows, colWidths=[1.3 * inch, 2.2 * inch, 1.3 * inch, 2.2 * inch])
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f1f5f9")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#f1f5f9")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#0f172a")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 10))

    story.append(Paragraph("Incident Summary", section_style))
    story.append(Paragraph(f"<b>Title:</b> {escape(incident.title)}", body_style))
    story.append(Spacer(1, 4))
    story.append(Paragraph(escape(redact_sensitive_text(incident.description)), body_style))

    # AI Explanation section
    story.append(Paragraph("AI-Assisted Analysis &amp; Recommendations", section_style))
    ai_exp: Dict[str, Any] | None = incident.ai_explanation
    if ai_exp:
        story.append(
            Paragraph(
                f"<b>Mode:</b> {escape(str(ai_exp.get('generation_mode', 'rule_based_fallback')))} "
                f"({escape(str(ai_exp.get('model_used', 'N/A')))})",
                body_style,
            )
        )
        story.append(Spacer(1, 4))
        story.append(Paragraph(escape(str(ai_exp.get("incident_summary", ""))), body_style))

        causes = ai_exp.get("possible_root_causes") or []
        if causes:
            story.append(Spacer(1, 6))
            story.append(Paragraph("<b>Possible Root Causes (Hypotheses):</b>", body_style))
            for cause in causes[:5]:
                story.append(Paragraph(f"• {escape(str(cause))}", body_style))

        steps = ai_exp.get("recommended_investigation_steps") or incident.suggested_steps or []
        if steps:
            story.append(Spacer(1, 6))
            story.append(Paragraph("<b>Recommended Investigation Steps:</b>", body_style))
            for step in steps[:5]:
                story.append(Paragraph(f"• {escape(str(step))}", body_style))

        actions = ai_exp.get("suggested_corrective_actions") or []
        if actions:
            story.append(Spacer(1, 6))
            story.append(Paragraph("<b>Suggested Corrective Actions:</b>", body_style))
            for act in actions[:5]:
                story.append(Paragraph(f"• {escape(str(act))}", body_style))
    else:
        story.append(
            Paragraph(
                "No AI explanation has been generated for this incident yet. "
                "Trigger POST /api/v1/incidents/{id}/explain to populate RAG analysis.",
                body_style,
            )
        )

    # Anomaly section
    story.append(Paragraph("ML Anomaly Detection Evidence", section_style))
    if related_anomalies:
        anom_rows = [["Anomaly ID", "Score", "Severity", "Model", "Summary"]]
        for anom in related_anomalies[:8]:
            anom_rows.append(
                [
                    f"ANOM-{anom.id}",
                    f"{anom.anomaly_score:.3f}",
                    anom.severity,
                    anom.model_name,
                    escape((anom.summary or "")[:75]),
                ]
            )
        anom_table = Table(anom_rows, colWidths=[0.9 * inch, 0.7 * inch, 0.85 * inch, 1.1 * inch, 3.45 * inch])
        anom_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(anom_table)
    else:
        story.append(Paragraph("No ML anomaly records linked directly to this incident.", body_style))

    # Related Logs section
    story.append(Paragraph(f"Related Log Entries (Showing up to 15 of {len(related_logs)})", section_style))
    if related_logs:
        log_rows = [["Line", "Timestamp", "Severity", "Message"]]
        for entry in related_logs[:15]:
            log_rows.append(
                [
                    str(entry.line_number),
                    _fmt_dt(entry.timestamp),
                    entry.severity,
                    escape(redact_sensitive_text(entry.message)[:95]),
                ]
            )
        log_table = Table(log_rows, colWidths=[0.55 * inch, 1.55 * inch, 0.85 * inch, 4.05 * inch])
        log_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(log_table)
    else:
        story.append(Paragraph("No individual log entries linked.", body_style))

    doc.build(story)

    report = Report(
        user_id=user_id,
        incident_id=incident.id,
        title=f"Incident Report #{incident.id}: {incident.title[:180]}",
        file_path=str(output_path),
        summary_snapshot={
            "incident_id": incident.id,
            "severity": incident.severity,
            "status": incident.status,
            "occurrence_count": incident.occurrence_count,
            "related_log_count": len(related_logs),
            "related_anomaly_count": len(related_anomalies),
            "has_ai_explanation": bool(ai_exp),
        },
        generated_at=generated_at,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report
