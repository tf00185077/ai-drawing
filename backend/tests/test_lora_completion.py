import hashlib
import json
from pathlib import Path
import struct

from app.db import database
from app.db.models import DownloadedResource, LoraTrainingJob
from app.services import lora_delivery, lora_trainer


def _pending_job(tmp_path, monkeypatch, *, publish):
    name = "sample"
    locator = "sample__20261208T102018Z"
    job_id = "training-123"
    settings = lora_trainer.get_settings()
    publication = tmp_path / "models" / "loras"
    for key, value in {
        "lora_train_dir": tmp_path / "trains",
        "comfyui_lora_dir": publication,
        "comfyui_loras_dir": publication,
    }.items():
        monkeypatch.setattr(settings, key, str(value))
    checkpoint = tmp_path / "base.safetensors"
    checkpoint.write_bytes(b"anima base")
    base_hash = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
    monkeypatch.setattr(lora_trainer, "_deserialize_recipe_envelope", lambda _: {
        "effective_recipe": {"model": {"family": "anima"}},
        "component_identities": {"checkpoint": {
            "resolved_locator": str(checkpoint), "sha256": base_hash, "verification_status": "verified",
        }},
    })
    with database.SessionLocal.begin() as db:
        db.add(DownloadedResource(
            resource_name="base", resource_type="diffusion_model", provider="civitai",
            source_url="https://civitai.com/models/1", local_path=str(checkpoint),
            sha256=base_hash, notes=json.dumps({"base_model": "Anima"}), status="installed",
        ))
        db.add(LoraTrainingJob(
            job_id=job_id, folder="character", status="running", stage="registering",
            run_locator=locator, output_name=name, resolved_output_name=name,
            normalized_trigger_token="sample", resource_admission_status="pending",
        ))

    root = lora_delivery.run_path(Path(settings.lora_train_dir), locator)
    lora_delivery.create_run(root, job_id=job_id)
    final = root / "artifacts" / f"{name}.safetensors"
    header = json.dumps({
        "layer.lora_down.weight": {"dtype": "F32", "shape": [1, 1], "data_offsets": [0, 4]},
        "layer.lora_up.weight": {"dtype": "F32", "shape": [1, 1], "data_offsets": [4, 8]},
    }).encode()
    final.write_bytes(struct.pack("<Q", len(header)) + header + bytes(8))
    lora_trainer._update_persistent_job(job_id, output_path=str(final), output_sha256=lora_delivery.digest(final))
    if publish:
        _, path = lora_trainer._register_output_lora(final, job_id)
        assert Path(path).is_file()
    return job_id


def test_startup_recovers_the_owned_publication_under_the_same_job_id(tmp_path, monkeypatch):
    job_id = _pending_job(tmp_path, monkeypatch, publish=True)
    lora_trainer._recover_resource_admissions()

    job = lora_trainer.get_job_status(job_id)
    assert job["status"] == "completed"
    assert job["resource_admission_status"] == "registered"
    resource_id = job["lora_resource_id"]
    assert resource_id is not None

    lora_trainer._recover_resource_admissions()
    with database.SessionLocal() as db:
        resources = db.query(DownloadedResource).filter_by(provider="local_training").all()
        assert [row.id for row in resources] == [resource_id]


def test_startup_marks_missing_publication_failed_and_releases_admission(tmp_path, monkeypatch):
    job_id = _pending_job(tmp_path, monkeypatch, publish=False)
    lora_trainer._recover_resource_admissions()

    job = lora_trainer.get_job_status(job_id)
    assert job["status"] == "failed"
    assert job["stage"] == "resource_admission_failed"
    assert job["resource_admission_status"] == "failed"
    assert job["error_code"] == "lora_resource_admission_failed"
    assert job["lora_resource_id"] is None
    with database.SessionLocal() as db:
        assert not db.query(LoraTrainingJob).filter(
            LoraTrainingJob.folder == "character", LoraTrainingJob.status.in_(["running", "queued"]),
        ).count()
