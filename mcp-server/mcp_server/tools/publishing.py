"""
Publishing MCP Tools

Corresponds to: GET /api/publishing/state and the /api/publishing write routes.
Image IDs and text only: Gallery rows are reduced to prompt and created_at.
"""
import json
from typing import Any, Literal

from mcp_server.client import get_backend_client as _get_client
from mcp_server.tools.responses import error_json, exception_error_json

Action = Literal[
    "approve", "withdraw", "create_batch", "append", "set_images", "rename", "set_tier", "clear_tier",
    "ready", "draft", "retry", "reorder_queue", "pause", "resume", "resolve",
]

_BATCH_KEYS = (
    "id", "name", "status", "queue_position", "tier", "tier_override", "image_ids",
    "post_url", "last_error_code", "last_error_hint", "recovery_attempt_id",
)
_SETTINGS_KEYS = ("publish_time", "default_tier", "min_images", "max_images", "paused")


def _ok(tool: str, data: Any) -> str:
    return json.dumps({"ok": True, "tool": tool, "data": data}, ensure_ascii=False)


def _failure(tool: str, exc: Exception) -> str:
    """Surface the publishing {"error": {code, message, hint}} body as the error envelope."""
    import httpx

    if isinstance(exc, httpx.HTTPStatusError):
        try:
            body = exc.response.json()
        except ValueError:
            body = None
        err = body.get("error") if isinstance(body, dict) else None
        if isinstance(err, dict) and isinstance(err.get("code"), str):
            return json.dumps({
                "ok": False, "tool": tool,
                "error": {"code": err["code"], "message": str(err.get("message") or ""),
                          "hint": str(err.get("hint") or ""), "details": {}},
                "status_code": exc.response.status_code,
            }, ensure_ascii=False)
    return exception_error_json(tool, exc, where="backend")


def publishing_status() -> str:
    """Show the Patreon publishing queue: settings, approved pool, batches, next run, and each image's prompt and created_at. Returns IDs and text only, never image locations."""
    try:
        client = _get_client()
        state = client.get("publishing/state")
        batches = [{k: b.get(k) for k in _BATCH_KEYS} for b in state.get("batches", [])]
        pool = list(state.get("pool", []))
        next_run = state.get("next_run") or {}
        ids: list[int] = []
        for image_id in pool + [i for b in batches for i in b["image_ids"] or []]:
            if image_id not in ids:
                ids.append(image_id)
        images: dict[str, dict[str, Any]] = {}
        for image_id in ids:
            try:
                row = client.get(f"gallery/{image_id}")
                images[str(image_id)] = {"prompt": row.get("prompt"), "created_at": row.get("created_at")}
            except Exception:
                images[str(image_id)] = {"prompt": None, "created_at": None}
        settings = state.get("settings") or {}
        return _ok("publishing_status", {
            "settings": {k: settings.get(k) for k in _SETTINGS_KEYS},
            "pool": pool,
            "batches": batches,
            "next_run": {"time": next_run.get("time"), "batch_id": next_run.get("batch_id")},
            "images": images,
        })
    except Exception as e:
        return _failure("publishing_status", e)


def publishing_manage(
    action: Action,
    image_ids: list[int] | None = None,
    batch_id: int | None = None,
    batch_ids: list[int] | None = None,
    name: str | None = None,
    tier: str | None = None,
    published: bool | None = None,
    post_url: str | None = None,
    expected_attempt_id: int | None = None,
) -> str:
    """Manage the Patreon publishing queue by IDs and text. Actions: approve/withdraw (image_ids), create_batch (name?, image_ids?), append/set_images (batch_id, image_ids), rename (batch_id, name), set_tier (batch_id, tier), clear_tier/ready/draft (batch_id), retry (batch_id, expected_attempt_id), reorder_queue (batch_ids), pause/resume, resolve (batch_id, published, post_url?, expected_attempt_id). Use an empty image list with set_images to return all members to the pool."""
    tool = "publishing_manage"
    missing = None
    if action in {"append", "set_images", "rename", "set_tier", "clear_tier", "ready", "draft", "retry", "resolve"} and batch_id is None:
        missing = "batch_id"
    elif action in {"approve", "withdraw", "append"} and not image_ids:
        missing = "image_ids"
    elif action == "set_images" and image_ids is None:
        missing = "image_ids"
    elif action == "rename" and name is None:
        missing = "name"
    elif action == "set_tier" and tier is None:
        missing = "tier"
    elif action == "reorder_queue" and not batch_ids:
        missing = "batch_ids"
    elif action == "resolve" and published is None:
        missing = "published"
    elif action in {"retry", "resolve"} and (type(expected_attempt_id) is not int or expected_attempt_id < 1):
        return error_json(tool, "missing_argument", f"action '{action}' requires a positive expected_attempt_id",
                          details={"action": action, "argument": "expected_attempt_id"},
                          hint="Read publishing_status and pass this batch's recovery_attempt_id as expected_attempt_id.")
    if missing:
        return error_json(tool, "missing_argument", f"action '{action}' requires {missing}",
                          details={"action": action, "argument": missing},
                          hint=f"Provide {missing} and retry.")
    try:
        c = _get_client()
        bp = f"publishing/batches/{batch_id}"
        if action == "approve":
            resp = c.post("publishing/approvals", json={"image_ids": image_ids, "via": "mcp"})
        elif action == "withdraw":
            c.post("publishing/approvals/withdraw", json={"image_ids": image_ids})
            resp = {"withdrawn": list(image_ids)}
        elif action == "create_batch":
            body: dict[str, Any] = {}
            if name is not None:
                body["name"] = name
            if image_ids:
                body["image_ids"] = image_ids
            resp = c.post("publishing/batches", json=body)
        elif action == "append":
            resp = c.post(f"{bp}/images", json={"image_ids": image_ids})
        elif action == "set_images":
            resp = c.put(f"{bp}/images", json={"image_ids": image_ids})
        elif action == "rename":
            resp = c.patch(bp, json={"name": name})
        elif action in {"set_tier", "clear_tier"}:
            resp = c.patch(bp, json={"tier_override": tier if action == "set_tier" else None})
        elif action in {"ready", "draft"}:
            resp = c.post(f"{bp}/{action}", json={})
        elif action == "retry":
            resp = c.post(f"{bp}/retry", json={"expected_attempt_id": expected_attempt_id})
        elif action == "reorder_queue":
            resp = c.put("publishing/queue", json={"batch_ids": batch_ids})
        elif action in {"pause", "resume"}:
            resp = c.patch("publishing/settings", json={"paused": action == "pause"})
        else:  # resolve
            body = {"published": published, "expected_attempt_id": expected_attempt_id}
            if post_url is not None:
                body["post_url"] = post_url
            resp = c.post(f"{bp}/resolve", json=body)
        return _ok(tool, resp)
    except Exception as e:
        return _failure(tool, e)
