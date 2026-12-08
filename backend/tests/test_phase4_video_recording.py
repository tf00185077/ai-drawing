from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess

import pytest
from sqlalchemy import event

from app.core import queue
from app.db import database
from app.db.models import GeneratedArtifact
from backend.tests.test_phase4_video import create_still, rig


VIDEO_BYTES = b"staged final video for the ffprobe transport fixture"


@pytest.fixture
def completed_clip(rig, monkeypatch):
    original, source_id = create_still(rig)
    rig.original = original
    rig.source_id = source_id
    rig.job_id = rig.phase4.submit_phase4_video(
        rig.db, source_image_artifact_id=source_id, motion_prompt="A slow blink."
    )
    queue._process_pending()

    rig.final_file = {"filename": "clip.mp4", "subfolder": "video", "type": "output"}
    rig.entry = {
        "status": {"status_str": "success"},
        "outputs": {
            "110": {"videos": [{"filename": "raw.mp4", "type": "output"}]},
            "108": {"images": [rig.final_file]},
        },
    }
    monkeypatch.setattr(rig.comfy, "get_queue", lambda: {"queue_pending": [], "queue_running": []}, raising=False)
    monkeypatch.setattr(rig.comfy, "get_history", lambda _: {"local-prompt": rig.entry}, raising=False)
    def fetch(filename, *, subfolder, ftype):
        assert (filename, subfolder, ftype) == ("clip.mp4", "video", "output")
        return VIDEO_BYTES

    monkeypatch.setattr(rig.comfy, "fetch_image", fetch, raising=False)
    rig.probe = {
        "streams": [{
            "codec_name": "h264", "codec_type": "video", "width": 512, "height": 512,
            "r_frame_rate": "16/1", "avg_frame_rate": "16/1", "nb_read_frames": "49",
        }],
        "format": {
            "format_name": "mov,mp4,m4a,3gp,3g2,mj2", "duration": "3.062500",
            "tags": {"major_brand": "isom"},
        },
    }

    def probe(argv, *, timeout, **_):
        assert 0 < timeout <= 30
        assert "-count_frames" in argv
        path = Path(argv[-1])
        assert not path.is_relative_to(Path(rig.settings.gallery_dir))
        assert path.read_bytes() == VIDEO_BYTES
        return subprocess.CompletedProcess(argv, 0, stdout=json.dumps(rig.probe), stderr="")

    monkeypatch.setattr("shutil.which", lambda name: "ffprobe" if name == "ffprobe" else None)
    monkeypatch.setattr(subprocess, "run", probe)
    return rig


def test_only_validated_final_video_is_published_with_canonical_lineage(completed_clip):
    rig = completed_clip
    queue._check_running_complete(rig.comfy)

    rows = rig.db.query(GeneratedArtifact).filter_by(job_id=rig.job_id).all()
    assert len(rows) == 1
    clip = rows[0]
    assert clip.id != rig.source_id
    assert (clip.artifact_type, clip.mime_type, clip.source_node_id, clip.source_node_type) == (
        "video", "video/mp4", "108", "SaveVideo",
    )
    assert (clip.width, clip.height, clip.fps, clip.frame_count, clip.duration) == (512, 512, 16, 49, 3.0625)
    assert clip.prompt == "A slow blink."
    workflow = rig.comfy.prompts[0]
    assert json.loads(clip.workflow_json) == workflow
    metadata = json.loads(clip.metadata_json)
    assert metadata["source_image_artifact_id"] == rig.source_id
    assert metadata["seed"] == workflow["3"]["inputs"]["seed"]
    assert metadata["execution_target"] == "local"
    assert metadata["phase4_profile"] == "wan22_ti2v_film_v1"
    assert metadata["timeline_span_seconds"] == 3.0
    assert metadata["container_duration_seconds"] == 3.0625
    assert metadata["codec"] == "h264"
    assert metadata["container"] == "mp4"
    bindings = rig.resources.bind_phase4_resources(rig.db, rig.settings, rig.comfy.nodes)
    assert metadata["resource_bindings"] == {
        role: {"resource_id": data["resource_id"], "sha256": data["sha256"]}
        for role, data in bindings.items()
    }
    assert (Path(rig.settings.gallery_dir) / clip.gallery_path).read_bytes() == VIDEO_BYTES
    assert len(list(Path(rig.settings.gallery_dir).rglob("*.mp4"))) == 1
    assert not rig.comfy.uploads[0][0].exists()


@pytest.mark.parametrize("case", [
    "wrong_node", "multiple_final_files", "temporary_file", "wrong_extension", "wrong_codec",
    "wrong_brand", "wrong_dimensions", "wrong_decoded_count", "wrong_rate", "wrong_duration",
    "timeout", "missing_probe", "decode_error",
])
def test_invalid_final_output_cannot_fall_back_or_publish(completed_clip, monkeypatch, case):
    rig = completed_clip
    stream, container = rig.probe["streams"][0], rig.probe["format"]
    if case == "wrong_node":
        del rig.entry["outputs"]["108"]
    elif case == "multiple_final_files":
        rig.entry["outputs"]["108"]["images"].append({**rig.final_file, "filename": "second.mp4"})
    elif case == "temporary_file":
        rig.final_file["type"] = "temp"
    elif case == "wrong_extension":
        rig.final_file["filename"] = "clip.webm"
    elif case == "wrong_codec":
        stream["codec_name"] = "hevc"
    elif case == "wrong_brand":
        container["tags"]["major_brand"] = "qt  "
    elif case == "wrong_dimensions":
        stream["width"] = 768
    elif case == "wrong_decoded_count":
        stream.update(nb_frames="49", nb_read_frames="48")
    elif case == "wrong_rate":
        stream["avg_frame_rate"] = "15/1"
    elif case == "wrong_duration":
        container["duration"] = "3.125001"
    elif case == "missing_probe":
        monkeypatch.setattr("shutil.which", lambda _: None)
    elif case == "decode_error":
        monkeypatch.setattr(subprocess, "run", lambda argv, **_: subprocess.CompletedProcess(
            argv, 0, stdout=json.dumps(rig.probe), stderr="Error decoding a frame",
        ))
    else:
        def expire(argv, *, timeout, **_):
            raise subprocess.TimeoutExpired(argv, timeout)
        monkeypatch.setattr(subprocess, "run", expire)

    queue._check_running_complete(rig.comfy)
    failure = queue.get_job_status(rig.job_id)
    assert failure["failure_code"] == "video_output_invalid"
    assert failure["failure_hint"]
    assert_no_clip(rig)


@pytest.mark.parametrize("stage", ["artifact_fetch", "gallery_write", "artifact_recording"])
def test_failed_fetch_write_or_database_commit_leaves_no_completed_video(completed_clip, monkeypatch, stage):
    rig = completed_clip

    def fail(*args, **kwargs):
        raise OSError("test recording transport failed")

    if stage == "artifact_fetch":
        monkeypatch.setattr(rig.comfy, "fetch_image", fail)
    elif stage == "gallery_write":
        write_bytes = Path.write_bytes

        def interrupted_write(path, data):
            if path.is_relative_to(rig.original.parent):
                write_bytes(path, data[:4])
                assert not list(rig.original.parent.rglob("*.mp4"))
                fail()
            return write_bytes(path, data)

        monkeypatch.setattr(Path, "write_bytes", interrupted_write)
    else:
        event.listen(database.SessionLocal, "before_commit", fail, once=True)

    queue._check_running_complete(rig.comfy)
    failure = queue.get_job_status(rig.job_id)
    assert failure["failure_code"] == "recording_failed"
    assert failure["recording_error"]["stage"] == stage
    assert failure["failure_hint"]
    assert_no_clip(rig)


def test_existing_gallery_target_is_preserved(completed_clip, monkeypatch):
    rig = completed_clip
    date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    suffix = "a" * 24
    monkeypatch.setattr(queue.secrets, "token_hex", lambda _: suffix)
    reserved = rig.original.parent / date / f"{rig.job_id}-{suffix}" / "clip.mp4"
    reserved.parent.mkdir(parents=True)
    reserved.write_bytes(b"already owned")

    queue._check_running_complete(rig.comfy)
    failure = queue.get_job_status(rig.job_id)
    assert failure is not None
    assert failure["recording_error"]["stage"] == "gallery_write"
    assert reserved.read_bytes() == b"already owned"
    assert rig.db.query(GeneratedArtifact).filter_by(job_id=rig.job_id).count() == 0
    assert set(rig.original.parent.rglob("*.*")) == {rig.original, reserved}


def test_interpolation_error_does_not_publish_the_raw_clip(completed_clip, monkeypatch):
    rig = completed_clip
    rig.entry["status"] = {"status_str": "error"}
    cleanup = queue._cleanup_staged_inputs

    def cleanup_without_losing_job(job):
        assert queue.get_job_status(rig.job_id)["status"] == "running"
        cleanup(job)

    monkeypatch.setattr(queue, "_cleanup_staged_inputs", cleanup_without_losing_job)
    queue._check_running_complete(rig.comfy)

    failure = queue.get_job_status(rig.job_id)
    assert failure["status"] == "failed"
    assert failure["failure_hint"]
    assert_no_clip(rig)


def assert_no_clip(rig):
    assert rig.db.query(GeneratedArtifact).filter_by(job_id=rig.job_id).count() == 0
    assert list(Path(rig.settings.gallery_dir).rglob("*.*")) == [rig.original]
    assert not list(Path(rig.settings.output_dir).rglob("*.*"))
