import json

import pytest

from app.api import generate
from app.core.queue import QueueFullError
from app.db import database
from app.db.models import GeneratedArtifact
from app.services.phase4_video import PROFILE_ID, Phase4SourceError
from app.services.phase4_video_resources import Phase4ProfileError


VIDEO_URL = "/api/generate/video/from-image"
REQUEST = {"source_image_artifact_id": 21, "motion_prompt": "Blink once."}


@pytest.fixture
def video_probe(monkeypatch):
    monkeypatch.setattr(generate, "ffprobe_path", lambda: "fixture-ffprobe")


def test_image_to_video_enqueues_the_canonical_source_once(client, monkeypatch, video_probe):
    admitted = []

    def submit(db, **values):
        admitted.append(values)
        return "video-job"

    monkeypatch.setattr(generate, "submit_phase4_video", submit)
    response = client.post(VIDEO_URL, json=REQUEST)

    assert response.status_code == 202
    assert response.json() == {"job_id": "video-job", "status": "queued"}
    assert admitted == [REQUEST]


@pytest.mark.parametrize(
    ("error", "status", "code"),
    [
        (Phase4SourceError("The Gallery file is missing."), 422, "video_source_unavailable"),
        (Phase4ProfileError("The model is missing.", "Restore the approved weight."), 503, "video_profile_unavailable"),
        (QueueFullError("Queue full."), 503, "queue_full"),
    ],
)
def test_video_submission_returns_a_stable_error_with_a_recovery_hint(client, monkeypatch, video_probe, error, status, code):
    def submit(*args, **kwargs):
        raise error

    monkeypatch.setattr(generate, "submit_phase4_video", submit)
    response = client.post(VIDEO_URL, json=REQUEST)

    assert response.status_code == status
    assert response.json()["detail"]["code"] == code
    assert response.json()["detail"]["hint"]


def test_missing_probe_refuses_video_before_admission(client, monkeypatch):
    def unexpected_admission(*args, **kwargs):
        pytest.fail("A job reached admission without the required MP4 probe.")

    monkeypatch.setattr(generate, "ffprobe_path", lambda: None)
    monkeypatch.setattr(generate, "submit_phase4_video", unexpected_admission)
    response = client.post(VIDEO_URL, json=REQUEST)

    assert response.status_code == 503
    failure = response.json()["detail"]
    assert failure["code"] == "video_profile_unavailable"
    assert "ffprobe" in failure["hint"]


def test_video_rejects_target_override_before_admission(client, monkeypatch, video_probe):
    def unexpected_admission(*args, **kwargs):
        pytest.fail("A public request attempted to override the fixed local target.")

    monkeypatch.setattr(generate, "submit_phase4_video", unexpected_admission)
    response = client.post(VIDEO_URL, json={**REQUEST, "execution_target": "worker"})

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_video_request"


def test_job_status_returns_recording_recovery_hint(client, monkeypatch):
    monkeypatch.setattr(generate, "queue_get_job_status", lambda job_id: {
        "status": "failed",
        "failure_code": "video_output_invalid",
        "error": "Frame count did not match the fixed profile.",
        "failure_hint": "Inspect the selected clip before resubmitting.",
    })
    response = client.get("/api/generate/job/video-job")

    assert response.status_code == 200
    assert response.json()["failure_code"] == "video_output_invalid"
    assert response.json()["failure_hint"] == "Inspect the selected clip before resubmitting."


def test_gallery_video_provenance_keeps_source_and_resource_identity(client):
    roles = ("diffusion_model", "text_encoder", "vae", "frame_interpolation")
    provenance = {
        "phase4_profile": PROFILE_ID,
        "source_image_artifact_id": 21,
        "execution_target": "local",
        "seed": 42,
        "resource_bindings": {
            role: {"resource_id": index, "sha256": str(index) * 64}
            for index, role in enumerate(roles, 1)
        },
    }
    stored = {**provenance, "container_duration_seconds": 3.0625}
    with database.SessionLocal() as db:
        legacy = GeneratedArtifact(artifact_type="video", gallery_path="old.mp4", mime_type="video/mp4")
        clip = GeneratedArtifact(
            artifact_type="video", gallery_path="new.mp4", mime_type="video/mp4", metadata_json=json.dumps(stored),
        )
        db.add_all((legacy, clip))
        db.commit()
        legacy_id, clip_id = legacy.id, clip.id

    new_response = client.get(f"/api/gallery/artifacts/{clip_id}")
    assert new_response.status_code == 200
    assert new_response.json()["video_provenance"] == provenance
    assert new_response.json()["artifact_url"] == "/gallery/new.mp4"
    assert "video_provenance" not in client.get(f"/api/gallery/artifacts/{legacy_id}").json()
