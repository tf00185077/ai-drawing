from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

import httpx
import pytest


def in_future():
    return datetime.now(timezone.utc) + timedelta(minutes=1)


class FakePage:
    draft_url = "https://www.patreon.com/creator/posts/42/edit"

    def __init__(self):
        self.prepared = []
        self.clicked = []
        self.prepare_error = None
        self.publish_error = None

    def prepare(self, title, tier, files):
        self.prepared.append((title, tier, files))
        if self.prepare_error:
            raise self.prepare_error

    def publish(self, publish_before):
        self.clicked.append(publish_before)
        if self.publish_error:
            raise self.publish_error
        return "https://www.patreon.com/creator/posts/test-42?pr=true"


@pytest.fixture
def backend():
    from publisher.patreon.run import PublishingAPI

    class FakeBackend:
        def __init__(self):
            self.claim = {
                "attempt_id": 18,
                "batch_id": 9,
                "title": "Daily test",
                "tier": "TOP",
                "files": ["first.png", "second.png"],
                "publish_before": in_future().isoformat(),
            }
            self.claim_error = None
            self.report_error = False
            self.requests = []

        def handle(self, request):
            import json

            self.requests.append((request.method, request.url.path, request.content))
            if request.url.path == "/api/publishing/claims":
                if self.claim_error == "lost":
                    raise httpx.ReadTimeout("response lost", request=request)
                if self.claim_error:
                    return httpx.Response(409, json={"error": {"code": self.claim_error}})
                return httpx.Response(200, json=self.claim)
            assert request.url.path == "/api/publishing/attempts/18/report"
            assert json.loads(request.content)["outcome"]
            if self.report_error:
                raise httpx.ReadTimeout("response lost", request=request)
            return httpx.Response(200, json={"id": 9})

        @property
        def reports(self):
            import json

            return [
                json.loads(body) for _, path, body in self.requests if path.endswith("/report")
            ]

    fake = FakeBackend()
    with httpx.Client(
        base_url="http://127.0.0.1:8001", transport=httpx.MockTransport(fake.handle)
    ) as client:
        yield fake, PublishingAPI(client)


def test_failure_after_click_reports_unknown(backend):
    from publisher.patreon.page import PageError
    from publisher.patreon.run import run_once

    fake, api = backend
    page = FakePage()
    page.publish_error = PageError("timeout")
    result = run_once(api, lambda: wrapping(page))
    assert result == "unknown_after_publish"
    assert page.clicked == [datetime.fromisoformat(fake.claim["publish_before"])]
    assert fake.reports == [{
        "outcome": "unknown_after_publish",
        "error_code": "timeout",
        "draft_url": page.draft_url,
    }]


def test_prepare_error_reports_known_draft_and_code(backend):
    from publisher.patreon.page import PageError
    from publisher.patreon.run import run_once

    fake, api = backend
    page = FakePage()
    page.prepare_error = PageError("login_required")
    assert run_once(api, lambda: wrapping(page)) == "failed_before_publish"
    assert page.clicked == []
    assert fake.reports == [{
        "outcome": "failed_before_publish",
        "error_code": "login_required",
        "draft_url": page.draft_url,
    }]


def test_expired_claim_does_not_open_chrome(backend):
    from publisher.patreon.run import run_once

    fake, api = backend
    fake.claim["publish_before"] = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
    assert run_once(api, no_browser) == "failed_before_publish"
    assert fake.reports == [{"outcome": "failed_before_publish", "error_code": "timeout"}]


def test_deadline_rechecked_after_preparation(backend, monkeypatch):
    from publisher.patreon import run

    fake, api = backend
    page = FakePage()
    deadline = datetime.fromisoformat(fake.claim["publish_before"])
    times = iter([deadline - timedelta(seconds=1), deadline])
    monkeypatch.setattr(run, "_now", lambda: next(times))
    assert run.run_once(api, lambda: wrapping(page)) == "failed_before_publish"
    assert page.prepared == [("Daily test", "TOP", ["first.png", "second.png"])]
    assert page.clicked == []
    assert fake.reports[0]["error_code"] == "timeout"


@pytest.mark.parametrize("value", [None, "2026-12-11T00:00:00"])
def test_claim_without_offset_deadline_cannot_open_chrome(backend, value):
    from publisher.patreon.run import run_once

    fake, api = backend
    fake.claim["publish_before"] = value
    assert run_once(api, no_browser) == "invalid_claim"
    assert fake.reports == []


@pytest.mark.parametrize("code", ["not_due", "paused", "nothing_ready", "tier_not_set",
                                 "image_file_missing", "batch_too_small", "batch_too_large",
                                 "invalid_settings", "lost"])
def test_skipped_blocked_or_lost_claim_stops_without_reclaiming(backend, code):
    from publisher.patreon.run import run_once

    fake, api = backend
    fake.claim_error = code
    assert run_once(api, no_browser) == ("claim_lost" if code == "lost" else code)
    assert fake.requests == [("POST", "/api/publishing/claims", b"")]


def test_confirmed_post_survives_browser_cleanup_error(backend):
    from publisher.patreon.run import run_once

    fake, api = backend
    page = FakePage()

    @contextmanager
    def browser():
        yield page
        raise RuntimeError("cleanup failed")

    assert run_once(api, browser) == "published"
    assert fake.reports == [{
        "outcome": "published",
        "post_url": "https://www.patreon.com/creator/posts/test-42?pr=true",
        "draft_url": page.draft_url,
    }]


def test_report_timeout_is_left_for_reconciliation(backend):
    from publisher.patreon.run import run_once

    fake, api = backend
    fake.report_error = True
    page = FakePage()
    assert run_once(api, lambda: wrapping(page)) == "report_lost"
    assert len(page.clicked) == 1
    assert len(fake.reports) == 1
    assert len(fake.requests) == 2


def no_browser():
    pytest.fail("Chrome must stay closed")


@contextmanager
def wrapping(page):
    yield page




_FAKE_EDITOR = """
<!DOCTYPE html>
<meta charset="utf-8">
<input aria-label="標題">
<div role="textbox" contenteditable="true"></div>
<button id="upload" aria-controls="media">圖片</button>
<input id="input" type="file" accept="image/png" multiple hidden>
<section id="media"></section>
<label><input type="radio" name="audience" checked>公開</label>
<label><input type="radio" name="audience" id="paid">付費瀏覽</label>
<section aria-label="付費會員" id="audience" hidden>
  <button aria-controls="tiers">所有會員等級</button>
  <div id="tiers" hidden>
    <label><input type="checkbox" checked> TOP $1/month</label>
    <label><input type="checkbox" checked> TOP PLUS $2/month</label>
  </div>
</section>
<button aria-controls="notifications">電郵和通知</button>
<section id="notifications" aria-label="電郵和通知" hidden>
  <button role="switch" aria-checked="true">允許會員在此文章發佈時收到通知</button>
</section>
<div role="status">已儲存</div>
<button id="publish" disabled>發佈</button>
<div role="dialog" aria-label="你的文章已經發佈並可供分享！" hidden><h2>你的文章已經發佈並可供分享！</h2><a href="/creator">Creator profile</a></div>
<script>
const input = document.querySelector('#input');
const title = document.querySelector('[aria-label="標題"]');
const controls = document.querySelectorAll('[aria-controls]:not(#upload)');
const status = document.querySelector('[role=status]');
const notify = document.querySelector('[role=switch]');
const publish = document.querySelector('#publish');
const media = document.querySelector('#media');
let timer;
window.clicked = 0;
window.saveDelay ||= 30;
function save() {
  status.textContent = '正在儲存';
  window.clearTimeout(timer);
  timer = window.setTimeout(() => { status.textContent = '已儲存'; }, window.saveDelay);
}
title.addEventListener('input', () => { publish.disabled = !title.value || !media.children.length; save(); });
document.querySelector('#upload').onclick = () => { input.hidden = false; };
input.onchange = () => {
  const files = [...input.files];
  if (window.reverseImages) files.reverse();
  for (const [index, file] of files.entries()) {
    const card = document.createElement('div');
    const preview = document.createElement('img');
    preview.src = URL.createObjectURL(file);
    preview.alt = file.name;
    card.append(preview);
    if (index > 0) {
      const remove = document.createElement('button');
      remove.textContent = '關閉媒體按鈕';
      card.append(remove);
    }
    media.append(card);
  }
  save();
};
document.querySelector('#paid').onchange = () => { document.querySelector('#audience').hidden = false; save(); };
controls.forEach(button => {
  button.onclick = () => {
    const panel = document.getElementById(button.getAttribute('aria-controls'));
    panel.hidden = !panel.hidden;
  };
});
document.addEventListener('keydown', event => {
  if (event.key === 'Escape') {
    document.querySelector('#tiers').hidden = true;
    document.querySelector('#notifications').hidden = true;
  }
});
document.querySelectorAll('[type=checkbox]').forEach(checkbox => checkbox.onchange = save);
notify.onclick = () => {
  if (!window.stuckNotify) notify.setAttribute('aria-checked', 'false');
  save();
};
publish.onclick = () => {
  window.clicked++;
  window.stateAtClick = {
    title: title.value,
    body: document.querySelector('[contenteditable]').textContent,
    paid: document.querySelector('#paid').checked,
    notify: notify.getAttribute('aria-checked'),
    saved: status.textContent,
    tier: [...document.querySelectorAll('[type=checkbox]:checked')].map(node => node.parentElement.textContent.trim()),
    filenames: [...media.querySelectorAll('img')].map(img => img.alt),
  };
  history.replaceState(null, '', window.publishedPath || '/creator/posts/daily-42?pr=true');
  document.querySelector('[role=dialog]').hidden = false;
};
</script>
"""


@pytest.fixture
def editor(tmp_path, monkeypatch):
    from base64 import b64decode

    from playwright.sync_api import sync_playwright

    from publisher.patreon import page as patreon_page

    origin = "http://127.0.0.1:41235"
    monkeypatch.setattr(patreon_page, "_PATREON_ORIGIN", origin)
    monkeypatch.setattr(patreon_page, "_WAIT_MS", 2000)
    monkeypatch.setattr(patreon_page, "_UPLOAD_MS", 2000)
    png = b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+"
        "XK3sAAAAASUVORK5CYII="
    )
    files = [tmp_path / name for name in ("first.png", "second.png")]
    for file in files:
        file.write_bytes(png)

    with sync_playwright() as playwright:
        context = playwright.chromium.launch_persistent_context(
            tmp_path / "disposable-profile", channel="chrome", headless=True,
            args=["--disable-background-networking"], service_workers="block",
        )
        browser_page = context.pages[0]

        def route(request_route):
            url = request_route.request.url
            if url == origin + "/posts/new":
                request_route.fulfill(
                    content_type="text/html; charset=utf-8",
                    body="<script>history.replaceState(null, '', '/creator/posts/42/edit')</script>"
                         + _FAKE_EDITOR,
                )
            else:
                request_route.abort()

        context.route("**/*", route)
        yield (
            patreon_page.ChromePatreonPage(browser_page, "creator", tmp_path),
            browser_page, [str(file) for file in files],
        )
        context.close()


@pytest.mark.parametrize("path", ["/creator/posts/daily-42?pr=true", "/posts/daily-42?pr=true"])
def test_editor_publishes_only_the_saved_ordered_tier_locked_images(editor, path):
    page, browser, files = editor
    browser.add_init_script(f"window.publishedPath = {path!r}; window.saveDelay = 350;")
    page.prepare("Daily test", "TOP", files)
    assert browser.evaluate("window.clicked") == 0
    assert page.draft_url.endswith("/creator/posts/42/edit")
    assert page.publish(in_future()).endswith(path)
    assert browser.evaluate("window.clicked") == 1
    assert browser.evaluate("window.stateAtClick") == {
        "title": "Daily test", "body": "", "paid": True, "notify": "false",
        "saved": "已儲存", "tier": ["TOP $1/month"], "filenames": ["first.png", "second.png"],
    }


@pytest.mark.parametrize(("setup", "pattern"), [
    ("window.stuckNotify = true;", "notify_switch_on"),
    ("window.reverseImages = true;", "upload_failed"),
])
def test_editor_refuses_unverified_content_on_the_same_draft(editor, setup, pattern):
    from publisher.patreon.page import PageError

    page, browser, files = editor
    browser.add_init_script(setup)
    with pytest.raises(PageError, match=pattern):
        page.prepare("Daily test", "TOP", files)
    assert browser.evaluate("window.clicked") == 0
    assert page.draft_url == browser.url


def test_wrong_creator_blocks_before_upload(editor):
    from publisher.patreon.page import ChromePatreonPage, PageError

    page, browser, files = editor
    wrong_creator = ChromePatreonPage(browser, "another-creator", page.failure_dir)
    with pytest.raises(PageError, match="layout_changed"):
        wrong_creator.prepare("Daily test", "TOP", files)
    assert browser.locator("#input").is_hidden()


@pytest.mark.parametrize("path", ["/other/posts/daily-42?pr=true", "/posts/daily-142?pr=true"])
def test_share_dialog_for_unrelated_post_is_ambiguous(editor, path):
    from publisher.patreon.page import PageError

    page, browser, files = editor
    browser.add_init_script(f"window.publishedPath = {path!r};")
    page.prepare("Daily test", "TOP", files)
    with pytest.raises(PageError, match="layout_changed"):
        page.publish(in_future())
    assert browser.evaluate("window.clicked") == 1


def test_editor_deadline_bounds_click_actionability_wait(editor):
    from publisher.patreon.page import PageError, PublishNotAttempted

    page, browser, files = editor
    page.prepare("Daily test", "TOP", files)
    browser.evaluate("document.querySelector('#publish').disabled = true")
    browser.evaluate(
        "setTimeout(() => {document.querySelector('#publish').disabled = false}, 1000)"
    )
    deadline = datetime.now(timezone.utc) + timedelta(milliseconds=350)
    with pytest.raises(PageError, match="timeout") as failure:
        page.publish(deadline)
    assert not isinstance(failure.value, PublishNotAttempted)
    browser.wait_for_function("!document.querySelector('#publish').disabled")
    assert browser.evaluate("window.clicked") == 0


@pytest.mark.parametrize("change", [
    "history.replaceState(null, '', '/creator/posts/43/edit')",
    "history.replaceState(null, '', '/other/posts/42/edit')",
    "document.querySelector('[role=switch]').setAttribute('aria-checked', 'true')",
    "document.querySelector('#paid').checked = false",
    "document.querySelectorAll('[type=checkbox]')[1].checked = true",
    pytest.param("document.querySelector('[aria-label=標題]').value = 'Changed title'",
                 id="changed-title"),
    pytest.param("document.querySelector('[contenteditable]').textContent = 'Unexpected body'",
                 id="unexpected-body"),
])
def test_editor_click_guard_refuses_a_changed_draft_or_post_policy(editor, change):
    from publisher.patreon.page import PageError, PublishNotAttempted

    page, browser, files = editor
    page.prepare("Daily test", "TOP", files)
    browser.evaluate(
        f"""() => window.addEventListener('pointerdown', event => {{
            if (event.target.id === 'publish') {{ {change}; }}
        }}, {{capture: true, once: true}})"""
    )
    with pytest.raises(PageError) as failure:
        page.publish(in_future())
    assert not isinstance(failure.value, PublishNotAttempted)
    assert browser.evaluate("window.clicked") == 0


@pytest.mark.parametrize("change", [
    "notify.setAttribute('aria-checked', 'true')",
    "document.querySelector('#notifications').remove()",
])
def test_editor_refuses_notification_state_lost_on_panel_dismissal(editor, change):
    from publisher.patreon.page import PageError

    page, browser, files = editor
    browser.add_init_script(
        f"""window.addEventListener('keydown', event => {{
            if (event.key === 'Escape' && !document.querySelector('#notifications').hidden) {{
                queueMicrotask(() => {{ {change}; }});
            }}
        }}, true);"""
    )
    with pytest.raises(PageError):
        page.prepare("Daily test", "TOP", files)
    assert browser.evaluate("window.clicked") == 0


def test_editor_refuses_unexpected_image_in_the_post_media_region(editor):
    from publisher.patreon.page import PageError

    page, browser, files = editor
    browser.add_init_script("""document.addEventListener('change', event => {
        if (event.target.id === 'input') {
            const extra = document.querySelector('#media img').cloneNode();
            extra.alt = 'unclaimed.png';
            document.querySelector('#media').prepend(extra);
        }
    });""")
    with pytest.raises(PageError, match="upload_failed"):
        page.prepare("Daily test", "TOP", files)
    assert browser.evaluate("window.clicked") == 0


def test_bare_published_route_requires_creator_in_the_share_dialog(editor):
    from publisher.patreon.page import PageError

    page, browser, files = editor
    browser.add_init_script("window.publishedPath = '/posts/daily-42?pr=true';")
    page.prepare("Daily test", "TOP", files)
    browser.evaluate("document.querySelector('[role=dialog] a').href = '/another-creator'")
    with pytest.raises(PageError, match="layout_changed"):
        page.publish(in_future())
    assert browser.evaluate("window.clicked") == 1


def test_confirmation_text_outside_share_dialog_cannot_confirm_publication(editor):
    from publisher.patreon.page import PageError

    page, browser, files = editor
    page.prepare("Daily test", "TOP", files)
    browser.evaluate("const dialog = document.querySelector('[role=dialog]'); dialog.before(dialog.querySelector('h2'))")
    with pytest.raises(PageError):
        page.publish(in_future())
    assert browser.evaluate("window.clicked") == 1


@pytest.mark.parametrize("when", ["upload", "publish"])
def test_remove_marker_must_stay_on_its_thumbnail(editor, when):
    from publisher.patreon.page import PageError, PublishNotAttempted

    page, browser, files = editor
    swap_marker = """const cover = document.querySelector('#media > div');
        cover.append(document.querySelector('#media button'));"""
    if when == "upload":
        browser.add_init_script(f"""document.addEventListener('change', event => {{
            if (event.target.id === 'input') {{ {swap_marker} }}
        }});""")
        with pytest.raises(PageError, match="upload_failed"):
            page.prepare("Daily test", "TOP", files)
    else:
        page.prepare("Daily test", "TOP", files)
        browser.evaluate(f"""() => window.addEventListener('pointerdown', event => {{
            if (event.target.id === 'publish') {{ {swap_marker} }}
        }}, {{capture: true, once: true}})""")
        with pytest.raises(PageError, match="upload_failed") as failure:
            page.publish(in_future())
        assert not isinstance(failure.value, PublishNotAttempted)
    assert browser.evaluate("window.clicked") == 0
