"""Drive the Traditional Chinese creator editor using installed Chrome."""
import logging
import os
import re
from contextlib import contextmanager, suppress
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol
from urllib.parse import urlsplit
from uuid import uuid4

from playwright.sync_api import Error, Page, TimeoutError, expect, sync_playwright

from .config import PublisherConfig

_PATREON_ORIGIN = "https://www.patreon.com"
_WAIT_MS = 10_000
_UPLOAD_MS = 120_000
_DRAFT_ROUTE = re.compile(r"/(?P<creator>[\w-]+)/posts/(?P<id>[1-9]\d*)/edit/?")
_POST_ROUTE = re.compile(r"(?:/(?P<creator>[\w-]+))?/posts/(?:[^/]+-)?(?P<id>[1-9]\d*)/?")
_NOTIFY = "允許會員在此文章發佈時收到通知"
_SHARE = "你的文章已經發佈並可供分享！"
_log = logging.getLogger(__name__)


class PageError(RuntimeError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class PublishNotAttempted(PageError):
    """The preflight stopped before issuing a publish click."""


class PatreonPage(Protocol):
    draft_url: str | None

    def prepare(self, title: str, tier: str, files: list[str]) -> None: ...

    def publish(self, publish_before: datetime) -> str: ...


def _trusted_route(url: str, pattern: re.Pattern[str]) -> re.Match[str] | None:
    route = urlsplit(url)
    origin = urlsplit(_PATREON_ORIGIN)
    if (route.scheme == origin.scheme and
            route.netloc in {origin.netloc, origin.netloc.removeprefix("www.")}):
        return pattern.fullmatch(route.path)
    return None


def _remaining_ms(deadline: datetime) -> int:
    remaining = int((deadline - datetime.now(timezone.utc)).total_seconds() * 1000)
    if remaining <= 0:
        raise PublishNotAttempted("timeout")
    return min(remaining, _WAIT_MS)


class ChromePatreonPage:
    def __init__(self, page: Page, creator_slug: str, failure_dir: Path):
        self.page = page
        self.creator_slug = creator_slug
        self.failure_dir = failure_dir
        self.draft_url = None
        self._draft_id = None
        self._attempted = False
        self._prepared = False

    def _button(self, label: str):
        button = self.page.get_by_role("button", name=label, exact=True)
        expect(button).to_be_visible(timeout=_WAIT_MS)
        return button

    def _error(self, fallback: str) -> PageError:
        with suppress(Error):
            challenge = self.page.locator(
                'iframe[title*="challenge" i], iframe[src*="/captcha/"], '
                'iframe[src*="challenges.cloudflare.com"]'
            )
            if any(frame.is_visible() for frame in challenge.all()):
                return PageError("challenge_detected")
            path = urlsplit(self.page.url).path
            if path in {"/login", "/login/", "/signin", "/signin/"}:
                return PageError("login_required")
        return PageError(fallback)

    def _save_edit(self, action) -> None:
        self._saved()
        action()
        self.page.get_by_text("正在儲存", exact=True).wait_for(timeout=_WAIT_MS)
        self._saved()

    def _saved(self) -> None:
        self.page.get_by_text("已儲存", exact=True).wait_for(timeout=_WAIT_MS)
        if self.page.get_by_text("正在儲存", exact=True).is_visible():
            raise PageError("timeout")

    def _controlled_panel(self, trigger, *, name: str | None = None):
        panel_id = trigger.get_attribute("aria-controls", timeout=_WAIT_MS)
        if panel_id and re.fullmatch(r"[\w:-]+", panel_id):
            panel = self.page.locator(f'[id="{panel_id}"]')
        elif name:
            panel = self.page.get_by_role("dialog", name=name, exact=True).or_(
                self.page.get_by_role("region", name=name, exact=True)
            )
        else:
            raise PageError("layout_changed")
        trigger.click(timeout=_WAIT_MS)
        expect(panel).to_be_visible(timeout=_WAIT_MS)
        return panel

    def _select_tier(self, tier: str) -> None:
        paid = self.page.get_by_role("radio", name="付費瀏覽", exact=True)
        expect(paid).to_be_visible(timeout=_WAIT_MS)
        if not paid.is_checked():
            self._save_edit(lambda: paid.click(force=True, timeout=_WAIT_MS))
        expect(paid).to_be_checked(timeout=_WAIT_MS)
        panel = self._controlled_panel(self._button("所有會員等級"))
        choices = panel.get_by_role("checkbox")
        # The observed row includes the tier name and its displayed price.
        label = re.compile(rf"^{re.escape(tier)}(?:\s+(?:NT|US|HK)?[$€£¥]\s*\d.*)?$")
        target = panel.get_by_role("checkbox", name=label)
        expect(target).to_have_count(1, timeout=_WAIT_MS)
        if not target.is_checked():
            self._save_edit(lambda: target.click(timeout=_WAIT_MS))
        for choice in choices.all():
            is_target = choice.evaluate(
                "(choice, target) => choice === target", target.element_handle(timeout=_WAIT_MS)
            )
            if not is_target and choice.is_checked():
                self._save_edit(lambda: choice.click(timeout=_WAIT_MS))
        expect(target).to_be_checked(timeout=_WAIT_MS)
        if sum(choice.is_checked() for choice in choices.all()) != 1:
            raise PageError("layout_changed")
        self.page.keyboard.press("Escape")
        panel.wait_for(state="hidden", timeout=_WAIT_MS)

    def _disable_notifications(self) -> None:
        panel = self._controlled_panel(self._button("電郵和通知"), name="電郵和通知")
        switch = panel.get_by_role("switch", name=_NOTIFY, exact=True)
        expect(switch).to_be_visible(timeout=_WAIT_MS)
        value = switch.get_attribute("aria-checked", timeout=_WAIT_MS)
        if value not in {"true", "false"}:
            raise PageError("layout_changed")
        if value == "true":
            self._saved()
            switch.click(timeout=_WAIT_MS)
            try:
                expect(switch).to_have_attribute("aria-checked", "false", timeout=_WAIT_MS)
            except AssertionError as exc:
                if switch.get_attribute("aria-checked", timeout=_WAIT_MS) == "true":
                    raise PageError("notify_switch_on") from exc
                raise
            self.page.get_by_text("正在儲存", exact=True).wait_for(timeout=_WAIT_MS)
        self._saved()
        if switch.get_attribute("aria-checked", timeout=_WAIT_MS) != "false":
            raise PageError("notify_switch_on")
        self.page.keyboard.press("Escape")
        panel.wait_for(state="hidden", timeout=_WAIT_MS)

    def _verify_media(self, names: list[str]) -> None:
        # Fail closed if the rendered previews cannot identify the files in order.
        self.page.wait_for_function(
            """names => {
                const previews = Array.from(document.images).filter(
                    image => names.includes(image.alt) && image.getClientRects().length);
                return previews.length === names.length && previews.every(
                    (image, i) => image.alt === names[i] && image.complete && image.naturalWidth > 0);
            }""", arg=names, timeout=_UPLOAD_MS,
        )
        removes = self.page.get_by_role("button", name="關閉媒體按鈕", exact=True)
        expect(removes).to_have_count(len(names) - 1, timeout=_WAIT_MS)

    def _verify_body(self, title_field) -> None:
        editable = self.page.locator('textarea:visible, [contenteditable="true"]:visible')
        empty = editable.evaluate_all(
            """(fields, title) => {
                const bodies = fields.filter(field => field !== title);
                return bodies.length === 1 && !(bodies[0].value ?? bodies[0].textContent).trim()
                    && !bodies[0].querySelector('img, video, audio, iframe, object');
            }""", title_field.element_handle(timeout=_WAIT_MS),
        )
        if not empty:
            raise PageError("layout_changed")

    def prepare(self, title: str, tier: str, files: list[str]) -> None:
        names = [Path(file).name for file in files]
        if not names or len(set(names)) != len(names):
            raise PageError("upload_failed")
        try:
            self.page.goto(_PATREON_ORIGIN + "/posts/new", wait_until="domcontentloaded",
                           timeout=_WAIT_MS)
            self.page.wait_for_url(lambda url: urlsplit(url).path != "/posts/new", timeout=_WAIT_MS)
            draft = _trusted_route(self.page.url, _DRAFT_ROUTE)
            if not draft or draft["creator"] != self.creator_slug:
                raise self._error("layout_changed")
            self._draft_id = draft["id"]
            self.draft_url = self.page.url
            self._button("圖片").click(timeout=_WAIT_MS)
            try:
                upload = self.page.locator("input[type=file][accept*='image'][multiple]")
                upload.set_input_files(files, timeout=_WAIT_MS)
                self._verify_media(names)
            except (Error, AssertionError) as exc:
                raise self._error("upload_failed") from exc
            title_field = self.page.get_by_role("textbox", name="標題", exact=True)
            expect(title_field).to_be_visible(timeout=_WAIT_MS)
            self._save_edit(lambda: title_field.fill(title, timeout=_WAIT_MS))
            self._select_tier(tier)
            self._disable_notifications()
            self._verify_body(title_field)
            self._verify_media(names)
            self._saved()
            self._prepared = True
        except (Error, AssertionError) as exc:
            raise self._error("timeout" if isinstance(exc, TimeoutError) else "layout_changed") from exc

    def publish(self, publish_before: datetime) -> str:
        try:
            if self._attempted or not self._prepared or self.page.url != self.draft_url:
                raise PageError("layout_changed")
            self._saved()
            button = self._button("發佈").element_handle(timeout=_remaining_ms(publish_before))
            # Bind the checked element, and block expired events even during Playwright's
            # actionability checks. A new document cannot reuse this element handle.
            button.evaluate(
                """(button, deadline) => {
                    const stopExpired = event => {
                        if (Date.now() >= deadline && event.composedPath().includes(button)) {
                            event.preventDefault();
                            event.stopImmediatePropagation();
                        }
                    };
                    for (const type of ['pointerdown', 'mousedown', 'pointerup', 'mouseup', 'click']) {
                        window.addEventListener(type, stopExpired, true);
                    }
                }""", publish_before.timestamp() * 1000,
            )
            click_timeout = _remaining_ms(publish_before)
        except (PageError, Error, AssertionError) as exc:
            if isinstance(exc, PageError):
                code = exc.code
            else:
                code = self._error("timeout" if isinstance(exc, TimeoutError) else "layout_changed").code
            raise PublishNotAttempted(code) from exc

        self._attempted = True
        try:
            button.click(timeout=click_timeout)
            self.page.get_by_text(_SHARE, exact=True).or_(
                self.page.get_by_role("dialog", name=_SHARE, exact=True)
            ).first.wait_for(timeout=_WAIT_MS)
            post_url = self.page.url
            post = _trusted_route(post_url, _POST_ROUTE)
            if not post or post["id"] != self._draft_id or post["creator"] not in {
                None, self.creator_slug,
            }:
                raise PageError("layout_changed")
            return post_url
        except Error as exc:
            raise self._error("timeout" if isinstance(exc, TimeoutError) else "layout_changed") from exc

    def screenshot_failure(self) -> None:
        if self.failure_dir.is_dir():
            self.page.screenshot(
                path=self.failure_dir / f"publisher-{uuid4().hex}.png", timeout=_WAIT_MS
            )


@contextmanager
def open_chrome(config: PublisherConfig):
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(config.browsers_path)
    playwright = sync_playwright().start()
    context = None
    try:
        try:
            context = playwright.chromium.launch_persistent_context(
                config.profile_dir, channel="chrome", headless=config.headless, timeout=_WAIT_MS,
            )
        except Error as exc:
            message = str(exc).casefold()
            if any(marker in message for marker in (
                "processsingleton", "singletonlock", "profile is in use",
                "opening in existing browser session", "user data directory is already in use",
            )):
                raise PageError("profile_in_use") from exc
            raise PageError("timeout" if isinstance(exc, TimeoutError) else "layout_changed") from exc
        browser_page = context.pages[0] if context.pages else context.new_page()
        page = ChromePatreonPage(browser_page, config.creator_slug, config.failure_dir)
        try:
            yield page
        except Exception:
            with suppress(Error, OSError):
                page.screenshot_failure()
            raise
    finally:
        try:
            if context is not None:
                context.close()
        except Error:
            _log.warning("Could not close the publisher Chrome session.")
        finally:
            with suppress(Error):
                playwright.stop()
