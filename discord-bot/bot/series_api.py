"""Loopback bridge for the configured Discord owner and designated channel."""
import re

import httpx

from .api_client import BackendError, _backend_error
from .config import Config
from .maintenance import Admission, MaintenanceClosed


class SeriesApi:
    def __init__(self, config: Config, *, client: httpx.AsyncClient | None = None,
                 admission: Admission | None = None):
        if config.release and (not admission or admission.release != config.release):
            raise MaintenanceClosed("managed series requires Bot admission")
        self.admission = admission
        self._client = client or httpx.AsyncClient(base_url=config.backend_base_url, timeout=30, trust_env=False)
        self._headers = {
            **(admission.headers() if admission else {}),
            "Authorization": f"Bearer {config.series_token}",
            "X-Series-Scope": f"{config.guild_id}:{config.series_channel_id}:{config.owner_user_id}",
        }

    async def close(self):
        await self._client.aclose()

    async def _request(self, path, *, body=None, media_type=None, **params):
        if self.admission:
            if path.startswith("notifications"):
                self.admission.require("delivery")
            elif path.endswith(("/picker/queue", "/picker/save")):
                self.admission.require("publishing")
            else:
                self.admission.require("series")
        response = await self._client.request(
            "GET" if body is None else "POST", "/api/series/discord/" + path,
            headers=self._headers, params=params, json=body, follow_redirects=False,
        )
        if not response.is_success:
            raise _backend_error(response)
        if media_type:
            if response.headers.get("content-type") != media_type or not response.content:
                raise BackendError("Invalid series media")
            return response.content
        if response.status_code == 204:
            return None
        try:
            return response.json()
        except ValueError:
            raise BackendError("Invalid series response") from None

    async def options(self):
        return await self._request("options")

    async def pairs(self, selection):
        return await self._request("pairs", body=selection)

    async def preview(self, data):
        return await self._request("preview", body=data)

    async def start(self, request_key, preview):
        # The view retries exactly this key and snapshot if the response was lost.
        body = dict(preview)
        source = body.pop("input")
        return await self._request("start", body={"request_key": request_key, "input": source, "preview": body})

    async def history(self, offset=0):
        return (await self._request("runs", offset=offset, include_workbench=True))["items"]

    async def summary(self, run_id):
        return await self._request(f"runs/{run_id}/summary")

    async def picker(self, run_id):
        return await self._request(f"runs/{run_id}/picker")

    async def picker_sheet(self, run_id, numbers):
        return await self._request(f"runs/{run_id}/picker/sheet", body={"numbers": numbers},
                                   media_type="image/jpeg")

    async def picker_original(self, run_id, number):
        return await self._request(f"runs/{run_id}/picker/original", body={"numbers": [number]},
                                   media_type="image/png")

    async def set_picks(self, run_id, revision, numbers):
        return await self._request(f"runs/{run_id}/picker", body=dict(revision=revision, numbers=numbers))

    async def save_picks(self, run_id, revision, *, batch_id=None, batch_version=None, new_batch_name=None):
        return await self._request(f"runs/{run_id}/picker/save", body=dict(
            revision=revision, batch_id=batch_id, batch_version=batch_version, new_batch_name=new_batch_name,
        ))

    async def queue_picks(self, run_id, revision, batch_id):
        return await self._request(f"runs/{run_id}/picker/queue", body=dict(revision=revision, batch_id=batch_id))

    async def run(self, run_id):
        return await self._request(f"runs/{run_id}")

    async def pending_notifications(self):
        runs = []
        after = 0
        while True:
            page = (await self._request("notifications", after=after))["items"]
            runs.extend(page)
            if len(page) < 10:
                return runs
            if page[-1]["id"] <= after:
                raise BackendError("Invalid series cursor")
            after = page[-1]["id"]

    async def ack(self, run_id, revision):
        await self._request(f"notifications/{run_id}/ack", body={}, revision=revision)

    async def download(self, image_url):
        if not re.fullmatch(r"/gallery/series/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\.png", image_url):
            raise BackendError("Invalid series original")
        if self.admission:
            self.admission.require("delivery")
        response = await self._client.get(image_url, follow_redirects=False,
                                          headers=self.admission.headers() if self.admission else {})
        if not response.is_success:
            raise BackendError("Series original unavailable", response.status_code)
        return response.content
