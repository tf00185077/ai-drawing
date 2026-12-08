"""Admission for an owned publication and its exact training base."""
import hashlib

import pytest
from sqlalchemy import text

from app.db import database
from app.db.models import DownloadedResource
from app.services.resource_records import project_resource, resource_admission


@pytest.fixture
def publication(tmp_path):
    checkpoint = tmp_path / 'anima.safetensors'
    checkpoint.write_bytes(b'base model')
    published = tmp_path / 'AI-Drawing' / 'Portrait Study__20261208' / 'Portrait Study.safetensors'
    published.parent.mkdir(parents=True)
    published.write_bytes(b'published lora')
    return checkpoint, published


def add_base(db, checkpoint, label='Anima', *, sha256=None):
    from app.schemas.resources import ResourceMetadata
    from app.services.resource_records import publish_metadata

    resource = DownloadedResource(
        provider='civitai', source_url='', resource_name=checkpoint.name,
        resource_type='diffusion_model', status='installed', local_path=str(checkpoint),
        sha256=sha256 or hashlib.sha256(checkpoint.read_bytes()).hexdigest(),
    )
    publish_metadata(resource, ResourceMetadata(origin='civitai_provider', base_model=label))
    db.add(resource)
    db.commit()
    return resource


def prepared_admission(publication):
    from app.services.lora_resource_admission import measure_file

    checkpoint, published = publication
    return {
        'job_id': '913de60a-1ca6-4459-ab17-13a87bb30cd4',
        'name': 'Portrait Study',
        'trigger': 'portrait_subject',
        'family': 'anima',
        'checkpoint': measure_file(checkpoint, hashlib.sha256(checkpoint.read_bytes()).hexdigest()),
        'published': measure_file(published, hashlib.sha256(published.read_bytes()).hexdigest()),
    }


def admit(db, prepared):
    from app.services.lora_resource_admission import admit_trained_lora

    with resource_admission:
        db.execute(text('BEGIN IMMEDIATE'))
        try:
            result = admit_trained_lora(db, **prepared)
            db.commit()
        except Exception:
            db.rollback()
            raise
    return result


def test_admits_one_verified_resource_for_the_same_job(publication):
    checkpoint, published = publication
    prepared = prepared_admission(publication)
    other = checkpoint.with_name('other-anima.safetensors')
    other.write_bytes(checkpoint.read_bytes())
    with database.SessionLocal() as db:
        add_base(db, other)
        add_base(db, checkpoint)
        resource_id = admit(db, prepared)
        assert admit(db, prepared) == resource_id
        assert db.query(DownloadedResource).count() == 3

        resource = db.get(DownloadedResource, resource_id)
        item = project_resource(resource)
        assert resource.source_url == f"local-training:{prepared['job_id']}"
        assert item.resource_name == 'Portrait Study' and item.provider == 'local_training'
        assert item.status == 'installed' and item.resource_type == 'lora'
        assert item.training_job_id == prepared['job_id'] and item.metadata_origin == 'local_training'
        assert item.base_model == 'Anima' and item.trigger_words == ['portrait_subject']
        assert item.local_path == str(published) and item.sha256_verified is True
        assert item.sha256 == hashlib.sha256(published.read_bytes()).hexdigest()
        assert all(value is None for value in (item.source_url, item.model_id, item.version_id, item.civitai_file_id, item.air))
        assert 'missing_provider_identity' not in {entry.code for entry in item.diagnostics}


def test_refuses_a_publication_path_already_claimed_by_another_row(publication):
    from app.services.lora_resource_admission import LoraResourceAdmissionError

    checkpoint, published = publication
    prepared = prepared_admission(publication)
    with database.SessionLocal() as db:
        add_base(db, checkpoint)
        other = DownloadedResource(
            resource_name='Existing record', resource_type='lora', status='installed', provider='civitai',
            source_url='https://civitai.com/models/2?modelVersionId=3', local_path=str(published),
        )
        db.add(other)
        db.commit()

        with pytest.raises(LoraResourceAdmissionError):
            admit(db, prepared)

        assert db.query(DownloadedResource).count() == 2
        assert other.resource_name == 'Existing record' and other.provider == 'civitai'
        assert published.read_bytes() == b'published lora'


def test_refuses_bytes_changed_since_publication_measurement(publication):
    from app.services.lora_resource_admission import LoraResourceAdmissionError

    checkpoint, published = publication
    prepared = prepared_admission(publication)
    published.write_bytes(b'changed after measurement')
    with database.SessionLocal() as db:
        add_base(db, checkpoint)

        with pytest.raises(LoraResourceAdmissionError):
            admit(db, prepared)

        assert db.query(DownloadedResource).count() == 1


def test_refuses_a_base_resource_with_conflicting_hash(publication):
    from app.services.lora_resource_admission import LoraResourceAdmissionError

    checkpoint, _ = publication
    prepared = prepared_admission(publication)
    with database.SessionLocal() as db:
        add_base(db, checkpoint, sha256='f' * 64)

        with pytest.raises(LoraResourceAdmissionError):
            admit(db, prepared)

        assert db.query(DownloadedResource).count() == 1
