from dataclasses import replace
import hashlib
from pathlib import Path
from types import SimpleNamespace

from PIL import Image
import pytest

from app.core import queue
from app.db import database
from app.db.models import GeneratedArtifact


class FakeComfy:
    def __init__(self):
        self.nodes = {
            name: {} for name in (
                "LoadImage", "UNETLoader", "ModelSamplingSD3", "CLIPLoader", "VAELoader",
                "CLIPTextEncode", "Wan22ImageToVideoLatent", "KSampler", "VAEDecode",
                "FrameInterpolationModelLoader", "FrameInterpolate", "CreateVideo", "SaveVideo",
            )
        }
        self.model_folders = []
        self.uploads = []
        self.prompts = []

    def get_object_info(self, *, force_refresh=False):
        return self.nodes

    def get_model_folders(self):
        return self.model_folders

    def upload_image(self, path, *, subfolder):
        with Image.open(path) as image:
            self.uploads.append((Path(path), image.copy()))
        return {"name": Path(path).name, "subfolder": subfolder}

    def submit_prompt(self, prompt):
        self.prompts.append(prompt)
        return "local-prompt"


@pytest.fixture
def rig(tmp_path, monkeypatch):
    from app.services import phase4_video, phase4_video_resources

    settings = SimpleNamespace(
        gallery_dir=str(tmp_path / "gallery"),
        output_dir=str(tmp_path / "output"),
        video_staging_dir=str(tmp_path / "discord"),
        comfyui_input_dir=str(tmp_path / "comfy-input"),
    )
    Path(settings.gallery_dir).mkdir()
    comfy = FakeComfy()
    targets = []

    def local_client(target):
        targets.append(target)
        assert target == "local"
        return comfy

    assets, paths = {}, {}
    for role, asset in phase4_video_resources._ASSETS.items():
        fixture = role.encode()
        parent = tmp_path / asset.directory
        parent.mkdir()
        model = parent / f"{role}.safetensors"
        model.write_bytes(fixture)
        setattr(settings, asset.setting, str(parent))
        assets[role] = replace(asset, filename=model.name, sha256=hashlib.sha256(fixture).hexdigest())
        paths[role] = model
        comfy.nodes[asset.loader] = {"input": {"required": {asset.field: [[model.name], {}]}}}
        comfy.model_folders.append({"name": asset.directory, "folders": [str(parent)]})
    monkeypatch.setattr(phase4_video_resources, "_ASSETS", assets)
    monkeypatch.setattr(phase4_video, "get_settings", lambda: settings)
    monkeypatch.setattr(queue, "get_settings", lambda: settings)
    monkeypatch.setattr(phase4_video, "get_generation_client", local_client)
    monkeypatch.setattr(queue, "get_generation_client", local_client)
    monkeypatch.setattr(queue, "SessionLocal", database.SessionLocal)
    queue._reset_for_test()
    with database.SessionLocal() as db:
        phase4_video_resources.provision_phase4_resources(db, settings)
        yield SimpleNamespace(
            db=db, settings=settings, comfy=comfy, targets=targets, paths=paths,
            phase4=phase4_video, resources=phase4_video_resources,
        )
    queue._reset_for_test()


def add_source(rig, path, artifact_type="image"):
    row = GeneratedArtifact(artifact_type=artifact_type, mime_type="image/png", gallery_path=path)
    rig.db.add(row)
    rig.db.commit()
    return row.id


def create_still(rig):
    original = Path(rig.settings.gallery_dir) / "original.png"
    image = Image.new("RGB", (800, 400), "red")
    image.paste("green", (200, 0, 600, 400))
    image.save(original)
    return original, add_source(rig, original.name)


def test_canonical_still_is_center_cropped_and_queued_once_on_the_local_graph(rig):
    original, artifact_id = create_still(rig)
    original_bytes = original.read_bytes()
    job_id = rig.phase4.submit_phase4_video(rig.db, source_image_artifact_id=artifact_id, motion_prompt="A slow blink.")
    assert [job["job_id"] for job in queue.get_status()["queue_pending"]] == [job_id]

    queue._process_pending()
    assert rig.targets == ["local", "local"]
    assert len(rig.comfy.uploads) == len(rig.comfy.prompts) == 1
    staged, image = rig.comfy.uploads[0]
    assert not staged.is_relative_to(Path(rig.settings.gallery_dir))
    assert image.size == (512, 512)
    for position in ((0, 256), (511, 256)):
        r, g, b = image.getpixel(position)
        assert g > max(r, b)
    assert original.read_bytes() == original_bytes
    prompt = rig.comfy.prompts[0]
    assert prompt["6"]["inputs"]["text"] == "A slow blink."
    assert prompt["57"]["inputs"]["image"].endswith("/" + staged.name)
    assert prompt["37"]["inputs"]["unet_name"] == "diffusion_model.safetensors"
    assert prompt["38"]["inputs"]["clip_name"] == "text_encoder.safetensors"
    assert prompt["39"]["inputs"]["vae_name"] == "vae.safetensors"
    assert next(node for node in prompt.values() if node["class_type"] == "FrameInterpolationModelLoader")["inputs"]["model_name"] == "frame_interpolation.safetensors"
    assert sum(node["class_type"] == "SaveVideo" for node in prompt.values()) == 1
    assert queue.get_job_status(job_id)["prompt_id"] == "local-prompt"


@pytest.mark.parametrize("condition", ["unknown", "oversized_id", "other_media", "missing", "outside", "invalid"])
def test_unusable_gallery_source_does_not_admit_a_job(rig, condition):
    if condition == "unknown":
        artifact_id = 9001
    elif condition == "oversized_id":
        artifact_id = 2**63
    elif condition == "other_media":
        artifact_id = add_source(rig, "other.mp4", artifact_type="video")
    elif condition == "missing":
        artifact_id = add_source(rig, "missing.png")
    elif condition == "outside":
        outside = Path(rig.settings.gallery_dir).parent / "other.png"
        Image.new("RGB", (8, 8)).save(outside)
        artifact_id = add_source(rig, str(outside))
    else:
        (Path(rig.settings.gallery_dir) / "invalid.png").write_bytes(b"not an image")
        artifact_id = add_source(rig, "invalid.png")

    with pytest.raises(rig.phase4.Phase4SourceError) as rejected:
        rig.phase4.submit_phase4_video(rig.db, source_image_artifact_id=artifact_id, motion_prompt="A slow blink.")
    assert rejected.value.code == "video_source_unavailable"
    assert rejected.value.hint
    assert queue.get_status()["queue_pending"] == []


def test_missing_interpolation_node_blocks_admission(rig):
    _, artifact_id = create_still(rig)
    del rig.comfy.nodes["FrameInterpolate"]

    with pytest.raises(rig.resources.Phase4ProfileError, match="FrameInterpolate"):
        rig.phase4.submit_phase4_video(rig.db, source_image_artifact_id=artifact_id, motion_prompt="A slow blink.")
    assert queue.get_status()["queue_pending"] == []


@pytest.mark.parametrize("change", ["file", "loader_inventory"])
def test_changed_resource_stops_dispatch_before_upload(rig, change):
    original, artifact_id = create_still(rig)
    job_id = rig.phase4.submit_phase4_video(rig.db, source_image_artifact_id=artifact_id, motion_prompt="A slow blink.")
    if change == "file":
        rig.paths["frame_interpolation"].write_bytes(b"replacement model")
    else:
        del rig.comfy.nodes["FrameInterpolationModelLoader"]
    queue._process_pending()
    failure = queue.get_job_status(job_id)
    assert failure["status"] == "failed"
    assert failure["failure_code"] == "video_profile_unavailable"
    assert "FrameInterpolationModelLoader" in failure["error"]
    assert rig.comfy.uploads == rig.comfy.prompts == []
    assert original.is_file()
