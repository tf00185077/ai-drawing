import json
from io import BytesIO
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import gallery, generate
from app.core import queue, recording
from app.db.database import Base, get_db
from app.db.models import GeneratedArtifact, GeneratedImage
from app.schemas.prompt_recipes import RecipeJobSource


class RecipeExecution:
    def __init__(self):
        self.outputs = {
            "9": {"images": [{"filename": "original.png", "type": "output"}]},
            "13": {"images": [{"filename": "preview.png", "type": "temp"}]},
        }
        self.fetched = []
        stream = BytesIO()
        Image.new("RGB", (512, 640), "white").save(stream, format="PNG")
        self.content = stream.getvalue()

    def submit_prompt(self, workflow):
        return "recipe-prompt"

    def get_queue(self):
        return {"queue_running": [], "queue_pending": []}

    def get_history(self, prompt_id):
        return {prompt_id: {"status": {"status_str": "success"}, "outputs": self.outputs}}

    def fetch_image(self, filename, **kwargs):
        self.fetched.append(filename)
        return self.content


@pytest.fixture
def capture(tmp_path, monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    settings = SimpleNamespace(
        gallery_dir=str(tmp_path / "gallery"), controlnet_default_pose_image="", lora_sdxl=False,
    )
    monkeypatch.setattr(queue, "get_settings", lambda: settings)
    monkeypatch.setattr(queue, "SessionLocal", factory)
    monkeypatch.setattr(gallery, "get_settings", lambda: settings)
    app = FastAPI()
    app.include_router(gallery.router)
    app.include_router(generate.router)

    def database():
        with factory() as session:
            yield session

    app.dependency_overrides[get_db] = database
    queue._reset_for_test()
    yield SimpleNamespace(
        client=TestClient(app), db=factory, engine=engine, comfy=RecipeExecution(), settings=settings,
    )
    queue._reset_for_test()
    engine.dispose()


def _submit_recipe(capture):
    digest = "a" * 64
    source = RecipeJobSource(
        recipe_id="captured",
        recipe_revision=2,
        positive=[{"kind": "literal", "snapshot": "frozen portrait"}],
        positive_prompt="frozen portrait",
        negative_prompt="",
        template="anima",
        resource_selection={"checkpoint_id": 86, "loras": []},
        resource_hashes=[{"resource_id": 86, "sha256": digest}],
        sampling={
            "seed_policy": "random", "steps": 10, "cfg": 3, "sampler_name": "dpmpp_2m",
            "scheduler": "normal", "denoise": 1, "width": 512, "height": 512,
        },
    )
    binding = {
        "template": "anima", "model_family": "anima", "loras": [],
        "checkpoint": {
            "resource_id": 86, "locator": "selected.safetensors", "sha256": digest, "sha256_verified": True,
        },
    }
    job_id = queue.submit({
        "template": "anima", "checkpoint": "selected.safetensors", "loras": [], "batch_size": 1,
        "resource_binding": binding, "prompt_recipe_source": source,
        "prompt": "frozen portrait", "negative_prompt": "", "seed": 2**63 - 1,
        "steps": 24, "cfg": 4.5, "sampler_name": "sa_solver_pece", "scheduler": "simple",
        "denoise": 0.9, "width": 512, "height": 640,
    })
    source.positive[0].snapshot = "changed in editor"
    source.positive_prompt = "changed in editor"
    queue._process_pending(capture.comfy)
    queue._check_running_complete(capture.comfy)
    return job_id


def test_recipe_recording_freezes_source_and_only_publishes_the_original(capture):
    job_id = _submit_recipe(capture)

    status = capture.client.get(f"/api/generate/job/{job_id}").json()
    assert status["status"] == "completed"
    assert capture.comfy.fetched == ["original.png"]
    with capture.db() as session:
        image = session.scalars(select(GeneratedImage).where(GeneratedImage.job_id == job_id)).one()
        artifact = session.scalars(select(GeneratedArtifact).where(GeneratedArtifact.job_id == job_id)).one()
        assert image.seed == 2**63 - 1
        assert image.image_path == artifact.gallery_path
        metadata = json.loads(artifact.metadata_json)
        source = metadata["prompt_recipe_source"]
        assert source["positive"][0]["snapshot"] == source["positive_prompt"] == "frozen portrait"
        assert (source["recipe_id"], source["recipe_revision"]) == ("captured", 2)
        assert source["sampling"] == {
            "seed_policy": "fixed", "seed": "9223372036854775807", "steps": 24,
            "cfg": 4.5, "sampler_name": "sa_solver_pece", "scheduler": "simple",
            "denoise": 0.9, "width": 512, "height": 640,
        }
        assert source["resource_hashes"] == [{"resource_id": 86, "sha256": "a" * 64}]
        artifact_id = artifact.id

    response = capture.client.get(f"/api/gallery/artifacts/{artifact_id}")
    assert response.status_code == 200
    detail = response.json()
    assert detail["can_save_as_recipe"] is True
    assert json.loads(detail["metadata_json"]) == {"resource_binding": metadata["resource_binding"]}


@pytest.mark.parametrize("invalid", ["missing", "extra", "corrupt"])
def test_recipe_completion_requires_exactly_one_decodable_saveimage(capture, invalid):
    outputs = capture.comfy.outputs
    if invalid == "missing":
        del outputs["9"]
    elif invalid == "extra":
        outputs["9"]["images"].append({"filename": "another.png", "type": "output"})
    else:
        capture.comfy.content = b"not a PNG"

    job_id = _submit_recipe(capture)

    status = queue.get_job_status(job_id)
    assert status["status"] == "failed"
    assert status["recording_error"]["code"] == "recording_failed"
    with capture.db() as session:
        assert session.scalars(select(GeneratedImage).where(GeneratedImage.job_id == job_id)).first() is None
        assert session.scalars(select(GeneratedArtifact).where(GeneratedArtifact.job_id == job_id)).first() is None


def test_recipe_recording_rolls_back_image_when_artifact_insert_fails(capture):
    @event.listens_for(capture.engine, "before_cursor_execute")
    def reject_artifact(connection, cursor, statement, parameters, context, executemany):
        if statement.strip().upper().startswith("INSERT INTO GENERATED_ARTIFACTS"):
            raise RuntimeError("artifact write failed")

    job_id = _submit_recipe(capture)

    status = queue.get_job_status(job_id)
    assert status["status"] == "failed"
    assert status["recording_error"]["code"] == "recording_failed"
    with capture.db() as session:
        assert session.scalars(select(GeneratedImage).where(GeneratedImage.job_id == job_id)).first() is None
        assert session.scalars(select(GeneratedArtifact).where(GeneratedArtifact.job_id == job_id)).first() is None


def test_gallery_strips_invalid_private_source_and_marks_artifact_ineligible(capture):
    with capture.db() as session:
        artifact = GeneratedArtifact(
            gallery_path="old.png", artifact_type="image", mime_type="image/png",
            source_node_type="SaveImage",
            metadata_json=json.dumps({"prompt_recipe_source": {"invalid": "private"}, "other": 17}),
        )
        session.add(artifact)
        session.commit()
        artifact_id = artifact.id

    response = capture.client.get(f"/api/gallery/artifacts/{artifact_id}")
    assert response.status_code == 200
    detail = response.json()
    assert detail["can_save_as_recipe"] is False
    assert json.loads(detail["metadata_json"]) == {"other": 17}


def test_generic_recording_metadata_cannot_set_the_recipe_source(capture):
    with capture.db() as session:
        with pytest.raises(ValueError, match="reserved artifact metadata key"):
            recording.save("spoofed.png", artifact_metadata={"prompt_recipe_source": {}}, db=session)
        with pytest.raises(ValueError, match="reserved artifact metadata key"):
            recording.save_artifact(
                gallery_path="spoofed.png",
                artifact_type="image",
                metadata='{"prompt_recipe_source": {}}',
                db=session,
            )


def test_recorded_image_leaves_only_the_gallery_copy(capture, tmp_path):
    comfy_output = tmp_path / "comfy-output"
    comfy_output.mkdir()
    (comfy_output / "original.png").write_bytes(capture.comfy.content)
    (comfy_output / "unrelated.png").write_bytes(b"older output")
    capture.settings.comfyui_output_dir = str(comfy_output)

    job_id = _submit_recipe(capture)

    assert capture.client.get(f"/api/generate/job/{job_id}").json()["status"] == "completed"
    with capture.db() as session:
        artifact = session.scalars(select(GeneratedArtifact).where(GeneratedArtifact.job_id == job_id)).one()
    assert (tmp_path / "gallery" / artifact.gallery_path).read_bytes() == capture.comfy.content
    assert sorted(path.name for path in comfy_output.iterdir()) == ["unrelated.png"]
