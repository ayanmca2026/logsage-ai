"""Anomaly ORM model."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Dict, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base

if TYPE_CHECKING:
    from app.models.log_entry import LogEntry
    from app.models.log_file import LogFile
    from app.models.user import User


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Anomaly(Base):
    __tablename__ = "anomalies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    log_file_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("log_files.id", ondelete="CASCADE"), nullable=False, index=True
    )
    log_entry_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("log_entries.id", ondelete="SET NULL"), nullable=True, index=True
    )
    window_start: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    window_end: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_anomaly: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    anomaly_score: Mapped[float] = mapped_column(Float, nullable=False)
    raw_decision_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    severity: Mapped[str] = mapped_column(String(16), default="HIGH", nullable=False, index=True)
    model_name: Mapped[str] = mapped_column(String(64), default="IsolationForest", nullable=False)
    contributing_features: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="anomalies")
    log_file: Mapped["LogFile"] = relationship(back_populates="anomalies")
    log_entry: Mapped[Optional["LogEntry"]] = relationship(back_populates="anomalies")
