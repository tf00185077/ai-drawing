import json
import os

import pytest

from app.db import database
from app.db.models import LoraTrainingJob
from app.schemas.lora_train import LoraSmokeTestRequest
from app.services import lora_trainer


@pytest.mark.skipif(os.name != "nt", reason="ComfyUI reports native separators on Windows")
def test_local_smoke_uses_the_windows_name_for_a_nested_published_lora(monkeypatch):
    locator = "AI-Drawing/character__20261208T102018Z/character.safetensors"
    job_id = "completed-training"
    with database.SessionLocal() as db:
        db.add(LoraTrainingJob(
            job_id=job_id, folder="character", status="completed", stage="completed",
            registered_lora_name=locator, normalized_trigger_token="character",
            params_json=json.dumps({"model_family": "anima"}),
        ))
        db.commit()

    monkeypatch.setattr(lora_trainer.get_settings(), "comfyui_base_url", "http://127.0.0.1:8188")
    submitted = []

    def submit(params):
        submitted.append(params)
        return "generation-job"

    monkeypatch.setattr(lora_trainer, "submit_generation", submit)
    response = lora_trainer.smoke_test_job(job_id, LoraSmokeTestRequest(execution_target="local"))

    assert response["registered_lora_name"] == locator
    assert response["generation_job_id"] == "generation-job"
    assert submitted[0]["lora"] == r"AI-Drawing\character__20261208T102018Z\character.safetensors"
