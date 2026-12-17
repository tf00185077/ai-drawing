"""Shared, constrained delivery of completed generation results to Discord."""
from __future__ import annotations

import asyncio
import io
import json
import os
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any, Awaitable, Callable
from urllib.parse import unquote, urlsplit

import discord

from .api_client import ApiClient, BackendError
from .attempt_store import AttemptStore, StoreError
from .config import ledger_binding
from .maintenance import Admission, MaintenanceClosed
from .publishing_api import PublishingApi, PublishingRequestError
from .publishing_views import ApprovalView

DISCORD_UPLOAD_LIMIT_BYTES = 24 * 1024 * 1024
DISCORD_MAX_FILES_PER_MESSAGE = 10
DISCORD_MESSAGE_LIMIT = 2000
MAX_FAILED_MEMBER_DETAILS = 4
MAX_FAILURE_REASON_CHARS = 160

SendMessage = Callable[..., Awaitable[Any]]


@dataclass(frozen=True)
class DeliveryReceipt:
    job_id: str
    destination: str
    message_ids: tuple[str, ...]
    artifact_count: int
    deduplicated: bool


class DeliveryError(Exception):
    """Safe result-delivery failure suitable for slash and operator responses."""

    def __init__(self, code: str, message: str, *, status_code: int = 400):
        super().__init__(message)
        self.code = code
        self.status_code = status_code


def mixed_batch_warning(outcome: dict) -> str | None:
    raw_failed = outcome.get("batch_failed")
    failed = raw_failed if isinstance(raw_failed, int) and not isinstance(raw_failed, bool) else 0
    if failed <= 0:
        return None
    raw_total = outcome.get("batch_total")
    total = raw_total if isinstance(raw_total, int) and not isinstance(raw_total, bool) else 0
    raw_completed = outcome.get("batch_completed")
    completed = raw_completed if isinstance(raw_completed, int) and not isinstance(raw_completed, bool) else 0
    raw_members = outcome.get("failed_members")
    members = [item for item in raw_members if isinstance(item, dict)] if isinstance(raw_members, list) else []
    members = sorted(
        enumerate(members),
        key=lambda pair: (
            pair[1].get("batch_index") if type(pair[1].get("batch_index")) is int else 2**31,
            pair[0],
        ),
    )
    details: list[str] = []
    for _, member in members[:MAX_FAILED_MEMBER_DETAILS]:
        batch_index = member.get("batch_index")
        ordinal = batch_index + 1 if type(batch_index) is int else "?"
        raw_reason = member.get("message") or member.get("code")
        reason = (raw_reason if isinstance(raw_reason, str) else "未知錯誤")[:MAX_FAILURE_REASON_CHARS]
        details.append(f"第 {ordinal} 張：{reason}")
    omitted = max(failed - len(details), len(members) - len(details), 0)
    if omitted:
        details.append(f"其餘 {omitted} 張失敗已省略")
    suffix = f"（{'；'.join(details)}）" if details else ""
    return (
        f"⚠️ 本輪已完成：成功 {completed}/{total}；失敗 {failed}/{total}{suffix}"
    )[:DISCORD_MESSAGE_LIMIT]


class DeliveryLedger(AttemptStore):
    """Required bound history; explicit provisioning never occurs during load."""
    def __init__(self, path: Path, *, binding=None):
        super().__init__(path, binding=binding or ledger_binding(path=path))

    @classmethod
    def provision(cls, path, *, binding=None):
        return super().provision(path, binding=binding or ledger_binding(path=path))

    def publishing_receipt(self, operation: str) -> DeliveryReceipt | None:
        """An attempt already delivered to another channel needs only an ack."""
        self._check()
        key = f"publishing:{operation}"
        for attempt in self._data["attempts"].values():
            destination = attempt["destination"]
            # Older managed histories included the destination in the key.
            if attempt["key"] in (key, f"{destination}:{key}"):
                prior = self.get(attempt["key"])
                if prior is not None:
                    return DeliveryReceipt(operation, destination, prior[0], prior[1], True)
        return None

    def delivered_series_jobs(self, destination: str, run_id: int) -> set[str]:
        """A late image can change the chunk boundaries. Match exact job IDs."""
        self._check()
        prefix = f"{destination}:series:{run_id}:auto:"
        return {
            job_id
            for attempt in self._data["attempts"].values()
            if attempt["status"] == "complete" and attempt["key"].startswith(prefix)
            for job_id in attempt["key"][len(prefix):].split(",")
        }


def _gallery_path(url) -> str | None:
    if not isinstance(url, str):
        return None
    try:
        path = urlsplit(url).path
        if not path.startswith("/gallery/"):
            return None
        path = unquote(path.removeprefix("/gallery/"), errors="strict")
    except ValueError:
        return None
    if "\\" in path or "\x00" in path or any(part in {"", ".", ".."} for part in path.split("/")):
        return None
    return path


class ResultDeliveryService:
    """The sole implementation used by both ``/result`` and operator delivery."""

    def __init__(
        self, api: ApiClient, ledger: DeliveryLedger | None, admission: Admission | None = None,
        *, publishing_api: PublishingApi | None = None, owner_user_id: int | None = None,
        publishing_guild_id: int | None = None,
    ):
        self._api = api
        self._publishing_api = publishing_api
        self._owner_user_id = owner_user_id
        self._publishing_guild_id = publishing_guild_id
        self._ledger = ledger
        self._lock = asyncio.Lock()
        self.admission = admission or Admission(owner='delivery',epoch=str(__import__('uuid').uuid4()),version='maintenance-v1')
        if ledger is None:
            self.admission.hold('ledger')
        else:
            try:
                count=ledger.uncertain_count
                if count:self.admission.set_hold('delivery_attempt',count)
            except StoreError:self.admission.hold('ledger')

    def ledger_valid(self):
        try:
            if self._ledger is None:
                return False
            self._ledger._check()
            return True
        except StoreError:
            self.admission.set_hold("ledger", 1)
            return False

    def status(self):
        # Integrity failures become visible without waiting for another send.
        try:
            if self._ledger is None:raise StoreError('ledger unavailable')
            count=self._ledger.uncertain_count
            if count and not self.admission.status()['active']:
                self.admission.set_hold('delivery_attempt',count)
        except Exception:
            # An unavailable inspection is unknown, including unexpected I/O errors.
            # Keep the safe projection free of exception text and private paths.
            self.admission.set_hold('ledger',1)
        status = self.admission.status()
        if self.admission.release:
            status["ledger"] = not status["uncertain"] and self.ledger_valid()
        return status

    async def deliver(
        self,
        job_id: str,
        destination: str,
        send: SendMessage,
        *,
        force_resend: bool = False,
        destination_age_restricted: Callable[[], bool] | None = None,
    ) -> DeliveryReceipt:
        return await self._admitted(
            lambda: self._deliver(job_id, destination, send, force_resend, destination_age_restricted),
        )

    async def _admitted(self, operation: Callable[[], Awaitable[DeliveryReceipt]]) -> DeliveryReceipt:
        # Registration includes collection, lock waiters and every chunk send.
        try:
            with self.admission.enter('delivery'):
                async with self._lock:
                    try:
                        return await operation()
                    except DeliveryError as exc:
                        known_error = exc  # pre-send status/validation is a known rejection
            raise known_error
        except MaintenanceClosed as exc:
            raise DeliveryError('maintenance_closed','交付維護暫停；請保留 job id，勿盲重送',status_code=503) from exc
        except StoreError as exc:
            self.admission.hold('ledger')
            raise DeliveryError('delivery_uncertain','交付回執不完整；需由 owner 核對，勿重送',status_code=409) from exc

    async def _send_intent(self, send, *args, **kwargs):
        # A cutover can begin while the intent is being flushed. Preserve the
        # intent as a hold even if the final authorization check rejects it.
        try:
            self.admission.require("delivery")
            return await send(*args, **kwargs)
        except (MaintenanceClosed, DeliveryError):
            self.admission.set_hold("delivery_attempt", 1)
            raise

    def _receipt(self, attempt: str, message) -> str:
        mid = getattr(message, "id", None)
        if not isinstance(mid, (str, int)) or isinstance(mid, bool):
            raise StoreError("missing external receipt; hold")
        self._ledger.receipt(attempt, str(mid))
        return str(mid)

    def delivered_series_jobs(self, destination: str, run_id: int) -> set[str]:
        try:
            if self._ledger is None:
                raise StoreError("ledger unavailable")
            return self._ledger.delivered_series_jobs(destination, run_id)
        except StoreError as exc:
            self.admission.hold("ledger")
            raise DeliveryError("delivery_uncertain", "無法核對系列回執，請勿重送。", status_code=409) from exc

    async def series_message(
        self, operation: str, destination: str, send: SendMessage, *,
        permitted: Callable[[], bool], artifact_count: int,
    ) -> DeliveryReceipt:
        return await self.notification("series", operation, destination, send, permitted=permitted,
                                       artifact_count=artifact_count)

    async def notification(
        self, kind: str, operation: str, destination: str, send: SendMessage, *,
        permitted: Callable[[], bool], artifact_count: int,
    ) -> DeliveryReceipt:
        """Serialize notifications with all other users of the same ledger."""
        async def once():
            if self._ledger is None:
                raise StoreError("ledger unavailable")
            if not permitted():
                raise DeliveryError("series_channel", "系列頻道已變更，請檢查權限。", status_code=403)
            if kind == "publishing":
                key = f"publishing:{operation}"
                receipt = self._ledger.publishing_receipt(operation)
                if receipt is not None:
                    return receipt
            else:
                key = f"{destination}:{kind}:{operation}"
                prior = self._ledger.get(key)
                if prior is not None:
                    return DeliveryReceipt(operation, destination, prior[0], prior[1], True)
            self.admission.require("delivery")
            attempt = self._ledger.begin(
                key, job_id=operation, destination=destination, epoch=self.admission.epoch,
            )
            mid = self._receipt(attempt, await self._send_intent(send))
            self._ledger.complete(attempt, artifact_count)
            return DeliveryReceipt(operation, destination, (mid,), artifact_count, False)

        return await self._admitted(once)

    async def _deliver(self, job_id, destination, send, force_resend, destination_age_restricted):
        if self._ledger is None:raise StoreError('ledger unavailable')
        key = f"{destination}:{job_id}"
        prior = self._ledger.get(key)
        if prior is not None and not force_resend:
            return DeliveryReceipt(job_id, destination, prior[0], prior[1], True)
        try:
            outcome = await self._api.collect_job_result(job_id)
        except BackendError as exc:
            if exc.status_code == 404:
                raise DeliveryError("job_not_found", "找不到這個 job id", status_code=404) from exc
            raise DeliveryError("backend_error", f"後端錯誤：{exc}", status_code=502) from exc
        except Exception as exc:
            raise DeliveryError("backend_unavailable", "後端連不上，請確認 backend 有啟動", status_code=502) from exc

        # A per-image job ID must not bypass the series owner and channel checks.
        if any((_gallery_path(url) or "").startswith("series/") for url in outcome.get("urls") or []):
            raise DeliveryError("series_private", "請在工作台查看系列，或在指定的年齡限制頻道使用 /series_history。", status_code=403)

        attempt = None

        def require_age_restriction():
            if callable(destination_age_restricted) and destination_age_restricted() is True:
                return
            if attempt is not None:
                self.admission.set_hold("delivery_attempt", 1)
                raise DeliveryError(
                    "delivery_uncertain", "頻道年齡限制已變更，部分結果已送出；請先核對，勿重送。",
                    status_code=409,
                )
            raise DeliveryError(
                "age_restriction_required", "請在已設定年齡限制的伺服器頻道交付圖片。", status_code=403,
            )

        async def recorded_send(*args, require_nsfw: bool = False, **kwargs):
            nonlocal attempt
            if require_nsfw:
                require_age_restriction()
            if attempt is None:
                self.admission.require("delivery")
                attempt = self._ledger.begin(key,job_id=job_id,destination=destination,
                                             epoch=self.admission.epoch,force=force_resend)
            # Durable intent exists BEFORE the external await, including no-return.
            message = await self._send_intent(send, *args, **kwargs)
            self._receipt(attempt, message)
            return message
        messages, artifact_count = await self._deliver_outcome(
            outcome, recorded_send, job_id=job_id, require_age_restriction=require_age_restriction,
        )
        message_ids = tuple(str(message.id) for message in messages)
        if attempt is None:raise StoreError('missing attempt; hold')
        self._ledger.complete(attempt,artifact_count)
        return DeliveryReceipt(job_id,destination,message_ids,artifact_count,False)

    async def _deliver_outcome(
        self, outcome: dict, send: SendMessage, *, job_id: str, require_age_restriction: Callable[[], None],
    ) -> tuple[list[object], int]:
        status = outcome.get("status")
        if status in ("queued", "running"):
            raise DeliveryError("job_not_completed", f"狀態：{status}，尚未完成", status_code=409)
        if status == "failed":
            detail = self._failure_detail(outcome)
            raise DeliveryError("generation_failed", f"生圖失敗：{detail}", status_code=409)
        if status != "completed":
            raise DeliveryError("invalid_job_status", "後端回傳未知的 job 狀態", status_code=502)

        artifacts = outcome.get("artifacts") or outcome.get("images") or []
        if not isinstance(artifacts, list) or not artifacts:
            raise DeliveryError("artifacts_missing", "完成，但找不到結果檔", status_code=409)
        if not all(
            isinstance(item, (tuple, list))
            and len(item) == 2
            and isinstance(item[0], str)
            and isinstance(item[1], bytes)
            for item in artifacts
        ):
            raise DeliveryError("invalid_artifacts", "後端回傳無效的圖檔", status_code=502)

        video_extensions = (".mp4", ".webm", ".mov")
        has_images = any(not name.lower().endswith(video_extensions) for name, _ in artifacts)
        media_send = send
        if self._owner_user_id is not None and has_images:
            require_age_restriction()
            media_send = partial(send, require_nsfw=True)
        if not has_images:
            count_text = f"{len(artifacts)} 支影片"
        elif all(not name.lower().endswith(video_extensions) for name, _ in artifacts):
            count_text = f"{len(artifacts)} 張"
        else:
            count_text = f"{len(artifacts)} 個結果"

        sent: list[object] = []
        if any(len(data) > DISCORD_UPLOAD_LIMIT_BYTES for _, data in artifacts):
            urls = outcome.get("urls") or []
            if not isinstance(urls, list) or len(urls) < len(artifacts) or not all(isinstance(url, str) for url in urls):
                raise DeliveryError("artifacts_too_large", "圖檔超過 Discord 限制且沒有完整下載連結", status_code=409)
            prefix = f"✅ 完成，共 {count_text}（檔案過大，改附連結）："
            current = prefix
            for url in urls:
                line = f"\n{url}"
                if len(current) + len(line) > DISCORD_MESSAGE_LIMIT:
                    sent.append(await media_send(current))
                    current = url
                else:
                    current += line
            if current:
                sent.append(await media_send(current))
        else:
            attachments = [(name, data, ordinal) for ordinal, (name, data) in enumerate(artifacts, 1)]
            matches, state = {}, None
            if self._owner_user_id is not None and self._publishing_api is not None and has_images:
                matches, state = await self._approval_data(job_id, attachments, outcome.get("urls"))
            for chunk in self._attachment_chunks(attachments):
                files = [discord.File(io.BytesIO(data), filename=name) for name, data, _ in chunk]
                content = f"✅ 完成，共 {count_text}"
                matched = [(ordinal, matches[ordinal]) for _, _, ordinal in chunk if ordinal in matches]
                if not matched:
                    sent.append(await media_send(content, files=files))
                    continue
                ids = [row["image_id"] for _, row in matched]
                ordinals = [ordinal for ordinal, _ in matched]
                approved = {row["image_id"] for _, row in matched if row["publish_state"]["approved"]}
                drafts = [batch for batch in state["batches"] if batch["status"] == "draft"]
                view = ApprovalView(
                    ids, drafts, self._owner_user_id, api=self._publishing_api,
                    guild_id=self._publishing_guild_id, min_images=state["settings"]["min_images"],
                    ordinals=ordinals, approved_ids=approved, admission=self.admission,
                )
                image_labels = " ".join(f"#{image_id}" for image_id in ids)
                content += f"\njob {job_id}  ·  Gallery {image_labels}"
                sent.append(await media_send(content, files=files, view=view))

        warning = mixed_batch_warning(outcome)
        if warning:
            sent.append(await send(warning))
        return sent, len(artifacts)

    async def _approval_data(self, job_id, attachments, urls):
        if not isinstance(urls, list) or len(urls) != len(attachments):
            return {}, None

        paths = [
            _gallery_path(url) if not name.lower().endswith((".mp4", ".webm", ".mov")) else None
            for (name, _, _), url in zip(attachments, urls, strict=True)
        ]
        count = Counter(paths)
        if not any(path is not None and count[path] == 1 for path in paths):
            return {}, None
        try:
            rows = await self._publishing_api.job_images(job_id)
            by_path = defaultdict(list)
            id_counts = Counter(row["image_id"] for row in rows)
            for row in rows:
                by_path[row["gallery_path"]].append(row)
            matches = {
                ordinal: by_path[path][0]
                for (_, _, ordinal), path in zip(attachments, paths, strict=True)
                if path is not None and count[path] == 1 and len(by_path[path]) == 1
                and id_counts[by_path[path][0]["image_id"]] == 1
            }
            if not matches:
                return {}, None
            return matches, await self._publishing_api.state()
        except (PublishingRequestError, MaintenanceClosed):
            # Delivery remains available if optional publishing metadata cannot be retrieved.
            return {}, None

    @staticmethod
    def _attachment_chunks(artifacts: list) -> list[list]:
        chunks: list[list] = []
        current: list = []
        current_bytes = 0
        for image in artifacts:
            size = len(image[1])
            if current and (
                len(current) >= DISCORD_MAX_FILES_PER_MESSAGE
                or current_bytes + size > DISCORD_UPLOAD_LIMIT_BYTES
            ):
                chunks.append(current)
                current = []
                current_bytes = 0
            current.append(image)
            current_bytes += size
        if current:
            chunks.append(current)
        return chunks

    @staticmethod
    def _failure_detail(outcome: dict) -> str:
        batch_detail = mixed_batch_warning(outcome)
        if batch_detail:
            return batch_detail.removeprefix("⚠️ 本輪已完成：")
        raw_node_errors = outcome.get("node_errors")
        reasons: list[str] = []
        if isinstance(raw_node_errors, list):
            for item in raw_node_errors[:MAX_FAILED_MEMBER_DETAILS]:
                reason = item.get("reason") if isinstance(item, dict) else item
                if isinstance(reason, str):
                    reasons.append(reason[:MAX_FAILURE_REASON_CHARS])
        return "；".join(reasons) or outcome.get("error") or "未知錯誤"
