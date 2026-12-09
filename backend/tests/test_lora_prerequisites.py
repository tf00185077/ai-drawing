"""Public training admission with real Windows runtime and scratch dataset paths."""
import json
import os
import sys

from PIL import Image
import pytest

from app.config import get_settings
from app.db import database
from app.db.models import LoraTrainingJob
from app.services import lora_dataset


@pytest.mark.parametrize(
    ("missing", "code", "hint_part"),
    [
        ("python", "trainer_python_unavailable", "SD_SCRIPTS_PYTHON"),
        ("broken_python", "trainer_python_unavailable", "SD_SCRIPTS_PYTHON"),
        ("qwen3", "anima_qwen3_missing", "Qwen3"),
        ("vae", "anima_vae_missing", "VAE"),
        ("t5_tokenizer_path", "anima_t5_tokenizer_path_missing", "tokenizer"),
    ],
)
def test_training_admission_identifies_unavailable_prerequisite(
    client, tmp_path, monkeypatch, missing, code, hint_part,
):
    if missing in {"python", "broken_python"} and os.name != "nt":
        pytest.skip("Configured interpreter admission is Windows-specific")

    settings = get_settings()
    training_root = tmp_path / "train"
    dataset = training_root / "fixture"
    dataset.mkdir(parents=True)
    for index in range(settings.lora_train_threshold):
        Image.new("RGB", (32, 32)).save(dataset / f"{index:03d}.png")
        (dataset / f"{index:03d}.txt").write_text("p7subject, simple background", encoding="utf-8")
    (dataset / ".lora-dataset.json").write_text(
        json.dumps({"model_family": "anima", "trigger_token": "p7subject"}),
        encoding="utf-8",
    )

    components = {
        name: tmp_path / f"{name}.safetensors"
        for name in ("base", "qwen3", "vae", "t5_tokenizer_path")
    }
    for name, path in components.items():
        if name != missing:
            path.write_bytes(b"scratch file identity")
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (scripts / "anima_train_network.py").touch()
    trainer_python = tmp_path / "python.exe" if missing in {"python", "broken_python"} else sys.executable
    if missing == "broken_python":
        trainer_python.write_bytes(b"not a Windows executable")

    for key, value in {
        "lora_train_dir": training_root,
        "sd_scripts_path": scripts,
        "sd_scripts_python": trainer_python,
    }.items():
        monkeypatch.setattr(settings, key, str(value))
    inspected = lora_dataset.inspect_dataset("fixture")
    assert lora_dataset.validate_dataset("fixture", trigger_token="p7subject").ok

    response = client.post("/api/lora-train/start", json={
        "folder": "fixture",
        "output_name": "p7subject",
        "expected_dataset_hash": inspected.dataset_hash,
        "expected_profile_hash": inspected.profile_hash,
        "recipe": {
            "model": {
                "family": "anima",
                "checkpoint": str(components["base"]),
                "allow_unverified_checkpoint": True,
                "anima": {name: str(components[name]) for name in ("qwen3", "vae", "t5_tokenizer_path")},
            },
            "optimization": {"mixed_precision": "bf16" if missing in {"python", "broken_python"} else "no"},
        },
    })

    assert response.status_code == 400
    detail = response.json()["detail"]
    assert detail["code"] == code
    assert detail["details"]["classification"] == "preparation"
    assert hint_part in detail["hint"] and tmp_path.name not in response.text
    with database.SessionLocal() as db:
        assert db.query(LoraTrainingJob).count() == 0
