import hashlib

import pytest

from app.db.models import DownloadedResource
from app.services import file_digest_cache, recipe_generation
from app.services.resource_records import project_resource


@pytest.fixture
def selected_file(tmp_path, monkeypatch):
    path = tmp_path / "checkpoint.safetensors"
    path.write_bytes(b"registered checkpoint")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    row = DownloadedResource(
        id=17,
        resource_name="checkpoint",
        resource_type="checkpoint",
        local_path=str(path),
        sha256=digest,
        status="installed",
    )
    monkeypatch.setattr(file_digest_cache, "_cache_path", lambda: tmp_path / "recipe-digests.json")
    return row, path


def test_ready_recipe_accepts_measured_bytes_when_registration_verification_is_unknown(selected_file):
    row, path = selected_file
    projected = project_resource(row)
    assert projected.sha256_verified is None
    assert recipe_generation.verify_resource_hash(row, projected, path, measure=True) == row.sha256
    assert recipe_generation.verify_resource_hash(
        row, projected, path, measure=False, expected_sha256=row.sha256
    ) == row.sha256


def test_recipe_submission_refuses_an_unmeasured_pin_without_streaming(selected_file, monkeypatch):
    row, path = selected_file

    def forbidden_stream(_path):
        pytest.fail("submission must not stream model bytes")

    monkeypatch.setattr(file_digest_cache, "_stream_sha256", forbidden_stream)
    with pytest.raises(recipe_generation.RecipeResourceError) as error:
        recipe_generation.verify_resource_hash(
            row, project_resource(row), path, measure=False, expected_sha256=row.sha256
        )
    assert error.value.detail["code"] == "recipe_resource_unmeasured"


def test_recipe_submission_refuses_a_reassigned_resource_id(selected_file):
    row, path = selected_file
    pinned = row.sha256
    path.write_bytes(b"new registered model bytes")
    row.sha256 = hashlib.sha256(path.read_bytes()).hexdigest()

    with pytest.raises(recipe_generation.RecipeResourceError) as error:
        recipe_generation.verify_resource_hash(
            row, project_resource(row), path, measure=False, expected_sha256=pinned
        )
    assert error.value.detail["code"] == "recipe_resource_mismatch"
