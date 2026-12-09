"""Verify exact model bytes for ready recipe saves and bounded submits."""

from __future__ import annotations

from pathlib import Path

from app.db.models import DownloadedResource
from app.schemas.resources import ResourceRecord
from app.services.file_digest_cache import cached_sha256_for, sha256_for
from app.services.resource_records import metadata_for


class RecipeResourceError(ValueError):
    def __init__(self, code: str) -> None:
        self.status = 409
        if code == "recipe_resource_unmeasured":
            message = "The selected file has no current SHA-256 evidence."
            hint = "Open the recipe in the Workbench and save it to measure the selected file."
        else:
            message = "A selected resource is missing or does not match the recipe."
            hint = "Restore the recorded file or explicitly rebind to a compatible registered resource."
        self.detail = {"code": code, "message": message, "hint": hint}
        super().__init__(message)


def _identity(path: Path) -> tuple[int, int, int]:
    stat = path.stat()
    return stat.st_size, stat.st_mtime_ns, stat.st_ino


def verify_resource_hash(
    row: DownloadedResource,
    projected: ResourceRecord,
    path: Path,
    *,
    measure: bool,
    expected_sha256: str | None = None,
) -> str:
    """Pin a selected file using its registered digest and current byte evidence."""
    registered = projected.sha256
    mismatch = "recipe_resource_mismatch"
    if not registered or (expected_sha256 is not None and registered != expected_sha256):
        raise RecipeResourceError(mismatch)
    metadata, _ = metadata_for(row)
    verification = metadata.verification if metadata else None
    try:
        before = _identity(path)
        if projected.sha256_verified is True and verification and before == (
            verification.size_bytes,
            verification.mtime_ns,
            verification.inode,
        ):
            return registered

        actual = sha256_for(path) if measure else cached_sha256_for(path)
        if before != _identity(path):
            raise RecipeResourceError(mismatch)
    except (OSError, RuntimeError):
        raise RecipeResourceError(mismatch) from None

    if actual is None:
        raise RecipeResourceError(mismatch if verification else "recipe_resource_unmeasured")
    if actual != registered:
        raise RecipeResourceError(mismatch)
    return actual
