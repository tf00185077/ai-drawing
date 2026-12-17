"""Run from backend with python -m app.services.publishing_backfill [--activate]."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import get_settings as get_app_settings
from app.db import database
from app.db.models import (
    GeneratedImage, PublishApproval, PublishAttempt, PublishBatch, PublishBatchMember, PublishSettings,
    PublishUpload,
)
from app.services.publishing import get_settings
from app.services.publishing_inventory import (
    POOL, POSTED, PRIVATE, WORK, FolderError, Inventory, batch_name, checked, conflict,
    digest, original, publishing_root, reserve, safe_errors,
)


def _inventory(db: Session, stage):
    batches = db.query(PublishBatch).order_by(PublishBatch.id).all()
    directories = {None: stage / WORK / POOL}
    for batch in batches:
        published = batch.status == "published"
        name = batch_name(batch.id, batch.name, batch.published_at if published else None)
        directories[batch.id] = stage / (POSTED if published else WORK) / name
    members = {m.image_id: m for m in db.query(PublishBatchMember)}
    sources = {}
    missing = []
    for approval, locator in db.query(PublishApproval, GeneratedImage.image_path).outerjoin(
        GeneratedImage, GeneratedImage.id == PublishApproval.image_id
    ).order_by(PublishApproval.image_id):
        image_id = approval.image_id
        member = members.pop(image_id, None)
        try:
            src = original(image_id, locator)
        except FolderError:
            missing.append(image_id)
            continue
        directory = directories[member.batch_id if member else None]
        prefix = f"{member.position:03d}_" if member else ""
        destination = directory / f"{prefix}{image_id}{src.suffix.lower()}"
        sources[destination] = (src, approval.revision, member.revision if member else None, str(image_id))
    if members:
        raise FolderError("folder_conflict", "Resolve batch members without an approval before activation.")
    if missing:
        raise FolderError("image_file_missing", f"Restore Gallery originals for image IDs {missing}.")
    attempts = db.query(PublishAttempt).order_by(PublishAttempt.id).all()
    evidence = [row.attempt_id for row in db.query(PublishUpload)]
    report = {
        "batches": {b.id: b.status for b in batches},
        "approvals": len(sources),
        "reconstructed_batches": [b.id for b in batches if b.status == "published"],
        "drafts": {a.id: a.draft_url for a in attempts if a.draft_url},
        "open_attempts": [a.id for a in attempts if not a.outcome],
        "saved_uploads": evidence,
        "source_bytes": sum(src.stat().st_size for src, *_ in sources.values()),
        "free_bytes": shutil.disk_usage(stage.parent).free,
    }
    version = [
        [(b.id, b.status, b.name, b.working_revision, str(b.published_at)) for b in batches],
        [(dst.relative_to(stage).as_posix(), str(src), approval, assignment)
         for dst, (src, approval, assignment, _) in sources.items()],
    ]
    fingerprint = hashlib.sha256(json.dumps(version).encode()).hexdigest()
    return report, directories, sources, fingerprint


def _verify(inventory, directories, sources):
    stage = inventory.root
    if set(stage.iterdir()) != {stage / WORK, stage / POSTED, stage / PRIVATE}:
        raise conflict()
    actual_dirs = set((stage / WORK).iterdir()) | set((stage / POSTED).iterdir())
    if actual_dirs != set(directories.values()):
        raise conflict()
    actual = {p for folder in actual_dirs for p in checked(stage, folder).iterdir()}
    mapped = {inventory.image_path(record) for record in inventory.images.values()}
    if (actual != sources.keys() or mapped != actual or len(inventory.images) != len(sources)
            or inventory.data["pending"] or len(inventory.batches) != len(directories) - 1):
        raise conflict()
    for key, record in inventory.images.items():
        path = inventory.image_path(record)
        source, revision, _, image_id = sources[path]
        if (revision != record["revision"] or image_id != key
                or digest(path) != record["hash"] or digest(source) != record["hash"]):
            raise conflict()


@safe_errors
def backfill(db: Session, *, activate: bool = False, bind_volume: bool = False) -> dict:
    """Stage, replay and verify, then optionally adopt by a same-volume rename."""
    reserve(db)
    db.expire_all()
    # Fail before constructing a tree if the managed release has not applied its migration.
    activated = db.query(PublishSettings.folders_activated).filter_by(id=1).scalar()
    root = publishing_root(db)
    if bind_volume and root != get_app_settings().volume_publishing_root():
        raise conflict()
    if activated and bind_volume and not get_settings(db).folders_on_gallery_volume:
        raise conflict()
    if activated:
        if not checked(root, root / PRIVATE / "inventory.json").is_file():
            raise conflict()
        live = Inventory(root)
        if not live.data.get("backfill"):
            raise conflict()
        # Never rescan or regenerate live copies as part of a repeated cutover.
        return {"activated": True, "copied": 0, "stage": None}

    recovering = root.exists()
    stage = root if recovering else checked(root.parent, root.with_name(f".{root.name}.staging"))
    stage.parent.mkdir(parents=True, exist_ok=True)
    report, directories, sources, fingerprint = _inventory(db, stage)
    if report["saved_uploads"]:
        raise FolderError("folder_conflict", "Restore the existing upload inventory before attempting cutover.")
    if activate and (report["open_attempts"] or "needs_check" in report["batches"].values()
                     or "publishing" in report["batches"].values()):
        raise FolderError("folder_conflict", "Reconcile open and uncertain attempts before activation.")
    if stage.exists():
        if not checked(stage, stage / PRIVATE / "inventory.json").is_file():
            raise conflict()
        inventory = Inventory(stage)
        if inventory.data.get("backfill") != fingerprint:
            raise conflict()
        if recovering:
            # The rename succeeded before the database commit. The tree is
            # still untrusted and must pass verification without any repairs.
            _verify(inventory, directories, sources)
            if activate:
                get_settings(db).folders_on_gallery_volume = bind_volume
                get_settings(db).folders_activated = True
                db.commit()
            return dict(report, activated=activate, stage=None if activate else str(stage), copied=0)
    else:
        if report["source_bytes"] >= report["free_bytes"]:
            raise FolderError("folder_unavailable", "Free space for all publishing copies before staging.")
        inventory = Inventory(stage, create=True)
        inventory.data["backfill"] = fingerprint
        inventory.save()
    before = len(inventory.images)
    inventory.reconcile(db, historical=True)
    _verify(inventory, directories, sources)
    # Replay must leave every file byte-for-byte identical before adoption.
    inventory.reconcile(db, historical=True)
    _verify(inventory, directories, sources)
    # Keep the reconstruction label and original identities after a later edit
    # replaces the batch's working entry in the inventory.
    inventory.data["historical"] = {
        key: {
            "name": record["name"], "title": record["title"],
            "files": {image["name"]: {"image_id": int(image_id), "hash": image["hash"]}
                      for image_id, image in inventory.images.items() if image["batch"] == key},
        }
        for key, record in inventory.batches.items() if record["archived"]
    }
    inventory.save()
    if activate:
        if root.exists():
            raise conflict()
        get_settings(db).folders_on_gallery_volume = bind_volume
        get_settings(db).folders_activated = True
        db.flush()
        stage.rename(root)
        db.commit()
    return dict(report, activated=activate, stage=None if activate else str(stage),
                copied=len(inventory.images) - before)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--activate", action="store_true", help="Adopt the verified tree at PUBLISHING_DIR.")
    parser.add_argument("--bind-volume", action="store_true",
                        help="Bind the verified AI-Drawing-Publishing directory on the Windows Gallery volume.")
    options = parser.parse_args()
    unavailable = {"error": "database_unavailable",
                   "hint": "Check the existing Backend database and apply the publishing release migration first."}
    if not Path(database.engine.url.database or "").is_file():
        print(json.dumps(unavailable))
        return 1
    with database.SessionLocal() as db:
        try:
            result = backfill(db, activate=options.activate, bind_volume=options.bind_volume)
        except FolderError as exc:
            print(json.dumps({"error": exc.code, "hint": exc.hint}))
            return 1
        except SQLAlchemyError:
            print(json.dumps(unavailable))
            return 1
        print(json.dumps(result, indent=2))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
