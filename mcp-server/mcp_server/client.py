"""
Backend API Client 抽象層

透過 Protocol 定義介面，業務邏輯依賴抽象，具體實作可替換（測試 mock、不同 base URL）。
"""
from typing import Any, Protocol

from mcp_server.release import transport_options


# Civitai import and resource acquisition fetch remote metadata (with
# retries) and admit destination files before answering.
_CIVITAI_IMPORT_TIMEOUT_SECONDS = 300.0
_CIVITAI_IMPORT_PATHS = frozenset({
    "civitai/generate-like",
    "civitai/source-info",
    "civitai/resources/acquire",
})


class BackendApiClient(Protocol):
    """Backend API 呼叫介面"""

    def get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """GET 請求"""
        ...

    def post(self, path: str, json: dict[str, Any] | None = None) -> dict[str, Any]:
        """POST 請求"""
        ...

    def put(self, path: str, json: dict[str, Any] | None = None) -> dict[str, Any]:
        """PUT 請求"""
        ...

    def patch(self, path: str, json: dict[str, Any] | None = None) -> dict[str, Any]:
        """PATCH 請求"""
        ...

    def delete(self, path: str) -> dict[str, Any]:
        """DELETE 請求"""
        ...


class HttpBackendClient:
    """以 httpx 實作的 Backend API Client"""

    def __init__(self, base_url: str, timeout: float = 60.0) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

    def _url(self, path: str) -> str:
        p = path if path.startswith("/") else f"/{path}"
        return f"{self._base_url}{p}"

    def _timeout_for(self, path: str) -> float:
        """Give remote-metadata routes room; everything else stays snappy."""
        normalized = path.lstrip("/")
        if normalized in _CIVITAI_IMPORT_PATHS:
            return max(self._timeout, _CIVITAI_IMPORT_TIMEOUT_SECONDS)
        return self._timeout

    def get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        import httpx

        url = self._url(path)
        with httpx.Client(timeout=self._timeout_for(path), **transport_options()) as client:
            resp = client.get(url, params=params or {})
            resp.raise_for_status()
            return resp.json() if resp.content else {}

    async def get_async(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """Cancellable read; the caller owns any overall deadline.

        Async I/O lets a surrounding AnyIO deadline abort connection, headers
        and incremental body reads. The ordinary HTTP inactivity timeout is
        still a secondary bound, never a replacement for that deadline.
        Existing synchronous clients and their defaults are unchanged.
        """
        import httpx

        async with httpx.AsyncClient(timeout=self._timeout_for(path), **transport_options()) as client:
            resp = await client.get(self._url(path), params=params or {})
            resp.raise_for_status()
            return resp.json() if resp.content else {}

    def post(self, path: str, json: dict[str, Any] | None = None) -> dict[str, Any]:
        import httpx

        url = self._url(path)
        with httpx.Client(timeout=self._timeout_for(path), **transport_options()) as client:
            resp = client.post(url, json=json or {})
            resp.raise_for_status()
            return resp.json() if resp.content else {}

    def put(self, path: str, json: dict[str, Any] | None = None) -> dict[str, Any]:
        import httpx

        url = self._url(path)
        with httpx.Client(timeout=self._timeout, **transport_options()) as client:
            resp = client.put(url, json=json or {})
            resp.raise_for_status()
            return resp.json() if resp.content else {}

    def patch(self, path: str, json: dict[str, Any] | None = None) -> dict[str, Any]:
        import httpx

        url = self._url(path)
        with httpx.Client(timeout=self._timeout, **transport_options()) as client:
            resp = client.patch(url, json=json or {})
            resp.raise_for_status()
            return resp.json() if resp.content else {}

    def delete(self, path: str) -> dict[str, Any]:
        import httpx

        url = self._url(path)
        with httpx.Client(timeout=self._timeout, **transport_options()) as client:
            resp = client.delete(url)
            resp.raise_for_status()
            return resp.json() if resp.content else {}


def get_backend_client() -> HttpBackendClient:
    """Build the configured client without importing tool registration."""
    from mcp_server.config import get_mcp_settings
    return HttpBackendClient(base_url=f"{get_mcp_settings().backend_api_url}/api")
