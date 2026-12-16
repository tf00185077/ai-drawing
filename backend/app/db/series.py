"""One immutable series plan and a durable ledger of per-row GPU attempts."""
from sqlalchemy import Boolean, Column, ForeignKey, Integer, JSON, String, Text, UniqueConstraint

from app.db.database import Base


class SeriesPreset(Base):
    """Reusable selection only. Subjects and sampling overrides belong to a run."""
    __tablename__ = "series_presets"
    __table_args__ = {"sqlite_autoincrement": True}

    id = Column(Integer, primary_key=True)
    name = Column(String(60), nullable=False, unique=True)
    revision = Column(Integer, nullable=False, default=1)
    recipe_id = Column(Text, nullable=False)
    selection = Column(JSON)
    images_per_group = Column(Integer, nullable=False)
    discord_enabled = Column(Boolean, nullable=False, default=False)


class DiscordSeries(Base):
    """Bot ownership and an outbox committed with the ordinary series."""
    __tablename__ = "discord_series"

    run_id = Column(Integer, ForeignKey("series_runs.id"), primary_key=True)
    scope = Column(String(64), nullable=False, index=True)
    settings = Column(JSON, nullable=False)
    notified = Column(Boolean, nullable=False, default=False)
    notification_revision = Column(Integer, nullable=False, default=1)

    @classmethod
    def changed(cls, db, run_id):
        source = db.get(cls, run_id)
        if source:
            source.notification_revision += 1
            source.notified = False


class SeriesRun(Base):
    __tablename__ = "series_runs"

    id = Column(Integer, primary_key=True)
    request_key = Column(String(128), unique=True, nullable=False)
    request_hash = Column(String(64), nullable=False)
    subject = Column(Text, nullable=False)
    recipe_id = Column(Text, nullable=False)
    # Snapshot the recipe and its resource/workflow binding once for all rows.
    recipe = Column(JSON, nullable=False)
    binding = Column(JSON, nullable=False)
    paused = Column(Boolean, nullable=False, default=False)
    error = Column(Text)


class SeriesPicks(Base):
    """One Discord owner's publishing selection, independent of the run's origin."""
    __tablename__ = "series_picks"

    scope = Column(String(64), primary_key=True)
    run_id = Column(Integer, ForeignKey("series_runs.id"), primary_key=True)
    revision = Column(Integer, nullable=False, default=1)
    # Preserve the exact Gallery image seen at each selected series position.
    picks = Column(JSON, nullable=False, default=dict)
    receipt = Column(JSON(none_as_null=True))


class SeriesItem(Base):
    __tablename__ = "series_items"
    __table_args__ = (UniqueConstraint("run_id", "position"),)

    id = Column(Integer, primary_key=True)
    run_id = Column(Integer, ForeignKey("series_runs.id"), nullable=False)
    position = Column(Integer, nullable=False)
    entry = Column(JSON, nullable=False)
    seed = Column(String(20), nullable=False)
    status = Column(String(24), nullable=False, default="pending", index=True)
    job_id = Column(String(36), unique=True)
    error = Column(Text)


class SeriesAttempt(Base):
    __tablename__ = "series_attempts"

    job_id = Column(String(36), primary_key=True)
    item_id = Column(Integer, ForeignKey("series_items.id"), nullable=False, index=True)
    # SQLite permits many NULLs, but only one attempt can hold slot 1.
    slot = Column(Integer, unique=True)
    state = Column(String(24), nullable=False)
    prompt_id = Column(Text, unique=True)
    workflow = Column(JSON)
    source = Column(JSON)
    image_id = Column(Integer, ForeignKey("generated_images.id"), unique=True)
    artifact_id = Column(Integer, ForeignKey("generated_artifacts.id"), unique=True)
    png_sha256 = Column(String(64))
    source_node = Column(Text)
    error = Column(Text)
