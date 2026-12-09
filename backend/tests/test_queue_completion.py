"""harden-queue-completion：終局狀態處理（不再靜默消失）"""
from pathlib import Path
import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core import queue as q
from app.db.database import Base
from app.db.models import GeneratedArtifact, GeneratedImage


def _set_running(prompt_id: str = "pid", **params) -> "q._Job":
    q._reset_for_test()
    job = q._Job(job_id="j1", params=dict(params), submitted_at="t")
    job.prompt_id = prompt_id
    q._running = job
    return job


def _queue(running=(), pending=()):
    fake = MagicMock()
    fake.get_queue.return_value = {
        "queue_running": [[0, p] for p in running],
        "queue_pending": [[0, p] for p in pending],
    }
    return fake


def _hist_success_with_image():
    return {"pid": {"status": {"status_str": "success"},
                    "outputs": {"9": {"images": [{"filename": "a.png", "subfolder": "", "type": "output"}]}}}}


def test_pending_in_comfy_stays_running() -> None:
    job = _set_running()
    fake = _queue(pending=["pid"])  # 仍在 ComfyUI 排隊
    q._check_running_complete(fake)
    assert q._running is job
    assert q.get_job_status("j1")["status"] == "running"


def test_history_lag_keeps_running_then_resolves() -> None:
    _set_running()
    fake = _queue()  # 已離開佇列
    fake.get_history.return_value = {}  # history 尚未出現
    q._check_running_complete(fake)
    assert q._running is not None  # 不丟，繼續等
    assert q._running.completion_polls == 1

    # 下一個 tick：history 出現且成功
    fake.get_history.return_value = _hist_success_with_image()
    with patch("app.core.queue._save_job_outputs", return_value=1) as m_save:
        q._check_running_complete(fake)
    m_save.assert_called_once()
    assert q._running is None
    assert "j1" not in q._failed  # 成功，非 failed


def test_job_status_stays_running_until_gallery_recording_finishes(client, monkeypatch) -> None:
    from app.db import database

    job = _set_running()
    monkeypatch.setattr(q, "SessionLocal", database.SessionLocal)
    fake = _queue()
    fake.get_history.return_value = _hist_success_with_image()
    status_url = f"/api/generate/job/{job.job_id}"
    recording_status = []

    def fetch_image(*args, **kwargs):
        recording_status.append(client.get(status_url))
        return b"gallery image"

    fake.fetch_image.side_effect = fetch_image
    q._check_running_complete(fake)

    [response] = recording_status
    assert response.status_code == 200
    assert response.json()["status"] == "running"
    completed = client.get(status_url)
    assert completed.status_code == 200
    assert completed.json()["status"] == "completed"
    assert completed.json()["artifacts"][0]["job_id"] == job.job_id
    assert q._running is None


def test_history_timeout_marks_failed_and_releases() -> None:
    _set_running()
    fake = _queue()
    fake.get_history.return_value = {}
    for _ in range(q.MAX_COMPLETION_POLLS):
        q._check_running_complete(fake)
    assert q._running is None
    st = q.get_job_status("j1")
    assert st["status"] == "failed"
    assert "no result" in st["error"].lower()


def test_execution_error_marks_failed_with_structured_reason() -> None:
    _set_running()
    fake = _queue()
    fake.get_history.return_value = {
        "pid": {
            "status": {
                "status_str": "error",
                "messages": [["execution_error", {
                    "node_id": "6", "node_type": "CLIPTextEncode",
                    "exception_message": "clip input is invalid: None",
                }]],
            },
            "outputs": {},
        }
    }
    q._check_running_complete(fake)
    assert q._running is None
    st = q.get_job_status("j1")
    assert st["status"] == "failed"
    assert st["node_errors"] == [
        {"node_id": "6", "class_type": "CLIPTextEncode", "reason": "clip input is invalid: None"}
    ]


def test_success_no_outputs_marks_failed() -> None:
    _set_running()
    fake = _queue()
    fake.get_history.return_value = {"pid": {"status": {"status_str": "success"}, "outputs": {}}}
    q._check_running_complete(fake)
    assert q._running is None
    st = q.get_job_status("j1")
    assert st["status"] == "failed"
    assert st["recording_error"] == {
        "code": "no_supported_output_artifact",
        "message": "generation finished with no supported output artifact",
    }


def test_recording_failure_marks_failed_not_dropped() -> None:
    _set_running()
    fake = _queue()
    fake.get_history.return_value = _hist_success_with_image()
    with patch("app.core.queue._save_job_outputs", side_effect=RuntimeError("disk full")):
        q._check_running_complete(fake)
    assert q._running is None
    st = q.get_job_status("j1")
    assert st["status"] == "failed"
    assert "disk full" in st["error"]
    assert st["recording_error"] == {
        "code": "recording_failed",
        "message": "disk full",
        "stage": "artifact_recording",
        "exception_type": "RuntimeError",
    }


def test_save_job_outputs_copies_video_artifact_to_gallery(tmp_path, monkeypatch) -> None:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    gallery_dir = tmp_path / "gallery"

    monkeypatch.setattr(q, "SessionLocal", session_factory)
    monkeypatch.setattr(q, "get_settings", lambda: SimpleNamespace(gallery_dir=str(gallery_dir)))

    fake = MagicMock()
    fake.fetch_image.return_value = b"video bytes"
    job = q._Job(
        job_id="abcdef123456",
        params={
            "prompt": "slow pan",
            "negative_prompt": "blur",
            "workflow_json": {"9": {"class_type": "VHS_VideoCombine"}},
        },
        submitted_at="t",
    )

    count = q._save_job_outputs(
        fake,
        job,
        [
            {
                "filename": "video render.mp4",
                "subfolder": "clips",
                "type": "output",
                "artifact_type": "video",
                "mime_type": "video/mp4",
                "source_node_id": "9",
                "source_node_type": "VHS_VideoCombine",
                "output_key": "gifs",
            }
        ],
    )

    assert count == 1
    fake.fetch_image.assert_called_once_with(
        "video render.mp4",
        subfolder="clips",
        ftype="output",
    )

    with session_factory() as db:
        artifact = db.query(GeneratedArtifact).one()
        assert db.query(GeneratedImage).count() == 0

    assert artifact.artifact_type == "video"
    assert artifact.mime_type == "video/mp4"
    assert artifact.job_id == "abcdef123456"
    assert Path(artifact.gallery_path).name == "video_render_abcdef12_0.mp4"
    assert artifact.source_node_id == "9"
    assert artifact.source_node_type == "VHS_VideoCombine"
    assert artifact.file_size == len(b"video bytes")
    assert artifact.prompt == "slow pan"
    assert artifact.negative_prompt == "blur"
    assert artifact.metadata_json == '{"output_key": "gifs"}'
    assert (gallery_dir / artifact.gallery_path).read_bytes() == b"video bytes"


def test_independent_children_with_same_source_filename_do_not_collide(
    tmp_path, monkeypatch
) -> None:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    gallery_dir = tmp_path / "gallery"

    monkeypatch.setattr(q, "SessionLocal", session_factory)
    monkeypatch.setattr(
        q, "get_settings", lambda: SimpleNamespace(gallery_dir=str(gallery_dir))
    )
    fake = MagicMock()
    fake.fetch_image.return_value = b"same source bytes"
    parent_id = "parent123456789"

    for batch_index, seed in enumerate((101, 202, 303, 404)):
        job = q._Job(
            execution_id=f"execution-{batch_index}",
            public_job_id=parent_id,
            batch_index=batch_index,
            params={
                "prompt": "variant",
                "seed": seed,
                "workflow_json": {
                    "3": {"class_type": "KSampler", "inputs": {"seed": seed}},
                    "9": {"class_type": "SaveImage", "inputs": {}},
                },
            },
            submitted_at="t",
        )
        assert (
            q._save_job_outputs(
                fake,
                job,
                [
                    {
                        "filename": "ComfyUI.png",
                        "artifact_type": "image",
                        "mime_type": "image/png",
                        "source_node_id": "9",
                        "source_node_type": "SaveImage",
                        "output_key": "images",
                    }
                ],
            )
            == 1
        )

    with session_factory() as db:
        images = db.query(GeneratedImage).order_by(GeneratedImage.id.asc()).all()
        artifacts = (
            db.query(GeneratedArtifact).order_by(GeneratedArtifact.id.asc()).all()
        )

    assert len({image.image_path for image in images}) == 4
    assert {image.job_id for image in images} == {parent_id}
    assert [image.seed for image in images] == [101, 202, 303, 404]
    assert [
        json.loads(artifact.metadata_json)["batch_index"]
        for artifact in artifacts
    ] == [0, 1, 2, 3]
    assert [
        json.loads(artifact.metadata_json)["seed"] for artifact in artifacts
    ] == [101, 202, 303, 404]
    assert all(artifact.source_node_type == "SaveImage" for artifact in artifacts)
    assert all(parent_id in Path(image.image_path).name for image in images)
    assert all((gallery_dir / image.image_path).is_file() for image in images)


def test_film_work_directory_failure_keeps_recording_error_and_cleans_gallery(
    client, tmp_path, monkeypatch,
):
    from app.services import film_postprocess

    work_root = tmp_path / "film-work"
    work_root.write_bytes(b"keep")
    model = tmp_path / "film-model.pt"
    model.touch()
    gallery = tmp_path / "gallery"
    monkeypatch.setattr(q, "get_settings", lambda: SimpleNamespace(
        gallery_dir=str(gallery), film_model_path=str(model), film_work_dir=str(work_root),
    ))
    monkeypatch.setattr(film_postprocess.shutil, "which", lambda executable: "unused-ffmpeg")
    job = _set_running(
        workflow_json={"9": {"class_type": "VHS_VideoCombine"}},
        film_postprocess={"target_frames": 49, "total_seconds": 3},
    )
    fake = _queue()
    fake.get_history.return_value = {"pid": {
        "status": {"status_str": "success"},
        "outputs": {"9": {"gifs": [{"filename": "video.mp4", "type": "output"}]}},
    }}
    fake.fetch_image.return_value = b"video bytes"

    q._check_running_complete(fake)

    record = client.get(f"/api/generate/job/{job.job_id}").json()
    assert record["job_id"] == job.job_id
    assert record["status"] == "failed"
    assert record["failure_code"] == "recording_failed"
    assert record["recording_error"]["stage"] == "film_interpolation"
    assert not list(gallery.rglob("*.mp4"))
    assert work_root.read_bytes() == b"keep"
    assert "FILM_WORK_DIR" in record.get("failure_hint", "")
