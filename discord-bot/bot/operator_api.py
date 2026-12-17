"""Loopback-only operator API for constrained generation-result delivery."""
from __future__ import annotations

import hmac
import json
import re
from dataclasses import dataclass
from typing import Mapping, cast

import discord
from aiohttp import web

from .delivery import DeliveryError, ResultDeliveryService, SendMessage
from .publishing_views import is_age_restricted
from .main_types import normalize_job_id
from .maintenance import Admission, MaintenanceClosed


@dataclass(frozen=True)
class OperatorConfig:
    token: str
    destinations: Mapping[str, int]
    port: int


class OperatorDeliveryServer:
    """Accept only authenticated job+alias delivery requests; no generic send API."""

    def __init__(
        self,
        client: discord.Client,
        delivery: ResultDeliveryService,
        config: OperatorConfig,
        guild_id: int,
    ) -> None:
        self._client = client
        self._delivery = delivery
        self._config = config
        self._guild_id = guild_id
        self._runner: web.AppRunner | None = None
        self.admission=getattr(delivery,'admission',None) or Admission(owner='operator',epoch='standalone',version='maintenance-v1')

    async def start(self) -> None:
        if self._runner is not None:
            return
        app = web.Application(client_max_size=4096)
        app.router.add_post("/operator/v1/deliver-result", self._handle_delivery)
        app.router.add_get('/operator/v1/maintenance/status', self._handle_status)
        app.router.add_post('/operator/v1/maintenance/close', self._handle_close)
        self._runner = web.AppRunner(app, access_log=None, handler_cancellation=False)
        await self._runner.setup()
        site = web.TCPSite(self._runner, "127.0.0.1", self._config.port)
        await site.start()

    async def close(self, timeout: float = 30.0) -> bool:
        status=await self.admission.drain(timeout)
        if status['active']:return False
        if self._runner is not None:
            await self._runner.cleanup()
            self._runner = None
        return True

    def _authorized(self, request):
        return hmac.compare_digest(request.headers.get('Authorization',''),f'Bearer {self._config.token}')

    def _probe_authorized(self, request, nonce):
        if self.admission.release is None or not re.fullmatch(r"[0-9a-f]{32}", nonce):
            return False
        supplied = request.headers.get("X-AI-Drawing-Proof", "")
        expected = hmac.new(self._config.token.encode(), b"probe:" + nonce.encode(), "sha256").hexdigest()
        return supplied.isascii() and hmac.compare_digest(supplied, expected)

    async def _handle_status(self, request):
        # A proof authenticates this read only. Never treat it as an operator
        # bearer credential or fall back to bearer auth for an invalid probe.
        nonce = request.headers.get("X-AI-Drawing-Probe")
        authorized = self._authorized(request) if nonce is None else self._probe_authorized(request, nonce)
        if not authorized:
            return self._error("unauthorized", "operator authentication failed", 401)
        readiness = getattr(self._client, "readiness", None)
        observation = await readiness.refresh() if readiness else {}
        status = self._delivery.status() if callable(getattr(self._delivery, "status", None)) else self.admission.status()
        report = {**status, **observation}
        if nonce is not None:
            canonical = json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
            message = b"report:" + nonce.encode() + b":" + canonical
            proof = hmac.new(self._config.token.encode(), message, "sha256").hexdigest()
            report = {"report": report, "proof": proof}
        return web.json_response(report, headers={"Cache-Control": "no-store"})

    async def _handle_close(self, request):
        if not self._authorized(request):return self._error('unauthorized','operator authentication failed',401)
        self.admission.close()  # close immediately, including while body is being read
        try:
            payload=await request.json()
            timeout=payload.get('timeout',0)
            stop = payload.get("stop", False)
            allowed = {"timeout", "stop"} if self.admission.release else {"timeout"}
            if (set(payload) - allowed or type(stop) is not bool or type(timeout) not in (int, float)
                    or not 0 <= timeout <= 30):
                raise ValueError()
        except Exception:
            return self._error("invalid_request", "invalid drain request", 400)
        await self.admission.drain(timeout)
        # Drain tracks process-local work; the receipt must also validate history.
        status = self._delivery.status()
        if stop and not status["active"]:
            self._client.request_stop()
        return web.json_response(status, status=202 if status["active"] else 200)

    async def _handle_delivery(self, request: web.Request) -> web.Response:
        if not self._authorized(request):return self._error('unauthorized','operator authentication failed',401)
        release = self.admission.release
        operations = ("delivery",)
        if release and any(key in request.headers for key in release.headers()):
            if not release.matches_operator(request.headers):
                return self._error("release_stale", "MCP identity incomplete or stale", 409)
            operations = ("mcp", "delivery")
        try:
            with self.admission.enter("operator", *operations):
                return await self._admitted_delivery(request)
        except MaintenanceClosed:
            return self._error('maintenance_closed','maintenance admission is closed',503)

    async def _admitted_delivery(self, request: web.Request) -> web.Response:
        supplied = request.headers.get("Authorization", "")
        expected = f"Bearer {self._config.token}"
        if not hmac.compare_digest(supplied, expected):
            return self._error("unauthorized", "operator authentication failed", 401)
        try:
            payload = await request.json()
        except Exception:
            return self._error("invalid_request", "request body must be JSON", 400)
        if not isinstance(payload, dict) or set(payload) - {"job_id", "destination_alias", "force_resend"}:
            return self._error("invalid_request", "only job_id, destination_alias, and force_resend are accepted", 400)

        job_id = normalize_job_id(payload.get("job_id")) if isinstance(payload.get("job_id"), str) else None
        alias = payload.get("destination_alias")
        force_resend = payload.get("force_resend", False)
        if job_id is None:
            return self._error("invalid_job_id", "job_id must be exactly one UUID", 400)
        if not isinstance(alias, str) or alias not in self._config.destinations:
            return self._error("destination_not_allowed", "destination alias is not allowlisted", 403)
        if not isinstance(force_resend, bool):
            return self._error("invalid_request", "force_resend must be a boolean", 400)

        channel_id = self._config.destinations[alias]
        channel = self._client.get_channel(channel_id)
        if channel is None:
            try:
                channel = await self._client.fetch_channel(channel_id)
            except discord.DiscordException:
                return self._error("destination_unavailable", "allowlisted destination is unavailable", 503)
        guild = getattr(channel, "guild", None)
        send = getattr(channel, "send", None)
        if guild is None or guild.id != self._guild_id or not callable(send):
            return self._error("destination_invalid", "allowlisted destination is not a text destination in the configured guild", 503)

        try:
            receipt = await self._delivery.deliver(
                job_id,
                f"channel:{self._guild_id}:{channel_id}",
                cast(SendMessage, send),
                force_resend=force_resend,
                destination_age_restricted=lambda: is_age_restricted(
                    self._client.get_channel(channel_id), self._guild_id
                ),
            )
        except DeliveryError as exc:
            return self._error(exc.code, str(exc), exc.status_code)
        except discord.DiscordException:
            return self._error("discord_delivery_failed", "Discord rejected result delivery", 502)

        return web.json_response(
            {
                "ok": True,
                "job_id": receipt.job_id,
                "destination_alias": alias,
                "message_ids": list(receipt.message_ids),
                "artifact_count": receipt.artifact_count,
                "deduplicated": receipt.deduplicated,
            }
        )

    @staticmethod
    def _error(code: str, message: str, status: int) -> web.Response:
        return web.json_response({"ok": False, "error": {"code": code, "message": message}}, status=status)
