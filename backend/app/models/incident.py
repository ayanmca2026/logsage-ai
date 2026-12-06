"""Incident and IncidentLog ORM models."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import DateTime, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base

if TYPE_CHECKING:
    from app.models.anomaly import Anomaly
    from app.models.log_entry import LogEntry
    from app.models.report import Report
    from app.models.user import User


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Incident(Base):
    __tablename__ = "incidents"
    __table_args__ = (
        Index("ix_incidents_user_status", "user_id", "status"),
        Index("ix_incidents_user_fingerprint", "user_id", "fingerprint"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    log_file_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("log_files.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="MEDIUM", index=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="OPEN", index=True)
    source: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    occurrence_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    first_occurrence: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_occurrence: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    ai_explanation: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    suggested_steps: Mapped[Optional[List[str]]] = mapped_column(JSON, nullable=True)
    explanation_mode: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="incidents")
    log_links: Mapped[List["IncidentLog"]] = relationship(
        back_populates="incident", cascade="all, delete-orphan"
    )
    reports: Mapped[List["Report"]] = relationship(
        back_populates="incident", cascade="all, delete-orphan"
    )


class IncidentLog(Base):
    __tablename__ = "incident_logs"
    __table_args__ = (UniqueConstraint("incident_id", "log_entry_id", name="uq_incident_log_entry"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    incident_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    log_entry_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("log_entries.id", ondelete="CASCADE"), nullable=False, index=True
    )
    anomaly_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("anomalies.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    incident: Mapped["Incident"] = relationship(back_populates="log_links")
    log_entry: Mapped["LogEntry"] = relationship(back_populates="incident_links")
    anomaly: Mapped[Optional["Anomaly"]] = relationship()
