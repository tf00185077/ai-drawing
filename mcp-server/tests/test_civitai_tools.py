"""Civitai best-effort MCP tool contract tests."""
from __future__ import annotations

from unittest.mock import MagicMock, patch


from mcp_server.tools.civitai import (
    civitai_resource_acquire,
)


def test_resource_acquire_posts_locator() -> None:
    mock_client = MagicMock()
    mock_client.post.return_value = {
        "status": "downloading",
        "resource": {"acquisition_id": 3, "resource_name": "model.safetensors"},
    }

    with patch("mcp_server.tools.civitai._get_client", return_value=mock_client):
        result = civitai_resource_acquire("https://civitai.com/models/376130?modelVersionId=2940478")

    assert result["ok"] is True
    assert result["resource"]["acquisition_id"] == 3
    mock_client.post.assert_called_once_with(
        "civitai/resources/acquire",
        json={"locator": "https://civitai.com/models/376130?modelVersionId=2940478"},
    )
