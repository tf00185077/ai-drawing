"""Versioned owner choices and durable, isolated single-image jobs."""
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, Column, DateTime, Integer, String, Text

from app.db.database import Base


class RetouchState(Base):
    """Small revisioned documents for drafts, pins, receipts and folder policies."""
    __tablename__ = "retouch_state"

    key = Column("state_id", String(256), primary_key=True)
    value = Column(JSON, nullable=False)
    revision = Column(Integer, nullable=False, default=1)


class RetouchJob(Base):
    """An immutable input/recipe and its replayable execution record."""
    __tablename__ = "retouch_jobs"

    id = Column(String(32), primary_key=True)
    run_id = Column(String(64), nullable=False, index=True)
    image_id = Column(Integer, index=True)
    source = Column(String(128), nullable=False)
    source_hash = Column(String(64), nullable=False)
    root_hash = Column(String(64), nullable=False)
    provenance = Column(JSON, nullable=False, default=dict)
    tile_index = Column(Integer, nullable=False, default=0)
    tile_results = Column(JSON, nullable=False, default=list)
    render_key = Column(String(64), nullable=False, index=True)
    settings = Column(JSON, nullable=False)
    preview = Column(Boolean, nullable=False, default=False)
    priority = Column(Integer, nullable=False, default=20)
    status = Column(String(20), nullable=False, index=True)
    attempt = Column(String(36))
    prompt_id = Column(String(128))
    output_hash = Column(String(64))
    width = Column(Integer)
    height = Column(Integer)
    error = Column(Text)
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
