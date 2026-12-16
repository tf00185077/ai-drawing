import contextlib
import importlib
import sqlite3
from pathlib import Path

import pytest


@pytest.fixture
def trial(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]))
    return importlib.import_module("release_trial")


@pytest.fixture
def publishing(trial):
    definition = Path(__file__).resolve().parents[1] / "migrations" / "phase10-publishing-v1.json"
    return trial.parse_migration(definition.stem, definition.read_bytes())


def database(path):
    with contextlib.closing(sqlite3.connect(path)) as db:
        db.executescript("""
            CREATE TABLE gallery (id INTEGER PRIMARY KEY, caption);
            CREATE TABLE generated_images (id INTEGER PRIMARY KEY);
            INSERT INTO gallery VALUES (1, 'preserved');
            CREATE TABLE assets (name TEXT PRIMARY KEY, digest) WITHOUT ROWID;
            INSERT INTO assets VALUES ('example', x'C101');
        """)
    return path


@pytest.fixture
def production(tmp_path):
    persistent = tmp_path / "persistent"
    persistent.mkdir()
    live_database = database(persistent / "production.db")
    source = tmp_path / "incumbent" / "backend"
    candidate = tmp_path / "candidate"
    for cwd in (source, candidate / "backend"):
        (cwd / "app").mkdir(parents=True)
        (cwd / "app/main.py").write_text("# staged Backend source\n", encoding="utf-8")
    control = tmp_path / "control"
    control.mkdir()
    runtime = persistent / "python.exe"
    runtime.touch()
    env = {key: str(persistent) for key in (
        "GALLERY_DIR", "OUTPUT_DIR", "PROMPT_LIBRARY_DIR", "LORA_TRAIN_DIR",
        "LORA_TRAIN_LOGS_DIR", "VIDEO_STAGING_DIR", "FILM_WORK_DIR", "COMFYUI_INPUT_DIR",
        "TEMP", "TMP",
    )}
    env.update(DATABASE_URL="sqlite:///" + live_database.as_posix(),
               FILE_DIGEST_CACHE_PATH=str(persistent / "hashes.json"), NVIDIA_WORKER_URL="")
    deployed = {
        "args": [str(runtime), "-s", "-B", "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
                 "--port", "8001", "--no-access-log"],
        "port": 8001, "cwd": str(source), "env": env,
        "required_files": [str(live_database), str(source / "app/main.py")],
        "writable_dirs": [str(persistent), str(source / "workflows"),
                          str(source.parent / "prompt_library/recipes")],
        "hardlink_dirs": [str(persistent)],
    }
    return deployed, candidate, control, live_database


def test_managed_binding_rebases_checkout_without_moving_live_data(trial, production):
    deployed, candidate, control, live_database = production

    binding = trial.binding_config(deployed, candidate, control=control, commit="a" * 40, held=True)

    assert trial.database_path(binding) == live_database
    assert binding["env"]["GALLERY_DIR"] == deployed["env"]["GALLERY_DIR"]
    assert binding["cwd"] == str(candidate / "backend")
    assert binding["required_files"][1] == str(candidate / "backend/app/main.py")
    assert binding["writable_dirs"][-1] == str(candidate / "prompt_library/recipes")
    assert binding["env"]["AI_DRAWING_RELEASE_START_HELD"] == "1"
    assert binding["args"][-2:] == ["--workers", "1"]
    assert "AI_DRAWING_RELEASE_START_HELD" not in deployed["env"]


def test_candidate_trial_requires_own_held_port_and_database(trial, production):
    deployed, candidate, control, live_database = production
    copied = database(control / "candidate.db")

    binding = trial.binding_config(deployed, candidate, control=control, commit="a" * 40,
                                   held=True, database=copied, port=9021)

    assert trial.database_path(binding) == copied
    assert binding["port"] == 9021
    assert binding["required_files"][0] == str(copied)
    for invalid in ({"held": False, "database": copied, "port": 9021},
                    {"held": True, "database": copied, "port": 8001},
                    {"held": True, "database": live_database, "port": 9021}):
        with pytest.raises(trial.ReleaseError, match="invalid_release_trial_binding"):
            trial.binding_config(deployed, candidate, control=control, commit="a" * 40, **invalid)


def test_snapshot_preserves_data_and_refuses_to_replace_evidence(trial, tmp_path):
    live = database(tmp_path / "live.db")
    backup = tmp_path / "backup.db"
    trial.snapshot_database(live, backup)
    trial.verify_database_compatibility(live, backup)

    with contextlib.closing(sqlite3.connect(live)) as db:
        db.execute("UPDATE gallery SET caption = 'later'")
        db.commit()
    with pytest.raises(trial.ReleaseError, match="release_database_snapshot_exists"):
        trial.snapshot_database(live, backup)
    with contextlib.closing(sqlite3.connect(backup)) as db:
        assert db.execute("SELECT caption FROM gallery").fetchone() == ("preserved",)


@pytest.mark.parametrize(("change", "code"), [
    ("ALTER TABLE gallery ADD COLUMN unknown TEXT", "release_database_schema_changed"),
    ("UPDATE gallery SET caption = 'rewritten'", "release_database_rows_changed"),
])
def test_trial_refuses_unapproved_startup_changes(trial, tmp_path, change, code):
    baseline = database(tmp_path / "baseline.db")
    copied = tmp_path / "changed.db"
    trial.snapshot_database(baseline, copied)
    with contextlib.closing(sqlite3.connect(copied)) as db:
        db.execute(change)
        db.commit()

    with pytest.raises(trial.ReleaseError, match=code):
        trial.verify_database_compatibility(baseline, copied)


@pytest.mark.parametrize(("approval", "rewrite", "error"), [
    (None, False, "release_database_schema_changed"),
    ("phase10-publishing-v1", False, None),
    ("phase10-publishing-v1", True, "release_database_rows_changed"),
])
def test_held_publishing_trial_requires_exact_approval_and_preserves_rows(
    trial, publishing, tmp_path, approval, rewrite, error
):
    from types import SimpleNamespace
    from release_monitor import ReleaseMonitor

    live = database(tmp_path / "live.db")

    def start_candidate(binding, *, held, port, database):
        assert held and database != live
        trial.apply_approved_migration(live, database, publishing)
        if rewrite:
            with contextlib.closing(sqlite3.connect(database)) as db:
                db.execute("UPDATE gallery SET caption='unexpected'")
                db.commit()
        return SimpleNamespace(close=lambda: None)

    monitor = SimpleNamespace(
        store=SimpleNamespace(private=tmp_path),
        hooks=SimpleNamespace(port_lock=lambda port: contextlib.nullcontext()),
        _persisted_idle=lambda: live, _start=start_candidate,
    )
    request = SimpleNamespace(request_id="example", migration_id=approval)
    plan = publishing if approval else None
    if error:
        with pytest.raises(trial.ReleaseError, match=error):
            ReleaseMonitor._trial(monitor, object(), request, plan)
    else:
        before = ReleaseMonitor._trial(monitor, object(), request, plan)
        trial.verify_database_compatibility(before, live)


def test_migration_refuses_drift_after_the_trial_and_partial_additions(trial, publishing, tmp_path):
    live = database(tmp_path / "live.db")
    before = tmp_path / "before.db"
    trial.snapshot_database(live, before)
    with contextlib.closing(sqlite3.connect(live)) as db:
        db.execute("UPDATE gallery SET caption='later'")
        db.commit()
    with pytest.raises(trial.ReleaseError, match="release_database_rows_changed"):
        trial.apply_approved_migration(before, live, publishing)
    with contextlib.closing(sqlite3.connect(live)) as db:
        assert not db.execute("SELECT name FROM sqlite_schema WHERE name LIKE 'publish_%'").fetchall()
        db.execute("CREATE TABLE publish_batches (wrong TEXT)")
    partial = tmp_path / "partial.db"
    trial.snapshot_database(live, partial)
    with pytest.raises(trial.ReleaseError, match="release_migration_schema_conflict"):
        trial.apply_approved_migration(partial, live, publishing)
    trial.verify_database_compatibility(partial, live)
