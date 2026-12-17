"""backend HTTP 包裝——唯一知道 backend 契約的地方。"""
from dataclasses import dataclass
from urllib.parse import quote

import httpx
from .maintenance import Admission, guarded

from .validation import build_gallery_download_url


class BackendError(Exception):
    def __init__(self, message: str, status_code: int | None = None, *,
                 code: str | None = None, hint: str | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.hint = hint


@dataclass(frozen=True)
class SharedStyleSummary:
    id: str
    title: str


@dataclass(frozen=True)
class SharedStyleDefaults:
    revision: int
    positive_prompt: str
    negative_prompt: str
    width: int
    height: int


def _confirmed_backend_rejection(error: Exception) -> bool:
    # Explicit validation/auth/routing refusals happen before job admission.
    # Timeouts, conflict/unknown outcomes and server failures remain uncertain.
    return isinstance(error, BackendError) and (
        error.status_code in {400, 401, 403, 404, 405, 413, 415, 422}
        or error.code in {"release_closed", "release_stale"}
    )


_DRAW_REFUSALS = {
    409: {
        "recipe_archived",
        "recipe_incompatible_template",
        "recipe_incomplete",
        "recipe_resource_mismatch",
        "recipe_resource_unmeasured",
        "recipe_revision_conflict",
        "recipe_unshared",
    },
    503: {"queue_full", "recipe_inventory_unavailable"},
}


def _confirmed_draw_rejection(error: Exception) -> bool:
    # These structured refusals are documented to occur before recipe admission.
    return isinstance(error, BackendError) and (
        _confirmed_backend_rejection(error)
        or error.code in _DRAW_REFUSALS.get(error.status_code, ())
    )


def _backend_error(response: httpx.Response) -> BackendError:
    try:
        data = response.json()
    except ValueError:
        data = response.text or f"HTTP {response.status_code}"
    detail = data.get("detail", data) if isinstance(data, dict) else data
    if isinstance(detail, dict):
        code, hint = detail.get("code"), detail.get("hint")
        return BackendError(
            str(detail.get("message") or detail.get("error") or detail),
            response.status_code,
            code=code if isinstance(code, str) else None,
            hint=hint if isinstance(hint, str) else None,
        )
    return BackendError(str(detail), response.status_code)


class ApiClient:
    def __init__(self, base_url: str, client: httpx.AsyncClient | None = None):
        self.admission: Admission | None = None
        self._base_url = base_url.rstrip("/")
        self._client = client or httpx.AsyncClient(base_url=self._base_url, timeout=30.0)

    def bind(self, admission: Admission):
        self.admission = admission
        self._client.headers.update(admission.headers())

    async def close(self):
        await self._client.aclose()

    def _check(self, response: httpx.Response) -> httpx.Response:
        if response.status_code >= 400:
            raise _backend_error(response)
        return response

    async def list_shared_styles(self) -> list[SharedStyleSummary]:
        response = self._check(await self._client.get(
            "/api/recipes", params={"shared_styles": "true"},
        ))
        return [
            SharedStyleSummary(id=item["id"], title=item["title"])
            for item in response.json()["items"]
        ]

    async def get_shared_style_defaults(self, recipe_id: str) -> SharedStyleDefaults:
        response = self._check(await self._client.get(f"/api/recipes/{quote(recipe_id, safe='')}"))
        recipe = response.json()
        if recipe["archived"]:
            raise BackendError("Recipe is archived.", 409, code="recipe_archived")
        if recipe["kind"] != "image" or not recipe["shared_style"]:
            raise BackendError("Recipe is no longer shared.", 409, code="recipe_unshared")
        return SharedStyleDefaults(
            revision=recipe["revision"],
            positive_prompt=recipe["positive_prompt"],
            negative_prompt=recipe["negative_prompt"],
            width=recipe["sampling"]["width"],
            height=recipe["sampling"]["height"],
        )

    @guarded('submit', reject=True, known_rejection=_confirmed_draw_rejection)
    async def submit_draw(
        self, recipe_id: str, *, expected_revision: int, positive_prompt: str,
        negative_prompt: str, width: int, height: int, count: int,
    ) -> str:
        response = self._check(await self._client.post("/api/recipes/generate", json={
            "recipe_id": recipe_id,
            "draw_overrides": {
                "expected_revision": expected_revision,
                "positive_prompt": positive_prompt,
                "negative_prompt": negative_prompt,
                "width": width,
                "height": height,
                "count": count,
            },
        }))
        return response.json()["job_id"]

    @guarded('submit', reject=True, known_rejection=_confirmed_backend_rejection)
    async def submit_fixed_video(
        self, endpoint: str, *, files: dict[str, tuple[str, bytes, str]], prompt: str,
        negative_prompt: str | None, total_seconds: float, source_frames: int,
        film_target_frames: int, width: int | None = None, height: int | None = None,
        execution_target: str = "local",
    ) -> str:
        data = {
            "prompt": prompt,
            "total_seconds": str(total_seconds),
            "source_frames": str(source_frames),
            "film_target_frames": str(film_target_frames),
            "execution_target": execution_target,
        }
        if width is not None:
            data["width"] = str(width)
        if height is not None:
            data["height"] = str(height)
        if negative_prompt is not None:
            data["negative_prompt"] = negative_prompt
        response = self._check(await self._client.post(endpoint, data=data, files=files, timeout=120.0))
        return response.json()["job_id"]

    @guarded('submit', reject=True, known_rejection=_confirmed_backend_rejection)
    async def submit_animegen_i2v(self, *, image: tuple[str, bytes, str], prompt: str,
                                  negative_prompt: str | None, width: int, height: int,
                                  total_seconds: float, source_frames: int,
                                  film_target_frames: int,
                                  execution_target: str = "local") -> str:
        return await self.submit_fixed_video(
            "/api/generate/video/animegen-i2v", files={"image": image}, prompt=prompt,
            negative_prompt=negative_prompt, width=width, height=height,
            total_seconds=total_seconds, source_frames=source_frames,
            film_target_frames=film_target_frames,
            execution_target=execution_target,
        )

    @guarded('submit', reject=True, known_rejection=_confirmed_backend_rejection)
    async def submit_minimax_h3_i2v(
        self, *, image: tuple[str, bytes, str], prompt: str,
        width: int, height: int, total_seconds: int,
    ) -> str:
        data = {
            "prompt": prompt,
            "width": str(width),
            "height": str(height),
            "total_seconds": str(total_seconds),
        }
        response = self._check(await self._client.post(
            "/api/generate/video/minimax-h3-i2v",
            data=data,
            files={"image": image},
            timeout=120.0,
        ))
        return response.json()["job_id"]

    @guarded('submit', reject=True, known_rejection=_confirmed_backend_rejection)
    async def submit_wan22_animate(self, *, reference_image: tuple[str, bytes, str],
                                   driver_video: tuple[str, bytes, str], prompt: str,
                                   negative_prompt: str | None, total_seconds: float,
                                   source_frames: int, film_target_frames: int,
                                   execution_target: str = "local") -> str:
        return await self.submit_fixed_video(
            "/api/generate/video/wan22-animate",
            files={"reference_image": reference_image, "driver_video": driver_video}, prompt=prompt,
            negative_prompt=negative_prompt, total_seconds=total_seconds,
            source_frames=source_frames, film_target_frames=film_target_frames,
            execution_target=execution_target,
        )

    async def get_job(self, job_id: str) -> dict:
        r = self._check(await self._client.get(f"/api/generate/job/{job_id}"))
        return r.json()

    async def list_job_images(self, job_id: str) -> list[dict]:
        r = self._check(await self._client.get(
            "/api/gallery/", params={"image_name": job_id[:8], "limit": 8}
        ))
        return r.json().get("items", [])

    async def download(self, image_url: str) -> bytes:
        r = self._check(await self._client.get(image_url))
        return r.content

    async def collect_job_result(self, job_id: str) -> dict:
        job = await self.get_job(job_id)
        status = job.get("status")
        if status in ("queued", "running"):
            return {"status": status}
        if status == "failed":
            return {
                "status": "failed",
                "error": job.get("error"),
                "node_errors": job.get("node_errors", []),
                "batch_total": job.get("batch_total"),
                "batch_completed": job.get("batch_completed"),
                "batch_failed": job.get("batch_failed"),
                "failed_members": job.get("failed_members", []),
            }
        if status != "completed":
            return {"status": status}
        artifacts = job.get("artifacts") or []
        items = [
            {
                "image_url": f"/gallery/{str(artifact['gallery_path']).lstrip('/')}",
            }
            for artifact in artifacts
            if artifact.get("source_node_type") in {"SaveImage", "SaveVideo"}
            and str(artifact.get("mime_type") or "").split("/", 1)[0] in {"image", "video"}
            and artifact.get("gallery_path")
        ]
        # Legacy completed jobs may not expose artifact metadata. Only those
        # jobs use the older filename-prefix Gallery lookup.
        if not items and job.get("batch_total") is None:
            items = await self.list_job_images(job_id)
        images: list[tuple[str, bytes]] = []
        urls: list[str] = []
        for item in items:
            image_url = item.get("image_url")
            if not image_url:
                continue
            data = await self.download(image_url)
            filename = image_url.rsplit("/", 1)[-1]
            images.append((filename, data))
            urls.append(build_gallery_download_url(self._base_url, image_url))
        return {
            "status": "completed",
            "images": images,
            "artifacts": images,
            "urls": urls,
            "batch_total": job.get("batch_total"),
            "batch_completed": job.get("batch_completed"),
            "batch_failed": job.get("batch_failed"),
            "failed_members": job.get("failed_members", []),
        }
