"""Drive the Traditional Chinese creator editor using installed Chrome."""
import logging
import os
import re
from contextlib import contextmanager, suppress
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol
from urllib.parse import urljoin, urlsplit
from uuid import uuid4

from playwright.sync_api import Error, JSHandle, Locator, Page, TimeoutError, expect, sync_playwright

from .config import PublisherConfig

_PATREON_ORIGIN = "https://www.patreon.com"
_WAIT_MS = 10_000
_UPLOAD_MS = 120_000
_DRAFT_ROUTE = re.compile(r"/(?P<creator>[\w-]+)/posts/(?P<id>[1-9]\d*)/edit/?")
_POST_ROUTE = re.compile(r"(?:/(?P<creator>[\w-]+))?/posts/(?:[^/]+-)?(?P<id>[1-9]\d*)/?")
_NOTIFY = "允許會員在此文章發佈時收到通知"
_SHARE = "你的文章已經發佈並可供分享！"
_log = logging.getLogger(__name__)

_CONTROL_LABEL = r"""node => JSON.stringify([
    node.getAttribute('role'), node.getAttribute('aria-label'), node.textContent.trim(),
    Array.from(node.labels ?? [], label => label.textContent.trim()),
    (node.getAttribute('aria-labelledby') ?? '').split(/\s+/).filter(Boolean)
        .map(id => document.getElementById(id)?.textContent.trim() ?? null),
])"""
_MEDIA_MATCHES = """({region, names}) => {
    if (!region.isConnected) return false;
    const media = Array.from(region.querySelectorAll('img, video, audio, iframe, object, embed'));
    return media.length === names.length && media.every((node, index) =>
        node instanceof HTMLImageElement && node.alt === names[index] &&
        node.getClientRects().length && node.complete && node.naturalWidth > 0);
}"""
_MEDIA_LAYOUT_CHECK = """({region, names, markers}) => {
    const readLabel = """ + _CONTROL_LABEL + """;
    const mediaMatches = """ + _MEDIA_MATCHES + """;
    const buttonSelector = 'button, [role="button"], input[type="button"], input[type="submit"], '
        + 'input[type="reset"], input[type="image"]';
    const readButtons = () => Array.from(region.querySelectorAll(buttonSelector));
    const buttons = new Map(readButtons().map(node => [node, readLabel(node)]));
    return () => {
        if (!mediaMatches({region, names}) || markers.length !== names.length - 1) return false;
        const currentButtons = readButtons();
        if (currentButtons.length !== buttons.size ||
                !currentButtons.every(node => readLabel(node) === buttons.get(node))) return false;
        const items = Array.from(region.querySelectorAll('img'), image => {
            let item = image;
            while (item.parentElement !== region) item = item.parentElement;
            return item;
        });
        if (new Set(items).size !== names.length) return false;
        // The cover is first and has no remove control. Each following item
        // owns exactly one of the verified remove controls, in media order.
        return markers.every((marker, index) =>
            buttons.has(marker) && items[index + 1].contains(marker));
    };
}"""
_EDITOR_CHECK = """state => {
    const readLabel = """ + _CONTROL_LABEL + """;
    const expected = new URL(state.draftUrl);
    const checkLabel = ({node, label}) => node.isConnected && readLabel(node) === label;
    const checked = node => node instanceof HTMLInputElement
        ? node.checked
        : {true: true, false: false}[node.getAttribute('aria-checked')];
    return () => {
        const {paid, selected, tierPanel, options, notifications, notifyPanel, saved} = state;
        if (location.origin !== expected.origin || location.pathname !== expected.pathname ||
                ![paid, selected, notifications].every(checkLabel) ||
                !tierPanel.isConnected || !tierPanel.contains(selected.node) ||
                !notifyPanel.isConnected || !notifyPanel.contains(notifications.node)) {
            return 'layout_changed';
        }
        if (notifications.node.getAttribute('aria-checked') === 'true') return 'notify_switch_on';
        if (notifications.node.getAttribute('aria-checked') !== 'false') return 'layout_changed';
        const current = Array.from(tierPanel.querySelectorAll('[role="checkbox"], input[type="checkbox"]'));
        if (checked(paid.node) !== true || !current.includes(selected.node) ||
                current.length !== options.length ||
                !current.every(node => options.includes(node) && checked(node) === (node === selected.node))) {
            return 'layout_changed';
        }
        if (!state.checkMedia()) return 'upload_failed';
        const {title, titleEditor, bodyEditor} = state;
        const value = field => field.value ?? field.textContent;
        const visible = field => field.getClientRects().length &&
            getComputedStyle(field).visibility === 'visible';
        const bodies = Array.from(document.querySelectorAll('textarea, [contenteditable="true"]'))
            .filter(field => field !== titleEditor && visible(field));
        if (!titleEditor.isConnected || !visible(titleEditor) || value(titleEditor) !== title ||
                bodies.length !== 1 || bodies[0] !== bodyEditor || value(bodyEditor).trim() ||
                bodyEditor.querySelector('img, video, audio, iframe, object, embed')) {
            return 'layout_changed';
        }
        if (!saved.isConnected || !saved.getClientRects().length ||
                saved.textContent.trim() !== '已儲存') return 'timeout';
        return null;
    };
}"""
_CLICK_GUARD = """(button, {checkEditor, deadline}) => {
    const validate = () => Date.now() >= deadline ? 'timeout' :
        !button.isConnected || button.ownerDocument !== document ? 'layout_changed' : checkEditor();
    let failure = validate();
    if (!failure) {
        const guard = event => {
            if (!event.composedPath().includes(button)) return;
            failure ||= validate();
            if (failure) {
                event.preventDefault();
                event.stopImmediatePropagation();
            }
        };
        for (const type of ['pointerdown', 'mousedown', 'pointerup', 'mouseup', 'click']) {
            window.addEventListener(type, guard, true);
        }
    }
    return () => failure;
}"""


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
        self._check_editor = None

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

    def _control_target(self, trigger: Locator) -> Locator | None:
        target = trigger.get_attribute("aria-controls", timeout=_WAIT_MS)
        if target and re.fullmatch(r"[\w:-]+", target):
            return self.page.locator(f'[id="{target}"]')
        return None

    def _controlled_panel(self, trigger: Locator, *, name: str | None = None) -> Locator:
        panel = self._control_target(trigger)
        if panel is None and name:
            panel = self.page.get_by_role("dialog", name=name, exact=True).or_(
                self.page.get_by_role("region", name=name, exact=True)
            )
        if panel is None:
            raise PageError("layout_changed")
        trigger.click(timeout=_WAIT_MS)
        expect(panel).to_be_visible(timeout=_WAIT_MS)
        return panel

    def _bind_control(self, control: Locator) -> dict:
        node = control.element_handle(timeout=_WAIT_MS)
        return {"node": node, "label": node.evaluate(_CONTROL_LABEL)}

    def _select_tier(self, tier: str) -> dict:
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
        state = {
            "paid": self._bind_control(paid),
            "selected": self._bind_control(target),
            "tierPanel": panel.element_handle(timeout=_WAIT_MS),
            "options": choices.element_handles(),
        }
        self.page.keyboard.press("Escape")
        panel.wait_for(state="hidden", timeout=_WAIT_MS)
        return state

    def _disable_notifications(self) -> dict:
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
        state = {
            "notifications": self._bind_control(switch),
            "notifyPanel": panel.element_handle(timeout=_WAIT_MS),
        }
        self.page.keyboard.press("Escape")
        panel.wait_for(state="hidden", timeout=_WAIT_MS)
        return state

    def _verify_media(self, region: Locator, names: list[str]) -> JSHandle:
        media = {"region": region.element_handle(timeout=_WAIT_MS), "names": names}
        self.page.wait_for_function(_MEDIA_MATCHES, arg=media, timeout=_UPLOAD_MS)
        removes = region.get_by_role("button", name="關閉媒體按鈕", exact=True)
        expect(removes).to_have_count(len(names) - 1, timeout=_WAIT_MS)
        check = self.page.evaluate_handle(
            _MEDIA_LAYOUT_CHECK, media | {"markers": removes.element_handles()},
        )
        if not check.evaluate("verify => verify()"):
            raise PageError("upload_failed")
        return check

    def _editor_fields(self, title_field: Locator, title: str) -> dict:
        title_editor = title_field.element_handle(timeout=_WAIT_MS)
        editable = self.page.locator('textarea:visible, [contenteditable="true"]:visible')
        body_editor = self.page.evaluate_handle(
            """({fields, title}) => {
                const bodies = fields.filter(field => field !== title);
                return bodies.length === 1 ? bodies[0] : null;
            }""", {"fields": editable.element_handles(), "title": title_editor},
        ).as_element()
        if body_editor is None:
            raise PageError("layout_changed")
        return {"title": title, "titleEditor": title_editor, "bodyEditor": body_editor}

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
            images = self._button("圖片")
            media_region = self._control_target(images)
            if media_region is None:
                raise PageError("layout_changed")
            images.click(timeout=_WAIT_MS)
            try:
                upload = self.page.locator("input[type=file][accept*='image'][multiple]")
                upload.set_input_files(files, timeout=_WAIT_MS)
                self._verify_media(media_region, names)
            except (Error, AssertionError) as exc:
                raise self._error("upload_failed") from exc
            title_field = self.page.get_by_role("textbox", name="標題", exact=True)
            expect(title_field).to_be_visible(timeout=_WAIT_MS)
            self._save_edit(lambda: title_field.fill(title, timeout=_WAIT_MS))
            state = self._select_tier(tier) | self._disable_notifications()
            check_media = self._verify_media(media_region, names)
            self._saved()
            state |= self._editor_fields(title_field, title)
            saved = self.page.get_by_text("已儲存", exact=True).element_handle(timeout=_WAIT_MS)
            check_editor = self.page.evaluate_handle(
                _EDITOR_CHECK,
                state | {"draftUrl": self.draft_url, "checkMedia": check_media, "saved": saved},
            )
            failure = check_editor.evaluate("check => check()")
            if failure:
                raise PageError(failure)
            self._check_editor = check_editor
        except (Error, AssertionError) as exc:
            raise self._error("timeout" if isinstance(exc, TimeoutError) else "layout_changed") from exc

    def publish(self, publish_before: datetime) -> str:
        try:
            if self._attempted or self._check_editor is None or self.page.url != self.draft_url:
                raise PageError("layout_changed")
            self._saved()
            button = self._button("發佈").element_handle(timeout=_remaining_ms(publish_before))
            # Bind the checked element and keep checking through Playwright's actionability wait.
            guard = button.evaluate_handle(_CLICK_GUARD, {
                "checkEditor": self._check_editor, "deadline": publish_before.timestamp() * 1000,
            })
            failure = guard.evaluate("blocked => blocked()")
            if failure:
                raise PublishNotAttempted(failure)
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
            # A successful full navigation can dispose the guard with its document.
            with suppress(Error):
                failure = guard.evaluate("blocked => blocked()")
                if failure:
                    raise PageError(failure)
            return self._confirm_publication()
        except Error as exc:
            raise self._error("timeout" if isinstance(exc, TimeoutError) else "layout_changed") from exc

    def _confirm_publication(self) -> str:
        confirmation = self.page.get_by_text(_SHARE, exact=True)
        dialog = self.page.get_by_role("dialog").filter(has=confirmation)
        dialog.get_by_text(_SHARE, exact=True).wait_for(timeout=_WAIT_MS)
        post_url = self.page.url
        post = _trusted_route(post_url, _POST_ROUTE)
        if not post or post["id"] != self._draft_id or post["creator"] not in {
            None, self.creator_slug,
        }:
            raise PageError("layout_changed")
        if post["creator"] is None:
            creator_route = re.compile(rf"/(?:c/)?{re.escape(self.creator_slug)}/?")
            for link in dialog.get_by_role("link").all():
                href = link.get_attribute("href", timeout=_WAIT_MS)
                if href and link.is_visible() and _trusted_route(urljoin(post_url, href), creator_route):
                    break
            else:
                raise PageError("layout_changed")
        return post_url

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
