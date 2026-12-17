"""Retired Chrome publisher. The current Codex workflow is in publisher/README.md."""
import argparse
import logging
import os
from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import datetime, timezone

import httpx

from .config import ConfigError, load
from .page import PageError, PatreonPage, PublishNotAttempted, open_chrome

log = logging.getLogger(__name__)
_SKIP_CODES = {"not_due", "paused", "nothing_ready"}
_BLOCK_CODES = {
    "tier_not_set", "image_file_missing", "batch_too_small", "batch_too_large", "invalid_settings",
}


class ClaimRejected(Exception):
    pass


class PublishingAPI:
    def __init__(self, client: httpx.Client):
        self.client = client

    def claim(self) -> dict:
        response = self.client.post("/api/publishing/claims")
        if response.status_code == 409:
            error = response.json().get("error", {})
            code = error.get("code") if isinstance(error, dict) else None
            if isinstance(code, str) and code in _SKIP_CODES | _BLOCK_CODES:
                raise ClaimRejected(code)
        response.raise_for_status()
        return response.json()

    def report(self, attempt_id: int, details: dict) -> None:
        self.client.post(
            f"/api/publishing/attempts/{attempt_id}/report", json=details
        ).raise_for_status()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _validate_claim(claim: dict) -> datetime:
    for field in ("attempt_id", "batch_id"):
        if type(claim[field]) is not int or claim[field] < 1:
            raise ValueError(field)
    for field in ("title", "tier"):
        if not isinstance(claim[field], str) or not claim[field].strip():
            raise ValueError(field)
    files = claim["files"]
    if not isinstance(files, list) or not files or not all(
        isinstance(file, str) and file.strip() for file in files
    ):
        raise ValueError("files")
    deadline = datetime.fromisoformat(claim["publish_before"])
    if deadline.utcoffset() is None:
        raise ValueError("publish_before")
    return deadline


def run_once(
    api: PublishingAPI, page_factory: Callable[[], AbstractContextManager[PatreonPage]],
) -> str:
    try:
        claim = api.claim()
    except ClaimRejected as exc:
        return str(exc)
    except (httpx.HTTPError, ValueError, AttributeError):
        return "claim_lost"

    try:
        deadline = _validate_claim(claim)
    except (ValueError, KeyError, TypeError):
        return "invalid_claim"

    page = None
    post_url = None
    entered_publish = False
    error_code = "timeout"
    try:
        if deadline <= _now():
            raise PublishNotAttempted("timeout")
        with page_factory() as page:
            page.prepare(claim["title"], claim["tier"], claim["files"])
            if deadline <= _now():
                raise PublishNotAttempted("timeout")
            entered_publish = True
            post_url = page.publish(deadline)
            if not post_url:
                raise PageError("layout_changed")
    except PublishNotAttempted as exc:
        entered_publish = False
        error_code = exc.code
    except Exception as exc:
        error_code = exc.code if isinstance(exc, PageError) else "layout_changed"
        if post_url:
            log.warning("Browser cleanup failed after confirming the published post.")

    if post_url:
        result = {"outcome": "published", "post_url": post_url}
    else:
        result = {
            "outcome": "unknown_after_publish" if entered_publish else "failed_before_publish",
            "error_code": error_code,
        }
    if page is not None and page.draft_url:
        result["draft_url"] = page.draft_url
    try:
        api.report(claim["attempt_id"], result)
    except httpx.HTTPError:
        return "report_lost"
    return result["outcome"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", help="Absolute path to the private publisher configuration")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if args.config:
        os.environ["PUBLISHER_CONFIG_FILE"] = args.config
    try:
        config = load()
    except ConfigError:
        log.error("config_invalid")
        return 1

    with httpx.Client(base_url=config.backend_url, timeout=20, trust_env=False) as client:
        outcome = run_once(PublishingAPI(client), lambda: open_chrome(config))
    if outcome not in _SKIP_CODES:
        log.info("%s", outcome)
    return 0 if outcome in _SKIP_CODES | {"published"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
