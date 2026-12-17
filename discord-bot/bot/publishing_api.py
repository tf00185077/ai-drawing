"""HTTP operations for the Discord publishing workflow."""
from urllib.parse import quote

import httpx

from .maintenance import Admission, MaintenanceClosed


class PublishingRequestError(Exception):
    def __init__(self, code: str, hint: str | None = None, *, uncertain: bool = False):
        super().__init__(code)
        self.code = code
        self.hint = hint
        self.uncertain = uncertain


class PublishingApi:
    def __init__(self, base_url: str, admission: Admission, *, client: httpx.AsyncClient | None = None):
        self.admission = admission
        self._client = client or httpx.AsyncClient(base_url=base_url, timeout=15.0)

    async def close(self):
        await self._client.aclose()

    async def _request(self, method: str, path: str, body: dict | None = None):
        self.admission.require("delivery" if path.startswith("/notifications") else "publishing")
        # Notification acknowledgment is deliberately retryable even if its reply is lost.
        mutation = method != "GET" and not path.startswith("/notifications/")
        try:
            response = await self._client.request(method, f"/api/publishing{path}", json=body,
                                                  headers=self.admission.headers())
            if self.admission.release and response.status_code in (409, 503):
                payload = response.json()
                detail = payload.get("detail") if isinstance(payload, dict) else None
                if isinstance(detail, dict) and detail.get("code") in ("release_closed", "release_stale"):
                    raise MaintenanceClosed("Discord publishing is held")
            if response.is_success:
                return None if response.status_code == 204 else response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise self._unavailable(uncertain=mutation) from exc

        if 400 <= response.status_code < 500:
            try:
                payload = response.json()
                detail = payload.get("error") if isinstance(payload, dict) else None
                if isinstance(detail, dict) and isinstance(detail.get("code"), str):
                    hint = detail.get("hint")
                    raise PublishingRequestError(detail["code"], hint if isinstance(hint, str) else None)
            except ValueError:
                pass
            raise PublishingRequestError(f"http_{response.status_code}")
        raise self._unavailable(uncertain=mutation)

    def _unavailable(self, *, uncertain: bool):
        if uncertain:
            self.admission.hold("publishing_mutation")
        return PublishingRequestError("backend_unavailable", uncertain=uncertain)

    async def state(self):
        return await self._request("GET", "/state")

    async def job_images(self, job_id: str):
        return await self._request("GET", f"/job-images/{quote(job_id, safe='')}")

    async def approve(
        self, image_ids: list[int], *, batch_id: int | None = None, new_batch_name: str | None = None,
    ):
        body = {"image_ids": image_ids, "via": "discord"}
        if batch_id is not None:
            body["batch_id"] = batch_id
        if new_batch_name is not None:
            body["new_batch_name"] = new_batch_name
        return await self._request("POST", "/approvals", body)

    async def mark_ready(self, batch_id: int):
        return await self._request("POST", f"/batches/{batch_id}/ready")

    async def set_paused(self, paused: bool):
        return await self._request("PATCH", "/settings", {"paused": paused})

    async def retry(self, batch_id: int, *, expected_attempt_id: int):
        return await self._request("POST", f"/batches/{batch_id}/retry", {"expected_attempt_id": expected_attempt_id})

    async def resolve(
        self, batch_id: int, *, expected_attempt_id: int, published: bool, post_url: str | None = None,
    ):
        body = {"published": published, "expected_attempt_id": expected_attempt_id}
        if post_url is not None:
            body["post_url"] = post_url
        return await self._request("POST", f"/batches/{batch_id}/resolve", body)

    async def notifications(self):
        return await self._request("GET", "/notifications")

    async def ack(self, attempt_id: int):
        await self._request("POST", f"/notifications/{attempt_id}/ack")
