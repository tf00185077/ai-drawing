"""Publishing MCP tools never leak image locations."""
import json
from unittest.mock import patch

from mcp_server.tools.publishing import publishing_status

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
