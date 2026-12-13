"""ORM models for persistent workspace sessions, comparison snapshots, and undo buffers."""

from datetime import datetime, timezone

from sqlalchemy import DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class WorkspaceSession(Base):
    """Persists opaque workspace metadata and private workbook references across serverless runs."""

    __tablename__ = "workspace_sessions"

    workspace_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )
    meta_json: Mapped[str] = mapped_column(Text, nullable=False)


class ComparisonArtifact(Base):
    """Persists comparison results and row/column undo buffers safely in PostgreSQL or SQLite."""

    __tablename__ = "comparison_artifacts"

    comparison_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    result_json: Mapped[str] = mapped_column(Text, nullable=False)
    deleted_rows_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    deleted_columns_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
