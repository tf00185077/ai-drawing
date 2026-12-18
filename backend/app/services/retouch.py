"""Immutable private sources, presets, retouch versions and publishing choices."""
import hashlib
import json
import os
import re
import shutil
from functools import lru_cache
from pathlib import Path
from uuid import uuid4

from PIL import Image
from sqlalchemy import select

from app.config import get_settings
from app.db.models import GeneratedImage, PublishApproval, PublishBatch, PublishBatchMember
from app.db.retouch import RetouchJob, RetouchState
from app.services import publishing_inventory as fs
from app.services import retouch_render as renderer

ASSETS = {"mask_id": "mask", "reference_id": "reference", "background_id": "background", "lut_id": "lut"}
BUILTINS = {
    "publishing": ("發布用 4K", {}),
    "faithful": ("原圖保真", {"ai": 0, "saturation": 100}),
    "light": ("輕度精修", {"ai": 30, "sharpen": 3, "saturation": 102}),
    "standard": ("標準", {"ai": 65, "saturation": 105}),
    "hd": ("高畫質", {"ai": 90, "sharpen": 5}),
    "strong": ("超清晰", {"ai": 100, "sharpen": 10}),
    "soft": ("柔和", {"ai": 62, "sharpen": 0, "soft_focus": 12}),
    "vivid": ("鮮豔", {"look": "vivid", "contrast": 105}),
    "cinematic": ("電影光影", {"look": "cinematic"}),
    "restore": ("舊圖修復", {"denoise": 20, "ai": 90, "saturation": 100}),
}


def storage(*parts: str) -> Path:
    gallery = Path(get_settings().gallery_dir).absolute()
    root = gallery.parent / ".retouch"
    if root == gallery or any(not fs.safe_component(p) or p in (".", "..") for p in parts):
        raise ValueError("Unsafe retouch storage path.")
    for watched in get_settings().watch_dirs.split(","):
        if watched.strip() and root.is_relative_to(Path(watched.strip()).absolute()):
            raise ValueError("Retouch storage overlaps a watched folder.")
    return fs.checked(root, root.joinpath(*parts))


def fingerprint(data) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True, allow_nan=False,
                                     separators=(",", ":")).encode()).hexdigest()


def source_path(db, image_id: int, source: str) -> Path:
    if source == "working":
        from app.services.retouch_folders import working_path
        path = working_path(db, image_id)
        if path is not None:
            return path
        if db.get(PublishApproval, image_id):
            raise ValueError("The approved working file is unavailable.")
    elif source != "original":
        version = db.get(RetouchJob, source)
        if not version or version.image_id != image_id or version.preview:
            raise ValueError("Invalid source version.")
        return job_path(version)
    original = db.get(GeneratedImage, image_id)
    if not original:
        raise ValueError("Gallery source not found.")
    return fs.original(image_id, original.image_path)


def assets_for(settings: dict) -> dict[str, Path]:
    assets = {}
    for key, kind in ASSETS.items():
        token = settings.get(key)
        if not token:
            continue
        if not isinstance(token, str) or not re.fullmatch("[0-9a-f]{64}", token):
            raise ValueError("Invalid asset ID.")
        path = storage("assets", kind, token)
        if not path.is_file() or fs.digest(path) != token:
            raise ValueError("The selected asset is missing or has changed.")
        assets[key] = path
    return assets


def render_key(path_sha: str, settings: dict) -> str:
    normalized = renderer.normalize(settings)
    return fingerprint([path_sha, normalized, renderer.identity(normalized)])


def get_preset(db, id: str, revision: int | None = None) -> dict:
    if id in BUILTINS and revision in (None, 1):
        name, values = BUILTINS[id]
        return dict(id=id, name=name, revision=1, settings=renderer.normalize(values), builtin=True)
    record = db.get(RetouchState, f"preset:{id}" if revision is None else f"preset-v:{id}:{revision}")
    if not record:
        raise ValueError("Preset version not found.")
    return record.value


def presets(db) -> list[dict]:
    return [get_preset(db, key) for key in BUILTINS] + list(db.scalars(
        select(RetouchState.value).where(RetouchState.key.startswith("preset-v:"))
        .order_by(RetouchState.value["id"].as_string(), RetouchState.value["revision"].as_integer().desc())
    ))


def put_state(db, key, value, expected=None):
    row = db.get(RetouchState, key)
    revision = row.revision if row else 0
    if expected is not None and expected != revision:
        raise ValueError("This selection has changed. Reload before saving.")
    if not row:
        row = RetouchState(key=key)
        db.add(row)
    row.revision, row.value = revision + 1, value
    db.flush()
    return row.revision


def save_preset(db, data) -> dict:
    name = data.name.strip()
    if not name or data.id in BUILTINS or bool(data.id) != bool(data.revision):
        raise ValueError("Give the preset a name. Copy a built-in preset before editing.")
    settings = renderer.normalize(data.settings)
    if settings.get("mask_id"):
        raise ValueError("A painted mask belongs to this image. Remove it to save a reusable preset.")
    assets_for(settings)
    key = data.id or uuid4().hex
    version = (data.revision or 0) + 1
    info = dict(id=key, revision=version, settings=settings, name=name, builtin=False)
    put_state(db, f"preset:{key}", info, version - 1)
    put_state(db, f"preset-v:{key}:{version}", info, 0)
    return info


def output_path(job) -> Path:
    ext = "png" if job.provenance.get("crop") else job.settings["format"]
    return storage("versions", job.output_hash + "." + ext)


class DamagedOutput(ValueError):
    """A completed version has lost its bytes. Other storage errors stay blocking."""


@lru_cache(maxsize=1024)
def _scan_digest(path: Path, signature: tuple) -> str:
    # Only the periodic inventory scan may reuse a check for unchanged bytes.
    return fs.digest(path)


def job_path(job, *, background_scan=False) -> Path:
    if job.status != "completed" or not job.output_hash:
        raise ValueError("Wait for a completed version.")
    path = output_path(job)
    try:
        sig = fs.signature(path)
        digest = _scan_digest(path, sig) if background_scan else fs.digest(path)
        if digest != job.output_hash:
            if not background_scan:
                _scan_digest.cache_clear()
            raise DamagedOutput("Retouch delivery has changed.")
    except FileNotFoundError as exc:
        raise DamagedOutput("Retouch delivery is missing.") from exc
    return path


def job_url(job) -> str:
    return f"/api/retouch/jobs/{job.id}/file"


def snapshot(path: Path) -> tuple[str, Path]:
    sig = fs.signature(path)
    with Image.open(path, formats=("PNG", "JPEG", "WEBP")) as im:
        if getattr(im, "is_animated", False) or im.width * im.height > 70_000_000:
            raise ValueError("Select one still image up to 70 megapixels.")
        im.verify()
    sha = fs.digest(path)
    dest = storage("sources", sha)
    if dest.exists():
        if fs.digest(dest) != sha:
            raise ValueError("Cached source has changed.")
    else:
        dest.parent.mkdir(parents=True, exist_ok=True)
        staged = dest.with_name(uuid4().hex)
        if fs.copy_bytes(path, staged) != sha:
            raise ValueError("Source changed during retouch admission.")
        os.replace(staged, dest)
    if fs.signature(path) != sig:
        raise ValueError("Source changed during retouch admission.")
    return sha, dest


def enqueue(db, *, path, image_id, settings, run_id, source, priority=30, preview=False,
            root_hash=None, crop=None, preset=None, expected_hash=None):
    settings = renderer.normalize(settings)
    assets_for(settings)
    sha, frozen = snapshot(path)
    if expected_hash and expected_hash != sha:
        raise ValueError("The source changed. Reload it before applying these edits.")
    with Image.open(frozen) as image:
        orientation = image.getexif().get(274, 1)
        dims = image.size[::-1] if orientation in (5, 6, 7, 8) else image.size
        provenance = dict(source_width=dims[0], source_height=dims[1], orientation=orientation,
                          preset=preset, crop=crop, original_size=list(image.size))
        renderer.output_size(dims, settings)
    identity = render_key(sha, settings)
    if crop:
        identity = fingerprint([identity, crop])
    automatic = run_id.startswith("auto-")
    matches = select(RetouchJob).filter_by(render_key=identity, image_id=image_id, preview=preview)
    cached = db.scalar(matches.where(RetouchJob.status == "completed").order_by(RetouchJob.created_at.desc()))
    if cached:
        try:
            job_path(cached)
        except ValueError:
            cached = None
    if automatic:
        existing = cached or db.scalar(matches.where(
            RetouchJob.run_id.startswith("auto-"), RetouchJob.status.notin_(("superseded", "canceled", "completed"))
        ).order_by(RetouchJob.created_at.desc()))
        if existing:
            return existing
    row = RetouchJob(id=uuid4().hex, image_id=image_id, run_id=run_id, source=source,
                     source_hash=sha, root_hash=root_hash or sha, render_key=identity,
                     settings=settings, priority=priority, preview=preview, status="queued",
                     provenance=provenance)
    if cached:
        row.output_hash, row.width, row.height = cached.output_hash, cached.width, cached.height
        row.provenance["reused_job_id"] = cached.id
        row.tile_results = list(cached.tile_results)
        row.status = "completed"
    db.add(row)
    db.flush()
    return row


def retry_job(db, job):
    if job.status != "failed":
        raise ValueError("Only a confirmed failure can be retried.")
    job.status = "queued"
    job.tile_index, job.tile_results = 0, []
    job.error = job.attempt = job.prompt_id = None
    db.flush()


def bind_approval(db, image_id):
    row = db.get(RetouchState, f"pin:{image_id}")
    if row and row.value["approval"] == "next":
        row.value = {**row.value, "approval": db.get(PublishApproval, image_id).revision}
        row.revision += 1
        db.flush()


def get_pin(db, image_id, approval_revision, sha):
    pin = db.get(RetouchState, f"pin:{image_id}")
    if not pin or pin.value["approval"] != approval_revision:
        return None
    if sha != pin.value["sha"]:
        raise ValueError("The pinned source changed. Select a new publishing version.")
    job = db.get(RetouchJob, pin.value["job_id"])
    if not job or job.image_id != image_id or job.preview:
        raise ValueError("The pinned version is unavailable.")
    return job


def pin_token(db, image_id):
    approval = db.get(PublishApproval, image_id)
    pin = db.get(RetouchState, f"pin:{image_id}")
    return fingerprint([image_id, bool(approval), approval.revision if approval else None,
                        pin.revision if pin else None, pin.value if pin else None])


def set_pin(db, image_id, job_id, *, allow_pending=False):
    from app.services import publishing
    from app.db.models import PublishSettings
    approval = db.get(PublishApproval, image_id)
    member = db.get(PublishBatchMember, image_id)
    settings = db.get(PublishSettings, 1)
    if job_id and (not publishing.folders_enabled(db) or
                   (approval and not (settings and settings.folders_activated))):
        raise ValueError("Activate publishing folders before choosing a delivery.")
    if member:
        batch = db.get(PublishBatch, member.batch_id)
        if batch.status not in publishing.EDITABLE or batch.post_url:
            raise ValueError("Resolve the existing publishing attempt before changing its delivery.")
    key = f"pin:{image_id}"
    if not job_id:
        old = db.get(RetouchState, key)
        if old:
            db.delete(old)
    else:
        job = db.get(RetouchJob, job_id)
        if not job or job.image_id != image_id or job.preview:
            raise ValueError("Only a saved version of this image can be published.")
        if not allow_pending or job.status == "completed":
            job_path(job)
        current = source_path(db, image_id, "working" if approval else "original")
        if fs.digest(current) != job.root_hash:
            raise ValueError("Working copy changed. Retouch it before selecting a version.")
        put_state(db, key, dict(job_id=job.id, sha=job.root_hash,
                                approval=approval.revision if approval else "next"))
    if member:
        batch.working_revision = (batch.working_revision or 0) + 1
    db.flush()


def space_for(size):
    base = storage()
    base.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(base).free < size + 256 * 1024 * 1024:
        raise ValueError("Free more space for retouch files.")
