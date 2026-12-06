"""LogEntry ORM model."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base

if TYPE_CHECKING:
    from app.models.anomaly import Anomaly
    from app.models.incident import IncidentLog
    from app.models.log_file import LogFile


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class LogEntry(Base):
    __tablename__ = "log_entries"
    __table_args__ = (
        Index("ix_log_entries_user_severity", "user_id", "severity"),
        Index("ix_log_entries_file_timestamp", "log_file_id", "timestamp"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    log_file_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("log_files.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    line_number: Mapped[int] = mapped_column(Integer, nullable=False)
    timestamp: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="UNKNOWN", index=True)
    classification_method: Mapped[str] = mapped_column(String(32), nullable=False, default="rule_based")
    source: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    component: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    error_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_template: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    template_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    raw_line: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    log_file: Mapped["LogFile"] = relationship(back_populates="entries")
    anomalies: Mapped[List["Anomaly"]] = relationship(back_populates="log_entry")
    incident_links: Mapped[List["IncidentLog"]] = relationship(
        back_populates="log_entry", cascade="all, delete-orphan"
    )
