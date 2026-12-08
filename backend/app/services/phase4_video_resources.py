"""Deployment and read-only binding for the local Wan 2.2 / FILM profile."""

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import stat

import httpx
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.core.resources import _split_dirs
from app.db.models import DownloadedResource
from app.schemas.resources import MeasuredEvidence, ResourceMetadata
from app.services.civitai_safe_download import file_identity
from app.services.download_jobs import transaction
from app.services.resource_records import metadata_for, publish_metadata


class Phase4ProfileError(ValueError):
    code = "video_profile_unavailable"

    def __init__(
        self,
        message: str,
        hint: str = "Check the local Phase 4 deployment and ComfyUI inventory.",
    ):
        super().__init__(message)
        self.hint = hint


@dataclass(frozen=True)
class _Asset:
    filename: str
    sha256: str
    directory: str
    provider_path: str
    loader: str
    field: str

    @property
    def setting(self) -> str:
        return f"comfyui_{self.directory}_dir"

    @property
    def source_url(self) -> str:
        return f"https://huggingface.co/Comfy-Org/{self.provider_path}/{self.filename}"

    def error(self, reason: str, hint: str | None = None) -> Phase4ProfileError:
        return Phase4ProfileError(
            f"{self.loader}.{self.field} ({self.filename}) {reason}",
            hint or f"Check {self.setting.upper()}, restore the approved file, and run the Phase 4 resource deployment command.",
        )


_ASSETS = {
    "diffusion_model": _Asset(
        "wan2.2_ti2v_5B_fp16.safetensors",
        "456f901338bd9eadbded3828b819109a9b68e8a525ca5cf8d0049a69fcfeca1e",
        "diffusion_models", "Wan-2.2/resolve/main/split_files/diffusion_models",
        "UNETLoader", "unet_name",
    ),
    "text_encoder": _Asset(
        "umt5_xxl_fp8_e4m3fn_scaled.safetensors",
        "c3355d30191f1f066b26d93fba017ae9809dce6c627dda5f6a66eaa651204f68",
        "text_encoders", "Wan-2.1/resolve/main/split_files/text_encoders",
        "CLIPLoader", "clip_name",
    ),
    "vae": _Asset(
        "wan2.2_vae.safetensors",
        "e40321bd36b9709991dae2530eb4ac303dd168276980d3e9bc4b6e2b75fed156",
        "vae", "Wan-2.2/resolve/main/split_files/vae",
        "VAELoader", "vae_name",
    ),
    "frame_interpolation": _Asset(
        "film_net_fp16.safetensors",
        "f226e51375dc839d4b40e5c3d63da560dd1ea1c962364ec78f5adf2d05db05c0",
        "frame_interpolation", "Frame-Interpolation/resolve/main/frame_interpolation",
        "FrameInterpolationModelLoader", "model_name",
    ),
}

_SHARED_ROOTS_HINT = (
    "Run the Backend and ComfyUI on the same host with shared native model directories. "
    "Align the Backend model directories with ComfyUI's ordered model paths."
)


def _installed_file(asset: _Asset, settings: Settings) -> tuple[Path, dict[str, int]]:
    roots = dict.fromkeys(_split_dirs(getattr(settings, asset.setting)))
    matches = []
    for root in roots:
        path = root / asset.filename
        try:
            info = path.lstat()
        except FileNotFoundError:
            continue
        except OSError:
            raise asset.error("could not be read.") from None
        try:
            resolved = path.resolve(strict=True)
            regular = stat.S_ISREG(info.st_mode)
            if not regular or resolved.name != asset.filename or resolved.parent != root.resolve(strict=True):
                raise asset.error("must be the exact regular file in its configured model directory.")
        except (OSError, RuntimeError):
            raise asset.error("could not be resolved.") from None
        matches.append((path, file_identity(info)))
    if len(matches) != 1:
        raise asset.error("must be present in exactly one configured model directory.")
    return matches[0]


def _first_comfy_model(folders: list, filename: str) -> Path | None:
    """Mirror the first regular file selected by ComfyUI's ordered lookup."""
    for value in folders:
        if not isinstance(value, str):
            raise ValueError("invalid model directory")
        root = Path(value)
        if not root.is_absolute():
            raise ValueError("non-native or relative model directory")
        try:
            root_stat = root.stat()
        except FileNotFoundError:
            # ComfyUI can advertise an optional directory that has never been
            # created. An unavailable volume or broken alias is unverifiable.
            Path(root.anchor).stat()
            if root.is_symlink():
                raise
            continue
        if not stat.S_ISDIR(root_stat.st_mode):
            raise ValueError("invalid model directory")
        candidate = root / filename
        try:
            mode = candidate.stat().st_mode
        except FileNotFoundError:
            continue
        if stat.S_ISREG(mode):
            return candidate
    return None


def verify_phase4_model_roots(settings: Settings, model_folders: object) -> None:
    """Establish that ComfyUI's first matching basename is the Backend's file."""
    if not isinstance(model_folders, list) or any(not isinstance(item, dict) for item in model_folders):
        raise Phase4ProfileError("The local ComfyUI model folders are unavailable.", _SHARED_ROOTS_HINT)
    for asset in _ASSETS.values():
        roots = [item.get("folders") for item in model_folders if item.get("name") == asset.directory]
        if len(roots) != 1 or not isinstance(roots[0], list) or not roots[0]:
            raise asset.error("has no unambiguous ComfyUI model folder list.", _SHARED_ROOTS_HINT)
        expected, _ = _installed_file(asset, settings)
        try:
            selected = _first_comfy_model(roots[0], asset.filename)
            if selected is not None and expected.samefile(selected):
                continue
        except (OSError, ValueError, RuntimeError):
            raise asset.error("has a ComfyUI model path the Backend cannot resolve.", _SHARED_ROOTS_HINT) from None
        raise asset.error("does not resolve to the verified Backend file in ComfyUI.", _SHARED_ROOTS_HINT)


def read_phase4_inventory(comfy, settings: Settings) -> dict:
    """Refresh local ComfyUI node choices and validate the paths behind them."""
    try:
        object_info = comfy.get_object_info(force_refresh=True)
    except (httpx.HTTPError, ValueError):
        object_info = None
    if not isinstance(object_info, dict):
        raise Phase4ProfileError(
            "The local ComfyUI node inventory is unavailable.",
            "Check the configured local ComfyUI service.",
        )
    try:
        model_folders = comfy.get_model_folders()
    except (httpx.HTTPError, ValueError):
        raise Phase4ProfileError("The local ComfyUI model folders are unavailable.", _SHARED_ROOTS_HINT) from None
    verify_phase4_model_roots(settings, model_folders)
    return object_info


def _hash_installed_file(asset: _Asset, settings: Settings) -> tuple[Path, dict[str, int]]:
    path, identity = _installed_file(asset, settings)
    try:
        flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
        flags |= getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        with os.fdopen(os.open(path, flags), "rb", buffering=0) as stream:
            if file_identity(os.fstat(stream.fileno())) != identity:
                raise asset.error("changed before hash verification.")
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
            if file_identity(os.fstat(stream.fileno())) != identity:
                raise asset.error("changed during hash verification.")
    except OSError:
        raise asset.error("could not be read for hash verification.") from None
    if _installed_file(asset, settings) != (path, identity):
        raise asset.error("changed during hash verification.")
    if digest != asset.sha256:
        raise asset.error("does not have the approved SHA-256.")
    return path, identity


def _resource_row(db: Session, role: str, asset: _Asset, path: Path) -> DownloadedResource | None:
    row_type = DownloadedResource
    path_column, local_path = row_type.local_path, str(path)
    if os.name == "nt":
        path_column, local_path = func.lower(func.replace(path_column, "/", "\\")), local_path.lower()
    rows = db.scalars(
        select(row_type)
        .where(or_(
            func.lower(row_type.sha256) == asset.sha256,
            row_type.source_url == asset.source_url,
            and_(row_type.resource_type == role, row_type.resource_name == asset.filename),
            path_column == local_path,
        ))
        .limit(2)
        .execution_options(populate_existing=True)
    ).all()
    if len(rows) > 1:
        raise asset.error(
            "matches multiple resource records.",
            "Resolve the conflicting resource registrations before running the Phase 4 deployment command.",
        )
    if not rows:
        return None
    row = rows[0]
    if (row.resource_type != role or (row.sha256 or "").lower() != asset.sha256
            or row.status not in {"installed", "available"}):
        raise asset.error(
            "has a conflicting resource record.",
            "Resolve the conflicting resource type, status, or hash before running the Phase 4 deployment command.",
        )
    return row


def provision_phase4_resources(db: Session, settings: Settings) -> dict[str, int]:
    """Verify these four installed assets and commit their resource rows together."""
    measured = {role: _hash_installed_file(asset, settings) for role, asset in _ASSETS.items()}
    resource_ids = {}
    # Hash outside the SQLite write transaction. Concurrent deployments must
    # serialize selection of the existing rows before inserting any new ones.
    with transaction(db):
        for role, asset in _ASSETS.items():
            path, identity = measured[role]
            if _installed_file(asset, settings) != (path, identity):
                raise asset.error("changed before resource publication.")
            row = _resource_row(db, role, asset, path)
            if row is None:
                row = DownloadedResource(
                    resource_name=asset.filename, resource_type=role,
                    provider="huggingface", source_url=asset.source_url,
                    sha256=asset.sha256, status="installed",
                )
                snapshot = ResourceMetadata(origin="phase4_profile")
                db.add(row)
            else:
                if row.file_size is not None and row.file_size != identity["size"]:
                    raise asset.error(
                        "has a stored size that conflicts with the verified file.",
                        "Resolve the conflicting resource record before running the Phase 4 deployment command.",
                    )
                snapshot, diagnostics = metadata_for(row)
                if diagnostics:
                    raise asset.error(
                        "has invalid stored resource metadata.",
                        "Repair the resource metadata before running the Phase 4 deployment command.",
                    )
                if snapshot is None:
                    snapshot = ResourceMetadata(origin="phase4_profile")
            row.local_path = str(path)
            row.storage_root = row.storage_root or asset.directory
            row.file_size = identity["size"]
            snapshot.source_evidence["phase4_profile"] = {
                "locator": asset.filename, "source_url": asset.source_url, "file_identity": identity,
            }
            evidence = MeasuredEvidence(
                sha256=asset.sha256, size_bytes=identity["size"],
                mtime_ns=identity["mtime_ns"], inode=identity["ino"],
            )
            publish_metadata(row, snapshot, measured=evidence)
            db.flush()
            resource_ids[role] = row.id
        for role, asset in _ASSETS.items():
            path, identity = measured[role]
            if _installed_file(asset, settings) != (path, identity):
                raise asset.error("changed during resource publication.")
    return resource_ids


def _live_choices(object_info: dict, asset: _Asset) -> list:
    try:
        option = object_info[asset.loader]["input"]["required"][asset.field]
        if isinstance(option[0], list):
            return option[0]
        if option[0] == "COMBO" and isinstance(option[1]["options"], list):
            return option[1]["options"]
    except (KeyError, IndexError, TypeError):
        pass
    return []


def _check_live_choice(object_info: dict, asset: _Asset) -> None:
    if asset.filename not in _live_choices(object_info, asset):
        raise asset.error(
            "is absent from the local ComfyUI loader inventory.",
            f"Check the local {asset.loader} node and its model directory, then refresh or restart ComfyUI.",
        )


def _binding(db: Session, settings: Settings, role: str, asset: _Asset) -> dict:
    path, identity = _installed_file(asset, settings)
    row = _resource_row(db, role, asset, path)
    if row is None or not row.local_path or Path(row.local_path) != path:
        raise asset.error("has no resource record for this installation.")
    snapshot, _ = metadata_for(row)
    evidence = snapshot.verification if snapshot else None
    if (evidence is None or evidence.sha256 != asset.sha256
            or evidence.size_bytes != row.file_size
            or (evidence.size_bytes, evidence.mtime_ns, evidence.inode) != (
                identity["size"], identity["mtime_ns"], identity["ino"]
            )):
        raise asset.error("has no current verified file evidence.")
    deployed = snapshot.source_evidence.get("phase4_profile")
    if (deployed is not None or snapshot.origin == "phase4_profile") and (
        not isinstance(deployed, dict) or deployed.get("file_identity") != identity
        or deployed.get("locator") != asset.filename or deployed.get("source_url") != asset.source_url
    ):
        raise asset.error("has changed since deployment.")
    # The revision detects relevant record updates without publishing internal
    # paths, original provider locators, or private metadata into a queued job.
    revision = hashlib.sha256(json.dumps([
        row.local_path, row.resource_name, row.resource_type, row.storage_root,
        row.status, row.file_size, row.provider, row.source_url, row.metadata_json,
    ]).encode()).hexdigest()
    return {
        "resource_id": row.id, "locator": asset.filename, "sha256": asset.sha256,
        "file_identity": identity, "resource_revision": revision,
    }


def bind_phase4_resources(db: Session, settings: Settings, object_info: dict) -> dict[str, dict]:
    """Verify a fixed loader choice and installed resource record for each role."""
    bindings = {}
    for role, asset in _ASSETS.items():
        _check_live_choice(object_info, asset)
        bindings[role] = _binding(db, settings, role, asset)
    return bindings


def verify_phase4_bindings(
    db: Session, settings: Settings, bindings: dict[str, dict], *, object_info: dict | None = None,
) -> None:
    """Recheck the same approved records and file evidence immediately before dispatch."""
    if not isinstance(bindings, dict) or set(bindings) != set(_ASSETS):
        raise Phase4ProfileError(
            "This job is missing a complete Phase 4 resource binding.",
            "Submit a new job after Phase 4 resource deployment succeeds.",
        )
    for role, asset in _ASSETS.items():
        if object_info is not None:
            _check_live_choice(object_info, asset)
        if bindings[role] != _binding(db, settings, role, asset):
            raise asset.error(
                "changed after this job was queued.",
                "Check the Phase 4 deployment and submit a new video job.",
            )


if __name__ == "__main__":
    from argparse import ArgumentParser

    from app.config import get_settings
    from app.db.database import SessionLocal

    ArgumentParser(description="Verify and register the four installed Phase 4 video resources.").parse_args()
    try:
        with SessionLocal() as session:
            print(json.dumps(provision_phase4_resources(session, get_settings())))
    except Phase4ProfileError as exc:
        raise SystemExit(f"{exc.code}: {exc} {exc.hint}") from None
