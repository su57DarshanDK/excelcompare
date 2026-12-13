"""Foundational ORM models for comparison job metadata and audit history."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class ComparisonJob(Base):
    """Stores comparison metadata, config snapshots, and aggregate outcomes.

    Note: Original uploaded Excel files are never stored publicly or modified.
    """

    __tablename__ = "comparison_jobs"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")

    baseline_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    baseline_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    target_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    target_sha256: Mapped[str] = mapped_column(String(64), nullable=False)

    identifier_mode: Mapped[str] = mapped_column(String(24), nullable=False, default="single")
    config_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")

    total_baseline_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_target_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    matched_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    missing_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    new_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    changed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_id_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    invalid_id_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
