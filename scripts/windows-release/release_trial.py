"""Trusted Backend bindings and a conservative SQLite activation gate."""

import contextlib
import itertools
import os
from pathlib import Path
import re
import sqlite3
import tempfile
import time

from release_store import DISCORD_SERIES_MIGRATION, PUBLISHING_MIGRATION, SERIES_MIGRATION, ReleaseError


_COMMIT = re.compile(r"[0-9a-f]{40}\Z")
_STORAGE_DIRS = (
    "GALLERY_DIR", "OUTPUT_DIR", "PROMPT_LIBRARY_DIR", "LORA_TRAIN_DIR",
    "LORA_TRAIN_LOGS_DIR", "VIDEO_STAGING_DIR", "FILM_WORK_DIR", "COMFYUI_INPUT_DIR",
    "TEMP", "TMP",
)
_OPTIONAL_PATHS = (
    "CIVITAI_API_KEY_FILE", "COMFYUI_LORA_DIR", "FILM_MODEL_PATH", "SD_SCRIPTS_PATH",
    "SD_SCRIPTS_PYTHON", "LORA_ANIMA_QWEN3", "LORA_ANIMA_VAE", "LORA_ANIMA_T5_TOKENIZER_PATH",
)
_SQLITE_PREFIX = "sqlite:///"
_DATABASE_TIMEOUT = 120.0


def _absolute(value: object, code: str) -> Path:
    if not isinstance(value, (str, Path)) or not str(value).strip() or "\0" in str(value):
        raise ReleaseError(code)
    path = Path(value)
    if not path.is_absolute() or ".." in path.parts:
        raise ReleaseError(code)
    return path


def _contains(directory: Path, path: Path) -> bool:
    return path.resolve().is_relative_to(directory.resolve())


def database_path(config: dict) -> Path:
    """Recognize the installed local-file SQLite DSN, including Windows drive paths."""
    try:
        matches = [value for key, value in config["env"].items()
                   if isinstance(key, str) and key.upper() == "DATABASE_URL"]
    except (AttributeError, KeyError, TypeError):
        raise ReleaseError("release_database_not_configured") from None
    if len(matches) != 1:
        raise ReleaseError("release_database_not_configured")
    url = matches[0]
    if not isinstance(url, str) or not url.startswith(_SQLITE_PREFIX) or "?" in url or "#" in url:
        raise ReleaseError("release_database_not_configured")
    return _absolute(url[len(_SQLITE_PREFIX):], "release_database_not_configured")


def _stable_path(value: object, incumbent: Path, candidate: Path) -> Path:
    path = _absolute(value, "release_storage_not_configured")
    if _contains(incumbent, path) or _contains(candidate, path):
        raise ReleaseError("release_storage_in_checkout")
    return path


def _application_paths(env: dict, incumbent: Path, candidate: Path) -> None:
    for key in _STORAGE_DIRS:
        path = _stable_path(env.get(key), incumbent, candidate)
        if not path.is_dir():
            raise ReleaseError("release_storage_missing")
    cache = _stable_path(env.get("FILE_DIGEST_CACHE_PATH"), incumbent, candidate)
    if not cache.parent.is_dir() or cache.is_dir():
        raise ReleaseError("release_storage_missing")

    for key in _OPTIONAL_PATHS:
        if env.get(key):
            _stable_path(env[key], incumbent, candidate)
    for key, value in env.items():
        if key in _STORAGE_DIRS or key in _OPTIONAL_PATHS:
            continue
        if key == "WATCH_DIRS" or (key.startswith("COMFYUI_") and key.endswith(("_DIR", "_DIRS"))):
            for location in value.split(","):
                if location.strip():
                    _stable_path(location.strip(), incumbent, candidate)


def _database_file(path: Path) -> None:
    if not path.is_file() or path.stat().st_size == 0:
        raise ReleaseError("release_database_missing")


def _rebase_paths(values: list, assignments: dict[Path, Path], incumbent: Path,
                  candidate: Path) -> list[str]:
    if not isinstance(values, list):
        raise ReleaseError("invalid_release_binding")
    result = []
    for value in values:
        path = _absolute(value, "invalid_release_binding")
        if path in assignments:
            result.append(str(assignments[path]))
        else:
            _stable_path(value, incumbent, candidate)
            result.append(value)
    return result


def _binding_config(deployed: dict, checkout: Path, *, control: Path, commit: str, held: bool,
                    port: int | None, database: Path | None) -> dict:
    candidate = _absolute(checkout, "invalid_release_binding")
    control = _absolute(control, "invalid_release_binding")
    if not candidate.is_dir() or not control.is_dir() or not isinstance(commit, str) or not _COMMIT.fullmatch(commit):
        raise ReleaseError("invalid_release_binding")
    if _contains(candidate, control) or type(held) is not bool:
        raise ReleaseError("invalid_release_binding")
    previous_cwd = _absolute(deployed["cwd"], "invalid_release_binding")
    incumbent = previous_cwd.parent
    if previous_cwd.name.casefold() != "backend":
        raise ReleaseError("invalid_release_binding")
    if _contains(incumbent, control):
        raise ReleaseError("invalid_release_binding")

    production_port = deployed["port"]
    if type(production_port) is not int or not 0 < production_port < 65536:
        raise ReleaseError("invalid_release_binding")
    argv = deployed["args"]
    if not isinstance(argv, list) or argv[1:] != [
        "-s", "-B", "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
        "--port", str(production_port), "--no-access-log",
    ]:
        raise ReleaseError("invalid_release_command")
    if not _stable_path(argv[0], incumbent, candidate).is_file():
        raise ReleaseError("release_python_missing")

    configured = deployed["env"]
    if not isinstance(configured, dict) or any(
        not isinstance(key, str) or not isinstance(value, str) or "\0" in key or "\0" in value
        for key, value in configured.items()
    ):
        raise ReleaseError("invalid_release_binding")
    if len(configured) != len({key.upper() for key in configured}):
        raise ReleaseError("invalid_release_binding")
    env = {key.upper(): value for key, value in configured.items()}
    if env.get("NVIDIA_WORKER_URL", "").strip():
        raise ReleaseError("remote_worker_release_unsupported")
    _application_paths(env, incumbent, candidate)
    live_database = _stable_path(database_path(deployed), incumbent, candidate)
    _database_file(live_database)

    database_rebase = {}
    writable_database_rebase = {}
    target_port = production_port
    if database is not None or port is not None:
        if not held or type(port) is not int or not 0 < port < 65536 or port == production_port:
            raise ReleaseError("invalid_release_trial_binding")
        copied_database = _absolute(database, "invalid_release_trial_binding")
        _database_file(copied_database)
        if (not _contains(control, copied_database) or _contains(incumbent, copied_database)
                or _contains(candidate, copied_database) or copied_database.samefile(live_database)):
            raise ReleaseError("invalid_release_trial_binding")
        target_port = port
        env["DATABASE_URL"] = _SQLITE_PREFIX + copied_database.as_posix()
        database_rebase[live_database] = copied_database
        writable_database_rebase[live_database.parent] = copied_database.parent

    cwd = candidate / "backend"
    main = Path("app/main.py")
    if not (cwd / main).is_file() or not _contains(candidate, cwd / main):
        raise ReleaseError("release_backend_missing")
    env.update({
        "AI_DRAWING_MAINTENANCE": "normal",
        "AI_DRAWING_RELEASE_CONTROL_DIR": str(control),
        "AI_DRAWING_RELEASE_ID": commit,
        "AI_DRAWING_RELEASE_START_HELD": "1" if held else "0",
        "AI_DRAWING_RELEASE_TRIAL_DATABASE": "1" if database is not None else "0",
        "NVIDIA_WORKER_URL": "",
    })
    updated_args = argv.copy()
    updated_args[-2] = str(target_port)
    updated_args.extend(("--workers", "1"))
    return {
        **deployed, "args": updated_args, "port": target_port, "cwd": str(cwd), "env": env,
        "required_files": _rebase_paths(deployed["required_files"], {
            previous_cwd / main: cwd / main, **database_rebase,
        }, incumbent, candidate),
        "writable_dirs": _rebase_paths(deployed["writable_dirs"], {
            previous_cwd / "workflows": cwd / "workflows",
            incumbent / "prompt_library/recipes": candidate / "prompt_library/recipes",
            **writable_database_rebase,
        }, incumbent, candidate),
        "hardlink_dirs": _rebase_paths(deployed["hardlink_dirs"], {}, incumbent, candidate),
    }


def binding_config(deployed: dict, checkout: Path, *, control: Path, commit: str, held: bool,
                   port: int | None = None, database: Path | None = None) -> dict:
    """Rebase trusted paths and pin a single loopback Uvicorn worker for PID checks."""
    try:
        return _binding_config(deployed, checkout, control=control, commit=commit,
                               held=held, port=port, database=database)
    except (OSError, TypeError, KeyError, ValueError):
        raise ReleaseError("invalid_release_binding") from None


@contextlib.contextmanager
def _read_database(path: Path, deadline: float):
    _database_file(path)
    with contextlib.closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=5)) as db:
        db.set_progress_handler(lambda: int(time.monotonic() >= deadline), 10_000)
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("BEGIN")
        if db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
            raise ReleaseError("release_database_invalid")
        yield db


def snapshot_database(source: Path, destination: Path) -> None:
    """Publish a checked, self-contained online backup without replacing a prior snapshot."""
    source = _absolute(source, "invalid_release_database_path")
    destination = _absolute(destination, "invalid_release_database_path")
    scratch = None
    deadline = time.monotonic() + _DATABASE_TIMEOUT

    def check_deadline(_status, _remaining, _total):
        if time.monotonic() >= deadline:
            raise ReleaseError("release_database_backup_timeout")

    try:
        if os.path.lexists(destination):
            raise ReleaseError("release_database_snapshot_exists")
        fd, name = tempfile.mkstemp(dir=destination.parent, prefix=".release-backup-", suffix=".db")
        scratch = Path(name)
        os.close(fd)
        with _read_database(source, deadline) as db, contextlib.closing(sqlite3.connect(scratch)) as copy:
            db.backup(copy, pages=128, progress=check_deadline)
            if copy.execute("PRAGMA journal_mode=DELETE").fetchone() != ("delete",):
                raise ReleaseError("release_database_backup_failed")
        with _read_database(scratch, deadline):
            pass
        os.link(scratch, destination)
    except FileExistsError:
        raise ReleaseError("release_database_snapshot_exists") from None
    except (OSError, sqlite3.Error):
        raise ReleaseError("release_database_backup_failed") from None
    finally:
        if scratch is not None:
            with contextlib.suppress(OSError):
                scratch.unlink(missing_ok=True)


def _identifier(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _rows_query(db: sqlite3.Connection, name: str, without_rowid: int) -> str:
    table = _identifier(name)
    columns = db.execute("SELECT name, pk FROM pragma_table_xinfo(?)", (name,)).fetchall()
    if without_rowid:
        keys = sorted((pk, column) for column, pk in columns if pk)
        order = ", ".join(_identifier(column) for _, column in keys)
        return f"SELECT * FROM {table} ORDER BY {order}"
    names = {column.lower() for column, _ in columns}
    for alias in ("rowid", "_rowid_", "oid"):
        if alias not in names:
            return f"SELECT {alias}, * FROM {table} ORDER BY {alias}"
    raise ReleaseError("release_database_schema_unsupported")


def _compare_databases(baseline: sqlite3.Connection, trial: sqlite3.Connection) -> None:
    schema = "SELECT type,name,tbl_name,sql FROM sqlite_schema ORDER BY type,name"
    if baseline.execute(schema).fetchall() != trial.execute(schema).fetchall():
        raise ReleaseError("release_database_schema_changed")
    for pragma in ("user_version", "application_id"):
        if baseline.execute(f"PRAGMA {pragma}").fetchone() != trial.execute(f"PRAGMA {pragma}").fetchone():
            raise ReleaseError("release_database_schema_changed")
    for name, kind, without_rowid in baseline.execute(
        "SELECT name,type,wr FROM pragma_table_list WHERE schema='main' AND name!='sqlite_schema'"
    ):
        if kind == "view":
            continue
        if kind != "table":
            raise ReleaseError("release_database_schema_unsupported")
        query = _rows_query(baseline, name, without_rowid)
        for old, new in itertools.zip_longest(baseline.execute(query), trial.execute(query)):
            if old != new or any(type(x) is not type(y) for x, y in zip(old, new)):
                raise ReleaseError("release_database_rows_changed")


def verify_database_compatibility(before: Path, after: Path) -> None:
    """Allow a startup trial only if it preserves the exact schema and persisted rows."""
    before = _absolute(before, "invalid_release_database_path")
    after = _absolute(after, "invalid_release_database_path")
    deadline = time.monotonic() + _DATABASE_TIMEOUT
    try:
        with _read_database(before, deadline) as baseline, _read_database(after, deadline) as trial:
            if before.samefile(after):
                raise ReleaseError("invalid_release_trial_binding")
            _compare_databases(baseline, trial)
    except (OSError, sqlite3.Error):
        raise ReleaseError("release_database_check_failed") from None


# These definitions belong to the installed launcher. SQLite preserves DDL text,
# including SQLAlchemy's column separators, in sqlite_schema.
_PUBLISHING_TABLES = {
    "publish_approvals": (
        "image_id INTEGER NOT NULL", "approved_at DATETIME NOT NULL",
        "approved_via VARCHAR(32) NOT NULL", "PRIMARY KEY (image_id)",
        "FOREIGN KEY(image_id) REFERENCES generated_images (id)",
    ),
    "publish_batches": (
        "id INTEGER NOT NULL", "name VARCHAR(256)", "status VARCHAR(16) NOT NULL",
        "queue_position INTEGER", "tier_override VARCHAR(128)", "post_url VARCHAR(512)",
        "published_at DATETIME", "last_error_code VARCHAR(64)", "created_at DATETIME NOT NULL",
        "updated_at DATETIME NOT NULL", "PRIMARY KEY (id)",
    ),
    "publish_batch_members": (
        "image_id INTEGER NOT NULL", "batch_id INTEGER NOT NULL", "position INTEGER NOT NULL",
        "PRIMARY KEY (image_id)", "FOREIGN KEY(image_id) REFERENCES generated_images (id)",
        "FOREIGN KEY(batch_id) REFERENCES publish_batches (id)",
    ),
    "publish_settings": (
        "id INTEGER NOT NULL", "publish_time VARCHAR(5) NOT NULL", "default_tier VARCHAR(128)",
        "min_images INTEGER NOT NULL", "max_images INTEGER NOT NULL", "paused BOOLEAN NOT NULL",
        "active_attempt_id INTEGER", "PRIMARY KEY (id)",
    ),
    "publish_attempts": (
        "id INTEGER NOT NULL", "batch_id INTEGER", "started_at DATETIME NOT NULL",
        "finished_at DATETIME", "outcome VARCHAR(32)", "error_code VARCHAR(64)",
        "post_url VARCHAR(512)", "draft_url VARCHAR(512)", "notified_at DATETIME",
        "claimed_tier VARCHAR(128)", "published_at DATETIME", "resolved_published BOOLEAN",
        "PRIMARY KEY (id)", "FOREIGN KEY(batch_id) REFERENCES publish_batches (id)",
    ),
}
_PUBLISHING_INDEXES = {
    f"ix_{table}_{column}": f"{table} ({column})"
    for table, column in (
        ("publish_batches", "id"), ("publish_batches", "status"),
        ("publish_batch_members", "batch_id"), ("publish_attempts", "id"),
        ("publish_attempts", "batch_id"),
    )
}
_SERIES_TABLES = {
    "series_imports": (
        "id VARCHAR(32) NOT NULL", "sha256 VARCHAR(64) NOT NULL", "sheet VARCHAR(128) NOT NULL",
        "created_at DATETIME NOT NULL", "active BOOLEAN", "accepted INTEGER",
        "PRIMARY KEY (id)", "UNIQUE (active)",
    ),
    "series_entries": (
        "id INTEGER NOT NULL", "import_id VARCHAR(32) NOT NULL", "source_row INTEGER",
        "original_e TEXT", "a TEXT NOT NULL", "b TEXT NOT NULL", "c TEXT NOT NULL",
        "d TEXT NOT NULL", "e TEXT NOT NULL", "revision INTEGER NOT NULL",
        "deleted BOOLEAN NOT NULL", "PRIMARY KEY (id)", "UNIQUE (import_id, source_row)",
        "FOREIGN KEY(import_id) REFERENCES series_imports (id)",
    ),
    "series_entry_revisions": (
        "entry_id INTEGER NOT NULL", "revision INTEGER NOT NULL", "snapshot TEXT NOT NULL",
        "PRIMARY KEY (entry_id, revision)", "FOREIGN KEY(entry_id) REFERENCES series_entries (id)",
    ),
    "series_runs": (
        "id INTEGER NOT NULL", "request_key VARCHAR(128) NOT NULL", "request_hash VARCHAR(64) NOT NULL",
        "subject TEXT NOT NULL", "recipe_id TEXT NOT NULL", "recipe JSON NOT NULL",
        "binding JSON NOT NULL", "paused BOOLEAN NOT NULL", "error TEXT",
        "PRIMARY KEY (id)", "UNIQUE (request_key)",
    ),
    "series_items": (
        "id INTEGER NOT NULL", "run_id INTEGER NOT NULL", "position INTEGER NOT NULL",
        "entry JSON NOT NULL", "seed VARCHAR(20) NOT NULL", "status VARCHAR(24) NOT NULL",
        "job_id VARCHAR(36)", "error TEXT", "PRIMARY KEY (id)", "UNIQUE (run_id, position)",
        "FOREIGN KEY(run_id) REFERENCES series_runs (id)", "UNIQUE (job_id)",
    ),
    "series_attempts": (
        "job_id VARCHAR(36) NOT NULL", "item_id INTEGER NOT NULL", "slot INTEGER",
        "state VARCHAR(24) NOT NULL", "prompt_id TEXT", "workflow JSON", "source JSON",
        "image_id INTEGER", "artifact_id INTEGER", "png_sha256 VARCHAR(64)", "source_node TEXT",
        "error TEXT", "PRIMARY KEY (job_id)", "FOREIGN KEY(item_id) REFERENCES series_items (id)",
        "UNIQUE (slot)", "UNIQUE (prompt_id)", "UNIQUE (image_id)",
        "FOREIGN KEY(image_id) REFERENCES generated_images (id)", "UNIQUE (artifact_id)",
        "FOREIGN KEY(artifact_id) REFERENCES generated_artifacts (id)",
    ),
}
_SERIES_INDEXES = {
    "ix_series_groups": "series_entries (import_id, deleted, b, c, d, a)",
    "ix_series_pairs": "series_entries (import_id, deleted, a, c)",
    "ix_series_items_status": "series_items (status)",
    "ix_series_attempts_item_id": "series_attempts (item_id)",
}


_DISCORD_SERIES_TABLES = {
    "series_presets": (
        "id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT", "name VARCHAR(60) NOT NULL",
        "revision INTEGER NOT NULL", "recipe_id TEXT NOT NULL", "selection JSON",
        "images_per_group INTEGER NOT NULL", "discord_enabled BOOLEAN NOT NULL", "UNIQUE (name)",
    ),
    "discord_series": (
        "run_id INTEGER NOT NULL", "scope VARCHAR(64) NOT NULL", "settings JSON NOT NULL",
        "notified BOOLEAN NOT NULL", "notification_revision INTEGER NOT NULL", "PRIMARY KEY (run_id)",
        "FOREIGN KEY(run_id) REFERENCES series_runs (id)",
    ),
}
_DISCORD_SERIES_INDEXES = {"ix_discord_series_scope": "discord_series (scope)"}


def _apply_ddl(db: sqlite3.Connection, tables: dict, indexes: dict) -> None:
    statements = {}
    for name, columns in tables.items():
        body = ", \n\t".join(columns)
        statements[name] = f"CREATE TABLE {name} (\n\t{body}\n)"
    for name, definition in indexes.items():
        statements[name] = f"CREATE INDEX {name} ON {definition}"

    # SQLite creates indexes with NULL SQL for constraints already verified in
    # the table DDL. All explicit objects on these tables must match exactly.
    existing = [
        (name, sql) for name, owner, sql in db.execute("SELECT name,tbl_name,sql FROM sqlite_schema WHERE sql IS NOT NULL")
        if name.lower() in statements or owner.lower() in tables
    ]
    if existing:
        if sorted(existing) != sorted(statements.items()):
            raise ReleaseError("release_migration_schema_conflict")
        return
    for statement in statements.values():
        db.execute(statement)


def apply_approved_migration(before: Path, target: Path, migration_id: str) -> None:
    """Check the snapshot and add the approved objects under one SQLite write lock."""
    if migration_id == PUBLISHING_MIGRATION:
        tables, indexes = _PUBLISHING_TABLES, _PUBLISHING_INDEXES
    elif migration_id == SERIES_MIGRATION:
        tables, indexes = _SERIES_TABLES, _SERIES_INDEXES
    elif migration_id == DISCORD_SERIES_MIGRATION:
        tables, indexes = _DISCORD_SERIES_TABLES, _DISCORD_SERIES_INDEXES
    else:
        raise ReleaseError("release_migration_unknown")
    before = _absolute(before, "invalid_release_database_path")
    target = _absolute(target, "invalid_release_database_path")
    deadline = time.monotonic() + _DATABASE_TIMEOUT
    try:
        if before.samefile(target):
            raise ReleaseError("invalid_release_trial_binding")
        with _read_database(before, deadline) as baseline, contextlib.closing(
            sqlite3.connect(target.as_uri() + "?mode=rw", uri=True, timeout=5)
        ) as db, db:
            db.set_progress_handler(lambda: int(time.monotonic() >= deadline), 10_000)
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("BEGIN IMMEDIATE")
            if db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                raise ReleaseError("release_database_invalid")
            _compare_databases(baseline, db)
            _apply_ddl(db, tables, indexes)
    except (OSError, sqlite3.Error):
        raise ReleaseError("release_migration_failed") from None
