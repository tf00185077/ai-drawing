"""Video upload staging admission uses the operation-owned directory."""
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.api import generate
from app.core import fixed_video_workflows
from app.main import app


@pytest.mark.parametrize("existing_path", ["blocked_directory", "reserved_destination"])
def test_animegen_staging_unavailable_preserves_existing_paths(tmp_path, monkeypatch, existing_path):
    staging = tmp_path / "staging"
    if existing_path == "blocked_directory":
        reserved = staging
    else:
        staging.mkdir()
        name = UUID(int=1)
        monkeypatch.setattr(fixed_video_workflows.uuid, "uuid4", lambda: name)
        reserved = staging / f"{name.hex}.png"
    reserved.write_bytes(b"existing data")
    monkeypatch.setattr(generate, "get_settings", lambda: SimpleNamespace(video_staging_dir=str(staging)))
    monkeypatch.setattr(generate, "submit", lambda params: pytest.fail("staging failure must stop submission"))

    response = TestClient(app, raise_server_exceptions=False).post(
        "/api/generate/video/animegen-i2v",
        data={"prompt": "A cup", "width": 512, "height": 512, "total_seconds": 3,
              "source_frames": 49, "film_target_frames": 49},
        files={"image": ("cup.png", b"\x89PNG\r\n\x1a\nfixture", "image/png")},
    )

    assert response.status_code == 503
    error = response.json()["detail"]
    assert error["code"] == "video_staging_unavailable"
    assert "VIDEO_STAGING_DIR" in error["hint"]
    assert reserved.read_bytes() == b"existing data"


def test_wan_staging_failure_survives_owned_upload_cleanup_error(
    tmp_path, monkeypatch, caplog,
):
    staging = tmp_path / "staging"
    staging.mkdir()
    name = UUID(int=1)
    first_upload = staging / f"{name.hex}.png"
    reserved_driver = staging / f"{name.hex}.mp4"
    reserved_driver.write_bytes(b"reserved driver")
    monkeypatch.setattr(fixed_video_workflows.uuid, "uuid4", lambda: name)
    monkeypatch.setattr(generate, "get_settings", lambda: SimpleNamespace(video_staging_dir=str(staging)))
    monkeypatch.setattr(generate, "submit", lambda params: pytest.fail("staging failure must stop submission"))
    unlink = Path.unlink

    def deny_owned_cleanup(path, *args, **kwargs):
        if path == first_upload:
            raise PermissionError("test denies cleanup of first owned upload")
        return unlink(path, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", deny_owned_cleanup)

    response = TestClient(app, raise_server_exceptions=False).post(
        "/api/generate/video/wan22-animate",
        data={"prompt": "A cup", "total_seconds": 3, "source_frames": 49, "film_target_frames": 49},
        files={
            "reference_image": ("cup.png", b"\x89PNG\r\n\x1a\nfixture", "image/png"),
            "driver_video": ("driver.mp4", b"\x00\x00\x00\x0cftypisom", "video/mp4"),
        },
    )

    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "video_staging_unavailable"
    assert "cleanup" in caplog.text.lower()
    assert first_upload.is_file()
    assert reserved_driver.read_bytes() == b"reserved driver"
