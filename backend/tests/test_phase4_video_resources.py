from dataclasses import replace
import hashlib

import httpx
import pytest

from app.config import Settings
from app.db import database
from app.db.models import DownloadedResource
from app.services.resource_records import project_resource


@pytest.fixture
def deployment(tmp_path, monkeypatch):
    from app.services import phase4_video_resources as profile

    settings = Settings(
        comfyui_diffusion_models_dir=str(tmp_path / "diffusion_models"),
        comfyui_text_encoders_dir=str(tmp_path / "text_encoders"),
        comfyui_vae_dir=str(tmp_path / "vae"),
        comfyui_frame_interpolation_dir=str(tmp_path / "frame_interpolation"),
    )
    layout = (
        ("diffusion_model", "diffusion_models", "wan2.2_ti2v_5B_fp16.safetensors",
         "UNETLoader", "unet_name"),
        ("text_encoder", "text_encoders", "umt5_xxl_fp8_e4m3fn_scaled.safetensors",
         "CLIPLoader", "clip_name"),
        ("vae", "vae", "wan2.2_vae.safetensors", "VAELoader", "vae_name"),
        ("frame_interpolation", "frame_interpolation", "film_net_fp16.safetensors",
         "FrameInterpolationModelLoader", "model_name"),
    )
    files = {}
    inventory = {}
    test_assets = profile._ASSETS.copy()
    for role, directory, filename, node, field in layout:
        path = tmp_path / directory / filename
        path.parent.mkdir()
        content = f"test weights for {role}".encode()
        path.write_bytes(content)
        files[role] = path
        test_assets[role] = replace(test_assets[role], sha256=hashlib.sha256(content).hexdigest())
        choice = ["COMBO", {"options": [filename]}] if role == "frame_interpolation" else [[filename]]
        inventory[node] = {"input": {"required": {field: choice}}}
    monkeypatch.setattr(profile, "_ASSETS", test_assets)
    with database.SessionLocal() as db:
        yield profile, db, settings, files, inventory


def test_deploy_records_verified_assets_and_preserves_ids_after_relocation(deployment, tmp_path):
    profile, db, settings, files, inventory = deployment
    profile.provision_phase4_resources(db, settings)
    before = profile.bind_phase4_resources(db, settings, inventory)
    assert set(before) == set(files)
    for role, file in files.items():
        row = db.get(DownloadedResource, before[role]["resource_id"])
        assert row.source_url.startswith("https://huggingface.co/Comfy-Org/")
        assert project_resource(row).sha256_verified is True
        assert before[role]["locator"] == file.name
        assert before[role]["sha256"] == hashlib.sha256(file.read_bytes()).hexdigest()

    new_root = tmp_path / "relocated"
    files["frame_interpolation"].parent.rename(new_root)
    relocated = settings.model_copy(update={"comfyui_frame_interpolation_dir": str(new_root)})
    profile.provision_phase4_resources(db, relocated)
    profile.provision_phase4_resources(db, relocated)
    after = profile.bind_phase4_resources(db, relocated, inventory)
    assert {role: item["resource_id"] for role, item in after.items()} == {
        role: item["resource_id"] for role, item in before.items()
    }
    row = db.get(DownloadedResource, after["frame_interpolation"]["resource_id"])
    assert row.local_path == str(new_root / files["frame_interpolation"].name)
    assert db.query(DownloadedResource).count() == 4


def test_rejects_hash_mismatch_without_partially_provisioning(deployment):
    profile, db, settings, files, _ = deployment
    files["frame_interpolation"].write_bytes(b"wrong weights")
    with pytest.raises(profile.Phase4ProfileError, match="film_net_fp16") as error:
        profile.provision_phase4_resources(db, settings)
    assert error.value.code == "video_profile_unavailable"
    assert error.value.hint
    assert db.query(DownloadedResource).count() == 0


def test_admission_requires_exact_live_loader_choice(deployment):
    profile, db, settings, files, inventory = deployment
    profile.provision_phase4_resources(db, settings)
    inventory["UNETLoader"]["input"]["required"]["unet_name"] = [[files["diffusion_model"].name.upper()]]
    with pytest.raises(profile.Phase4ProfileError, match="UNETLoader"):
        profile.bind_phase4_resources(db, settings, inventory)


def _model_folders(files):
    return [
        {"name": file.parent.name, "folders": [str(file.parent)], "extensions": [".safetensors"]}
        for file in files.values()
    ]


def test_comfy_model_roots_verify_the_first_existing_file(deployment, tmp_path):
    profile, _, settings, files, _ = deployment
    folders = _model_folders(files)
    empty = tmp_path / "empty"
    empty.mkdir()
    shadow = tmp_path / "shadow"
    shadow.mkdir()
    (shadow / files["diffusion_model"].name).write_bytes(b"another model")
    diffusion = next(item for item in folders if item["name"] == "diffusion_models")
    diffusion["folders"] = [str(empty), str(files["diffusion_model"].parent), str(shadow)]
    profile.verify_phase4_model_roots(settings, folders)

    diffusion["folders"] = [str(empty), str(shadow), str(files["diffusion_model"].parent)]
    with pytest.raises(profile.Phase4ProfileError, match="UNETLoader"):
        profile.verify_phase4_model_roots(settings, folders)


def test_comfy_model_roots_reject_a_root_without_a_native_absolute_path(deployment):
    profile, _, settings, files, _ = deployment
    folders = _model_folders(files)
    vae = next(item for item in folders if item["name"] == "vae")
    vae["folders"].insert(0, "relative/non-shared-model-folder")
    with pytest.raises(profile.Phase4ProfileError, match="VAELoader") as error:
        profile.verify_phase4_model_roots(settings, folders)
    assert "same host" in error.value.hint


def test_inventory_fetch_failure_reports_a_video_profile_error(deployment):
    profile, _, settings, _, inventory = deployment

    class UnavailableModelFolders:
        def get_object_info(self, *, force_refresh):
            return inventory

        def get_model_folders(self):
            raise httpx.ConnectError("private connection details")

    with pytest.raises(profile.Phase4ProfileError, match="ComfyUI model folders") as error:
        profile.read_phase4_inventory(UnavailableModelFolders(), settings)
    assert error.value.code == "video_profile_unavailable"
    assert "private connection details" not in str(error.value)


def test_deploy_refuses_ambiguous_matching_resource_rows(deployment):
    profile, db, settings, files, _ = deployment
    profile.provision_phase4_resources(db, settings)
    duplicate = DownloadedResource(
        resource_name=files["text_encoder"].name, resource_type="text_encoder",
        source_url="https://example.org/duplicate",
        local_path=str(files["text_encoder"]), status="installed",
        sha256=hashlib.sha256(files["text_encoder"].read_bytes()).hexdigest(),
    )
    db.add(duplicate)
    db.commit()
    with pytest.raises(profile.Phase4ProfileError, match="umt5_xxl"):
        profile.provision_phase4_resources(db, settings)
    assert db.query(DownloadedResource).count() == 5


def test_deploy_preserves_conflicting_existing_record_and_rolls_back(deployment):
    profile, db, settings, files, _ = deployment
    file = files["frame_interpolation"]
    original = DownloadedResource(
        resource_name=file.name, resource_type="frame_interpolation",
        source_url="https://example.org/original",
        local_path=str(file), status="installed", file_size=1,
        sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
    )
    db.add(original)
    db.commit()
    with pytest.raises(profile.Phase4ProfileError, match="film_net_fp16"):
        profile.provision_phase4_resources(db, settings)
    assert db.query(DownloadedResource).count() == 1
    assert original.file_size == 1


def test_dispatch_rejects_a_changed_model_file(deployment):
    profile, db, settings, files, inventory = deployment
    profile.provision_phase4_resources(db, settings)
    bindings = profile.bind_phase4_resources(db, settings, inventory)
    profile.verify_phase4_bindings(db, settings, bindings)
    files["vae"].write_bytes(b"new")
    with pytest.raises(profile.Phase4ProfileError, match="wan2.2_vae"):
        profile.verify_phase4_bindings(db, settings, bindings)


def test_dispatch_rejects_a_changed_resource_record(deployment):
    profile, db, settings, _, inventory = deployment
    profile.provision_phase4_resources(db, settings)
    bindings = profile.bind_phase4_resources(db, settings, inventory)
    db.get(DownloadedResource, bindings["vae"]["resource_id"]).status = "failed"
    db.commit()
    with pytest.raises(profile.Phase4ProfileError, match="wan2.2_vae"):
        profile.verify_phase4_bindings(db, settings, bindings)


def test_dispatch_rejects_a_loader_choice_that_disappeared(deployment):
    profile, db, settings, _, inventory = deployment
    profile.provision_phase4_resources(db, settings)
    bindings = profile.bind_phase4_resources(db, settings, inventory)
    del inventory["FrameInterpolationModelLoader"]
    with pytest.raises(profile.Phase4ProfileError, match="FrameInterpolationModelLoader"):
        profile.verify_phase4_bindings(db, settings, bindings, object_info=inventory)
