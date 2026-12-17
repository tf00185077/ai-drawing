"""Publishing MCP tools never leak image locations."""
import json
from unittest.mock import Mock, patch

from mcp_server.tools.responses import envelope
from mcp_server.tools.publishing import publishing_manage, publishing_status

FORBIDDEN = {"image_url", "local_path", "image_path", "thumbnail", "thumbnail_url"}


def _keys(node):
    if isinstance(node, dict):
        for key, value in node.items():
            yield key
            yield from _keys(value)
    elif isinstance(node, list):
        for item in node:
            yield from _keys(item)


class FakeBackend:
    def get(self, path, params=None):
        if path == "publishing/state":
            return {
                "settings": {"publish_time": "20:00", "default_tier": "Free", "min_images": 3,
                             "max_images": 10, "paused": False},
                "pool": [7],
                "batches": [{"id": 1, "name": "b", "status": "ready", "queue_position": 1, "tier": "Free",
                             "image_ids": [5, 6], "post_url": None, "last_error_code": None,
                             "image_path": "x/5.png", "thumbnail": "t.png"}],
                "next_run": {"time": "2026-12-10T20:00", "batch_id": 1},
            }
        image_id = int(path.rsplit("/", 1)[1])
        return {"id": image_id, "prompt": f"p{image_id}", "created_at": "2026-12-01T00:00:00",
                "image_path": f"x/{image_id}.png", "image_url": f"http://h/{image_id}.png",
                "local_path": f"C:/g/{image_id}.png", "thumbnail": "t.png"}


def test_publishing_tools_never_return_image_locations():
    with patch("mcp_server.tools.publishing._get_client", return_value=FakeBackend()):
        out = json.loads(publishing_status())
    assert out["ok"] is True
    assert not FORBIDDEN & set(_keys(out))
    assert out["data"]["images"]["5"] == {"prompt": "p5", "created_at": "2026-12-01T00:00:00"}
    assert set(out["data"]["images"]) == {"5", "6", "7"}


def test_queue_and_pause_show_codex_ownership_instead_of_legacy_times():
    backend = FakeBackend()
    backend.patch = Mock(return_value={"paused": True, "publish_time": "20:00"})
    with patch("mcp_server.tools.publishing._get_client", return_value=backend):
        status = json.loads(publishing_status())["data"]
        paused = json.loads(publishing_manage("pause"))["data"]
    assert status["next_run"] == {"batch_id": 1, "scheduler": "codex"}
    assert "publish_time" not in status["settings"]
    assert paused == {"paused": True}


def test_post_capture_edit_returns_saved_order_without_filenames():
    backend = Mock()
    backend.patch.return_value = {
        "id": 5, "name": "Later", "status": "publishing", "image_ids": [2],
        "upload": {"attempt_id": 9, "captured_at": "2026-12-17T09:00:00+08:00",
                   "image_ids": [1, None], "names": ["private.png", "extra.png"],
                   "excluded": ["missing.png"], "files": ["C:/secret"], "confirmed": False},
    }
    with patch("mcp_server.tools.publishing._get_client", return_value=backend):
        response = publishing_manage("rename", batch_id=5, name="Later")
    assert ".png" not in response and "C:/secret" not in response
    batch = json.loads(response)["data"]
    assert batch["image_ids"] == [2] and batch["upload"]["image_ids"] == [1, None]
    assert batch["upload"]["captured_at"] and batch["upload"]["count"] == 2


def test_moving_to_uncaptured_batch_warns_about_the_source_upload():
    backend = Mock()
    backend.post.return_value = {
        "id": 8, "status": "draft", "image_ids": [7], "folder_error": "folder_conflict",
        "captured_batches": {"5": "2026-12-17T09:00:00+08:00"}, "files": ["C:/secret.png"],
    }
    with patch("mcp_server.tools.publishing._get_client", return_value=backend):
        response = publishing_manage("append", batch_id=8, image_ids=[7])
    result = json.loads(response)["data"]
    assert result.get("captured_batches") == {"5": "2026-12-17T09:00:00+08:00"}
    assert "unchanged" in result["edit_effect"] and "working" in result["edit_effect"]
    assert result["folder_error"] == "folder_conflict" and "secret.png" not in response


def test_withdraw_uses_one_batch_operation():
    backend = Mock()
    backend.post.return_value = None
    with patch("mcp_server.tools.publishing._get_client", return_value=backend):
        out = json.loads(publishing_manage("withdraw", image_ids=[3, 4]))
    assert out["data"] == {"withdrawn": [3, 4]}
    backend.post.assert_called_once_with("publishing/approvals/withdraw", json={"image_ids": [3, 4]})


def test_owner_can_clear_a_tier_override():
    backend = Mock()
    backend.patch.return_value = {"tier_override": None}
    with patch("mcp_server.tools.publishing._get_client", return_value=backend):
        out = json.loads(publishing_manage("clear_tier", batch_id=8))
    assert out["ok"] is True
    backend.patch.assert_called_once_with("publishing/batches/8", json={"tier_override": None})


def test_owner_can_remove_every_image_from_a_batch():
    backend = Mock()
    backend.put.return_value = {"image_ids": []}
    with patch("mcp_server.tools.publishing._get_client", return_value=backend):
        out = json.loads(publishing_manage("set_images", batch_id=8, image_ids=[]))
    assert out["ok"] is True
    backend.put.assert_called_once_with("publishing/batches/8/images", json={"image_ids": []})


def test_recovery_requires_the_attempt_observed_in_status():
    for action, args in (("retry", {}), ("resolve", {"published": False})):
        with patch("mcp_server.tools.publishing._get_client") as get_client:
            result = envelope(publishing_manage(action, batch_id=7, **args))
            assert result["error"]["code"] == "missing_argument"
            assert "publishing_status" in result["error"]["hint"]
            get_client.assert_not_called()
