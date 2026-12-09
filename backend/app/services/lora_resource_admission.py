"""Admit a publication owned by the native trainer without network access."""
from dataclasses import dataclass
import os
from pathlib import Path

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.db.models import DownloadClaim, DownloadedResource, ResourceRegistrationClaim
from app.schemas.resources import MeasuredEvidence, ResourceMetadata
from app.services.civitai_safe_download import _matches, file_identity
from app.services.download_jobs import claim_keys
from app.services.lora_delivery import digest
from app.services.resource_records import (
    LOCAL_TRAINING_PROVIDER,
    canonical_base_model,
    measured_evidence,
    metadata_for,
    publish_metadata,
    workflow_family,
)


class LoraResourceAdmissionError(ValueError):
    """The publication or its matching base does not have the required proof."""


@dataclass(frozen=True)
class AdmissionFile:
    path: Path
    identity: dict[str, int]
    evidence: MeasuredEvidence

    def require_unchanged(self) -> None:
        if not _matches(self.path, self.identity, single_link=False):
            raise LoraResourceAdmissionError('A verified training or publication file changed after measurement.')


def measure_file(path: Path, expected_sha256: str) -> AdmissionFile:
    """Verify actual bytes and capture the identity before taking SQLite's write lock."""
    try:
        path = path.resolve(strict=True)
        identity = file_identity(path.lstat())
        if not _matches(path, identity, single_link=False):
            raise OSError()
        sha256 = digest(path)
        evidence = measured_evidence(path, identity['size'], sha256)
    except (OSError, RuntimeError, ValueError):
        raise LoraResourceAdmissionError('Verify the recorded base and published LoRA files.') from None
    if sha256 != expected_sha256.lower():
        raise LoraResourceAdmissionError('Check the recorded SHA-256 against the current base and published LoRA files.')
    if (evidence.inode, evidence.mtime_ns) != (identity['ino'], identity['mtime_ns']):
        raise LoraResourceAdmissionError('A verified training or publication file changed after measurement.')
    verified = AdmissionFile(path, identity, evidence)
    verified.require_unchanged()
    return verified


_BASE_ROLE = {'anima': 'diffusion_model', 'sdxl': 'checkpoint'}


def _base_label(db: Session, family: str, checkpoint: AdmissionFile) -> str:
    rows = db.query(DownloadedResource).filter(
        DownloadedResource.resource_type == _BASE_ROLE.get(family),
        DownloadedResource.status.in_(('installed', 'available')),
        func.lower(DownloadedResource.sha256) == checkpoint.evidence.sha256,
    )
    labels = []
    for row in rows:
        try:
            if not row.local_path or Path(row.local_path).resolve(strict=True) != checkpoint.path:
                continue
        except (OSError, RuntimeError, ValueError):
            continue
        label = canonical_base_model(row.metadata_json, row.notes)
        if label and workflow_family(label) == family:
            labels.append(label)
    if len(labels) != 1:
        raise LoraResourceAdmissionError('Choose one installed base resource matching the training file, SHA-256, and model family.')
    return labels[0]


def _existing_publication(db: Session, source: str, target: Path) -> DownloadedResource | None:
    target_key = os.path.normcase(str(target))
    rows = db.query(DownloadedResource.id, DownloadedResource.source_url, DownloadedResource.local_path).filter(
        or_(DownloadedResource.source_url == source, DownloadedResource.local_path.is_not(None)),
    )
    matches = [
        row.id for row in rows
        if row.source_url == source or (row.local_path and os.path.normcase(os.path.realpath(row.local_path)) == target_key)
    ]
    if len(matches) > 1:
        raise LoraResourceAdmissionError('Inspect the resource records that claim this job or publication path.')
    return db.get(DownloadedResource, matches[0]) if matches else None


def admit_trained_lora(
    db: Session, *, job_id: str, name: str, trigger: str, family: str,
    checkpoint: AdmissionFile, published: AdmissionFile,
) -> int:
    """Run in the caller's admission lock and SQLite write transaction."""
    source = f'local-training:{job_id}'
    target = str(published.path)
    _, path_claim = claim_keys({}, target)
    if db.get(DownloadClaim, path_claim) or db.get(ResourceRegistrationClaim, path_claim):
        raise LoraResourceAdmissionError('An active resource operation claims the publication path.')

    base_label = _base_label(db, family, checkpoint)
    row = _existing_publication(db, source, published.path)
    if row is None:
        snapshot = ResourceMetadata(
            origin=LOCAL_TRAINING_PROVIDER, base_model=base_label,
            training_job_id=job_id, trigger_words=[trigger],
        )
        row = DownloadedResource(
            provider=LOCAL_TRAINING_PROVIDER, source_url=source, resource_name=name,
            resource_type='lora', status='installed', storage_root='loras', local_path=target,
            sha256=published.evidence.sha256, file_size=published.evidence.size_bytes,
        )
    else:
        snapshot, _ = metadata_for(row)
        if (row.provider != LOCAL_TRAINING_PROVIDER or row.source_url != source
                or row.local_path != target or row.sha256 != published.evidence.sha256
                or row.file_size != published.evidence.size_bytes or row.resource_name != name
                or row.resource_type != 'lora' or row.status != 'installed'
                or not snapshot or snapshot.origin != LOCAL_TRAINING_PROVIDER
                or snapshot.training_job_id != job_id or snapshot.base_model != base_label
                or snapshot.trigger_words != [trigger]):
            raise LoraResourceAdmissionError('An existing record claims this job or publication with conflicting identity.')

    checkpoint.require_unchanged()
    published.require_unchanged()
    publish_metadata(row, snapshot, measured=published.evidence)
    db.add(row)
    db.flush()
    return row.id
