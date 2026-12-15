"""One initialized catalog per Backend, with private imports and reversible edits."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint

from app.db.database import Base


class SeriesImport(Base):
    __tablename__ = "series_imports"

    id = Column(String(32), primary_key=True)
    sha256 = Column(String(64), nullable=False)
    sheet = Column(String(128), nullable=False)
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    # NULL while staging. SQLite permits multiple NULLs and just one True.
    active = Column(Boolean, unique=True)
    accepted = Column(Integer)  # Set only once every batch is durable.


class SeriesEntry(Base):
    __tablename__ = "series_entries"
    __table_args__ = (
        UniqueConstraint("import_id", "source_row"),
        Index("ix_series_groups", "import_id", "deleted", "b", "c", "d", "a"),
        Index("ix_series_pairs", "import_id", "deleted", "a", "c"),
    )

    id = Column(Integer, primary_key=True)
    import_id = Column(String(32), ForeignKey("series_imports.id"), nullable=False)
    source_row = Column(Integer)
    original_e = Column(Text)
    a = Column(Text, nullable=False)
    b = Column(Text, nullable=False)
    c = Column(Text, nullable=False)
    d = Column(Text, nullable=False)
    e = Column(Text, nullable=False)
    revision = Column(Integer, nullable=False, default=1)
    deleted = Column(Boolean, nullable=False, default=False)


class SeriesEntryRevision(Base):
    """Prior revisions. The current version is always in series_entries."""

    __tablename__ = "series_entry_revisions"

    entry_id = Column(Integer, ForeignKey("series_entries.id"), primary_key=True)
    revision = Column(Integer, primary_key=True)
    snapshot = Column(Text, nullable=False)
