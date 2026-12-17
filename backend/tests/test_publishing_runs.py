"""Publish runs: claims, reports, expiry, notifications."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.recording import save
from app.db import database
from app.db.models import PublishSettings
from app.services import publishing as pub

DAY = datetime(2026, 12, 10, 20, 0)


@pytest.fixture
def db():
    session = database.SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture(autouse=True)
def settings(db, monkeypatch):
    monkeypatch.setattr(pub, "_clock", lambda: DAY, raising=False)
    return pub.update_settings(db, default_tier="tier-1", min_images=10, publish_time="20:00")


_counter = iter(range(10_000))


def _ready(db, name=None, tier_override=None, count=10, write_files=True):
    n = next(_counter)
    ids = []
    for i in range(count):
        rel = f"2026-12/r{n}_{i}.png"
        if write_files:
            path = Path(get_settings().gallery_dir) / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"png")
        else:
            (Path(get_settings().gallery_dir) / rel).unlink(missing_ok=True)
        ids.append(save(image_path=rel, db=db).id)
    pub.approve_images(db, ids, via="test")
    batch = pub.create_batch(db, name=name, image_ids=ids)
    if tier_override:
        pub.update_batch(db, batch.id, tier_override=tier_override)
    return pub.mark_ready(db, batch.id)


def _code(exc_info):
    assert exc_info.value.hint
    return exc_info.value.code


def _claim_code(db, now):
    with pytest.raises(pub.PublishingError) as exc:
        pub.claim_next(db, now)
    return _code(exc)


def test_claim_is_exclusive(db):
    first = _ready(db, name="one")
    second = _ready(db, name="two")
    other = database.SessionLocal()
    try:
        claim = pub.claim_next(db, DAY)
        assert claim.batch_id == first.id
        assert _claim_code(other, DAY) == "not_due"
    finally:
        other.close()
    pub.report_attempt(db, claim.attempt_id, "published", post_url="https://patreon.com/posts/1")
    assert _claim_code(db, DAY + timedelta(hours=1)) == "not_due"
    assert pub.claim_next(db, DAY + timedelta(days=1)).batch_id == second.id


def test_claim_waits_for_publish_time(db):
    _ready(db)
    assert _claim_code(db, DAY - timedelta(minutes=1)) == "not_due"
    claim = pub.claim_next(db, DAY)
    pub.report_attempt(db, claim.attempt_id, "failed_before_publish", error_code="x")
    pub.retry_batch(db, claim.batch_id, claim.attempt_id)
    assert pub.claim_next(db, DAY.replace(hour=23)).batch_id == claim.batch_id


def test_claim_after_sleep_past_publish_time(db):
    _ready(db)
    assert pub.claim_next(db, DAY.replace(hour=23)).attempt_id


def test_codex_claim_is_per_invocation_and_pinned_to_the_ready_head(db, client, monkeypatch):
    first = _ready(db, name="First").id
    second = _ready(db, name="Second").id
    monkeypatch.setattr(pub, "_clock", lambda: DAY - timedelta(seconds=29))

    local = TestClient(client.app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000))

    def claim(head):
        return local.post("/api/publishing/claims", params={"codex_head": head})

    assert claim(second).json()["error"]["code"] == "queue_changed"
    result = claim(first)
    assert result.is_success, result.text
    assert result.json()["batch_id"] == first
    assert claim(second).json()["error"]["code"] == "not_due"
    pub.report_attempt(db, result.json()["attempt_id"], "published", post_url="https://patreon.com/posts/1")
    assert claim(first).json()["error"]["code"] == "queue_changed"
    assert claim(second).json()["batch_id"] == second


def test_codex_claim_stops_on_unresolved_post_even_later_that_day(db):
    first = _ready(db, name="First").id
    second = _ready(db, name="Second").id
    claim = pub.claim_next(db, codex_head=first)
    pub.report_attempt(db, claim.attempt_id, "unknown_after_publish")
    with pytest.raises(pub.PublishingError, match="not_due"):
        pub.claim_next(db, codex_head=second)


def test_codex_claim_can_advance_after_a_failed_attempt(db):
    first = _ready(db, name="First").id
    second = _ready(db, name="Second").id
    claim = pub.claim_next(db, codex_head=first)
    pub.report_attempt(db, claim.attempt_id, "failed_before_publish", error_code="login_required")
    assert pub.claim_next(db, codex_head=second).batch_id == second


def test_codex_claim_requires_a_local_caller(db, client):
    batch_id = _ready(db).id
    route = f"/api/publishing/claims?codex_head={batch_id}"
    local = TestClient(client.app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000))
    assert client.post(route).status_code == 403
    for headers in ({"Origin": "https://example.org"}, {"Sec-Fetch-Site": "cross-site"},
                    {"X-Forwarded-For": "192.0.2.1"}, {"Host": "example.org"}):
        assert local.post(route, headers=headers).status_code == 403
    assert db.get(PublishSettings, 1).active_attempt_id is None


def test_failed_today_can_publish_after_retry(db):
    _ready(db)
    claim = pub.claim_next(db, DAY)
    pub.report_attempt(db, claim.attempt_id, "failed_before_publish", error_code="login_required")
    pub.retry_batch(db, claim.batch_id, claim.attempt_id)
    assert pub.claim_next(db, DAY + timedelta(minutes=15)).batch_id == claim.batch_id


def test_claim_uses_title_and_tier_fallbacks(db):
    _ready(db)
    claim = pub.claim_next(db, DAY)
    assert claim.title == DAY.strftime("%Y-%m-%d")
    assert claim.tier == "tier-1"


def test_claim_uses_name_and_override(db):
    _ready(db, name="Named", tier_override="tier-9")
    claim = pub.claim_next(db, DAY)
    assert (claim.title, claim.tier) == ("Named", "tier-9")


def test_claim_files_are_absolute_gallery_paths_in_order(db):
    batch = _ready(db, count=10)
    claim = pub.claim_next(db, DAY)
    gallery = Path(get_settings().gallery_dir).resolve()
    assert len(claim.files) == 10
    assert [Path(f) for f in claim.files] == [
        (gallery / db.get(pub.GeneratedImage, m.image_id).image_path).resolve()
        for m in sorted(batch.members, key=lambda m: m.position)
    ]
    assert all(Path(f).is_absolute() for f in claim.files)


def test_missing_file_blocks_claim_and_leaves_nothing_claimed(db):
    batch = _ready(db, write_files=False)
    with pytest.raises(pub.PublishingError) as exc:
        pub.claim_next(db, DAY)
    assert _code(exc) == "image_file_missing"
    db.refresh(batch)
    assert batch.status == pub.READY
    assert db.get(PublishSettings, 1).active_attempt_id is None


def test_failure_before_publish_returns_to_front(db):
    first = _ready(db)
    second = _ready(db)
    claim = pub.claim_next(db, DAY)
    assert (first.queue_position, second.queue_position) == (None, 1)
    batch = pub.report_attempt(
        db, claim.attempt_id, "failed_before_publish", error_code="login_required", draft_url="https://www.patreon.com/creator/posts/1/edit"
    )
    assert batch.id == first.id
    assert (batch.status, batch.queue_position, batch.last_error_code) == (pub.FAILED, 1, "login_required")
    db.refresh(second)
    assert second.queue_position == 2
    retried = pub.retry_batch(db, batch.id, claim.attempt_id)
    assert (retried.status, retried.queue_position) == (pub.READY, 1)


def test_failed_batch_is_not_claimable_until_retry(db):
    _ready(db)
    claim = pub.claim_next(db, DAY)
    pub.report_attempt(db, claim.attempt_id, "failed_before_publish", error_code="x")
    assert _claim_code(db, DAY + timedelta(days=1)) == "nothing_ready"


def test_lost_claim_becomes_needs_check(db):
    _ready(db)
    claim = pub.claim_next(db, DAY)
    assert pub.expire_stale_claims(db, DAY + timedelta(minutes=29)) == []
    assert pub.expire_stale_claims(db, DAY + timedelta(minutes=31)) == [claim.attempt_id]
    batch = db.get(pub.PublishBatch, claim.batch_id)
    db.refresh(batch)
    assert batch.status == pub.NEEDS_CHECK
    assert _claim_code(db, DAY + timedelta(days=1)) == "nothing_ready"
    assert db.get(PublishSettings, 1).active_attempt_id is None


def test_unknown_after_publish_report_needs_check(db):
    _ready(db)
    claim = pub.claim_next(db, DAY)
    batch = pub.report_attempt(db, claim.attempt_id, "unknown_after_publish")
    assert batch.status == pub.NEEDS_CHECK
    assert _claim_code(db, DAY + timedelta(hours=2)) == "not_due"


def test_claim_expires_stale_claim_first(db):
    _ready(db)
    _ready(db)
    claim = pub.claim_next(db, DAY)
    assert _claim_code(db, DAY + timedelta(minutes=10)) == "not_due"
    # lease over: the lost claim becomes needs_check, which blocks the rest of that day
    assert _claim_code(db, DAY + timedelta(minutes=31)) == "not_due"
    assert db.get(pub.PublishBatch, claim.batch_id).status == pub.NEEDS_CHECK


def test_report_requires_open_attempt(db):
    _ready(db)
    claim = pub.claim_next(db, DAY)
    pub.report_attempt(db, claim.attempt_id, "failed_before_publish", error_code="x")
    with pytest.raises(pub.PublishingError) as exc:
        pub.report_attempt(db, claim.attempt_id, "published", post_url="u")
    assert _code(exc) == "attempt_not_open"


def test_published_report_requires_url(db):
    _ready(db)
    claim = pub.claim_next(db, DAY)
    with pytest.raises(pub.PublishingError) as exc:
        pub.report_attempt(db, claim.attempt_id, "published")
    assert _code(exc) == "post_url_required"


def test_resolve_needs_check(db):
    _ready(db)
    claim = pub.claim_next(db, DAY)
    pub.report_attempt(db, claim.attempt_id, "unknown_after_publish")
    with pytest.raises(pub.PublishingError) as exc:
        pub.resolve_needs_check(db, claim.batch_id, published=True, expected_attempt_id=claim.attempt_id)
    assert _code(exc) == "post_url_required"
    done = pub.resolve_needs_check(db, claim.batch_id, published=True, expected_attempt_id=claim.attempt_id, post_url="https://www.patreon.com/creator/posts/test-2?pr=true")
    assert (done.status, done.post_url, done.queue_position) == (pub.PUBLISHED, "https://www.patreon.com/creator/posts/test-2?pr=true", None)

    _ready(db)
    claim2 = pub.claim_next(db, DAY + timedelta(days=1))
    pub.report_attempt(db, claim2.attempt_id, "unknown_after_publish")
    back = pub.resolve_needs_check(db, claim2.batch_id, published=False, expected_attempt_id=claim2.attempt_id)
    assert (back.status, back.queue_position) == (pub.READY, 1)


def test_resolve_needs_check_rejects_other_states(db):
    batch = _ready(db)
    claim = pub.claim_next(db, DAY)
    with pytest.raises(pub.PublishingError) as exc:
        pub.resolve_needs_check(db, batch.id, published=False, expected_attempt_id=claim.attempt_id)
    assert _code(exc) == "batch_not_needs_check"


def test_paused_and_empty_days_are_skipped_and_notified(db):
    pub.update_settings(db, paused=True)
    assert _claim_code(db, DAY) == "paused"
    assert _claim_code(db, DAY + timedelta(hours=1)) == "paused"
    pending = pub.pending_notifications(db)
    assert [a.outcome for a in pending] == ["skipped_paused"]

    pub.update_settings(db, paused=False)
    assert _claim_code(db, DAY + timedelta(hours=2)) == "nothing_ready"
    assert _claim_code(db, DAY + timedelta(hours=3)) == "nothing_ready"
    assert [a.outcome for a in pub.pending_notifications(db)] == ["skipped_paused", "skipped_nothing_ready"]

    assert _claim_code(db, DAY + timedelta(days=1)) == "nothing_ready"
    assert len(pub.pending_notifications(db)) == 3


def test_blocked_head_batch_is_recorded_once_per_day_and_notified(db):
    _ready(db, write_files=False)
    assert _claim_code(db, DAY) == "image_file_missing"
    assert _claim_code(db, DAY + timedelta(hours=1)) == "image_file_missing"
    [attempt] = pub.pending_notifications(db)
    assert (attempt.outcome, attempt.error_code) == ("skipped_blocked", "image_file_missing")
    assert attempt.batch_id is not None


def test_before_publish_time_records_nothing(db):
    pub.update_settings(db, paused=True)
    assert _claim_code(db, DAY - timedelta(hours=1)) == "not_due"
    assert pub.pending_notifications(db) == []


def test_notification_ack_is_once(db):
    pub.update_settings(db, paused=True)
    _claim_code(db, DAY)
    [attempt] = pub.pending_notifications(db)
    pub.ack_notification(db, attempt.id)
    assert pub.pending_notifications(db) == []
    pub.ack_notification(db, attempt.id)
    assert pub.pending_notifications(db) == []


def test_clearing_tier_demotes_ready_batch(db):
    batch = _ready(db, tier_override="tier-2")
    pub.update_settings(db, default_tier=None)
    pub.update_batch(db, batch.id, tier_override=None)
    db.refresh(batch)
    assert (batch.status, batch.queue_position) == (pub.DRAFT, None)

def test_claim_refreshes_stale_editor_state(db):
    batch = _ready(db)
    with database.SessionLocal() as editor:
        stale = editor.get(pub.PublishBatch, batch.id)
        assert stale.status == pub.READY
        pub.claim_next(db, DAY)
        with pytest.raises(pub.PublishingError) as exc:
            pub.update_batch(editor, stale.id, name="too late")
        assert _code(exc) == "batch_locked"


def test_claim_rechecks_effective_image_bounds(db):
    _ready(db)
    pub.update_settings(db, min_images=11)
    assert _claim_code(db, DAY) == "batch_too_small"
    [attempt] = pub.pending_notifications(db)
    assert (attempt.outcome, attempt.error_code) == ("skipped_blocked", "batch_too_small")


@pytest.mark.parametrize(("start", "deadline"), [
    (DAY, DAY + timedelta(minutes=30)),
    (DAY.replace(hour=23, minute=55), DAY.replace(hour=0) + timedelta(days=1)),
])
def test_click_deadline_ends_at_lease_or_taipei_midnight(db, start, deadline):
    _ready(db)
    claim = pub.claim_next(db, start)
    assert claim.publish_before == deadline.replace(tzinfo=timezone(timedelta(hours=8)))


def test_unresolved_cross_day_expiry_blocks_until_owner_confirms_no_post(db):
    _ready(db)
    _ready(db)
    claim = pub.claim_next(db, DAY.replace(hour=23, minute=55))
    assert _claim_code(db, DAY + timedelta(days=2)) == "not_due"
    pub.resolve_needs_check(db, claim.batch_id, published=False, expected_attempt_id=claim.attempt_id)
    assert pub.claim_next(db, DAY + timedelta(days=2)).batch_id == claim.batch_id


@pytest.mark.parametrize("verified", [True, False])
def test_cross_day_success_charges_verified_or_both_plausible_days(db, monkeypatch, verified):
    _ready(db)
    _ready(db)
    start = DAY.replace(hour=23, minute=55)
    reported = start + timedelta(minutes=10)
    claim = pub.claim_next(db, start)
    monkeypatch.setattr(pub, "_clock", lambda: reported)
    timestamp = start.replace(tzinfo=timezone(timedelta(hours=8))).astimezone(timezone.utc) if verified else None
    pub.report_attempt(db, claim.attempt_id, "published", post_url="https://patreon.com/posts/1",
                       published_at=timestamp)
    if verified:
        assert pub.claim_next(db, DAY + timedelta(days=1)).batch_id != claim.batch_id
    else:
        assert _claim_code(db, DAY + timedelta(days=1)) == "not_due"
        assert pub.claim_next(db, DAY + timedelta(days=2)).batch_id != claim.batch_id


def test_old_notification_cannot_retry_a_later_failure(db):
    _ready(db)
    first = pub.claim_next(db, DAY)
    pub.report_attempt(db, first.attempt_id, "failed_before_publish")
    pub.retry_batch(db, first.batch_id, expected_attempt_id=first.attempt_id)
    second = pub.claim_next(db, DAY)
    pub.report_attempt(db, second.attempt_id, "failed_before_publish")
    with pytest.raises(pub.PublishingError) as exc:
        pub.retry_batch(db, second.batch_id, expected_attempt_id=first.attempt_id)
    assert _code(exc) == "attempt_mismatch"


@pytest.mark.parametrize("url", ["https://patreon.com.evil.invalid/posts/1", "http://patreon.com/posts/1",
                                "https://www.patreon.com/posts/1/edit", "https://patreon.com/posts/new"])
def test_published_report_rejects_non_post_urls(db, url):
    _ready(db)
    claim = pub.claim_next(db, DAY)
    with pytest.raises(pub.PublishingError) as exc:
        pub.report_attempt(db, claim.attempt_id, "published", post_url=url)
    assert _code(exc) == "invalid_post_url"

def test_competing_publishers_claim_once_across_independent_sqlite_connections(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'publishing.db'}")
    try:
        database.Base.metadata.create_all(engine)
        with Session(engine) as db:
            pub.update_settings(db, default_tier="tier")
            _ready(db)
            _ready(db)
        start = Barrier(2)
        def claim():
            with Session(engine) as db:
                start.wait(timeout=5)
                try:
                    return pub.claim_next(db, DAY).attempt_id
                except pub.PublishingError as exc:
                    return exc.code
        with ThreadPoolExecutor(max_workers=2) as workers:
            futures = [workers.submit(claim) for _ in range(2)]
            results = [future.result(timeout=10) for future in futures]
        assert sorted(str(result) for result in results) == ["1", "not_due"]
        with Session(engine) as db:
            assert db.query(pub.PublishAttempt).count() == 1
    finally:
        engine.dispose()


def test_claim_rejects_preexisting_out_of_range_settings(db):
    _ready(db)
    settings = pub.get_settings(db)
    settings.min_images = 1
    db.commit()
    assert _claim_code(db, DAY) == "invalid_settings"


def test_expired_publisher_report_requires_manual_settlement(db, monkeypatch):
    _ready(db)
    claim = pub.claim_next(db, DAY)
    monkeypatch.setattr(pub, "_clock", lambda: DAY + timedelta(minutes=30))
    with pytest.raises(pub.PublishingError) as exc:
        pub.report_attempt(db, claim.attempt_id, "published", post_url="https://patreon.com/posts/1")
    assert _code(exc) == "attempt_not_open"
    assert db.get(pub.PublishBatch, claim.batch_id).status == pub.NEEDS_CHECK


def test_owner_url_only_resolution_charges_two_plausible_dates(db):
    _ready(db)
    _ready(db)
    claim = pub.claim_next(db, DAY.replace(hour=23, minute=55))
    pub.expire_stale_claims(db, DAY + timedelta(days=4))
    pub.resolve_needs_check(db, claim.batch_id, published=True, expected_attempt_id=claim.attempt_id,
                            post_url="https://patreon.com/posts/%E5%9C%96-1")
    assert _claim_code(db, DAY + timedelta(days=1)) == "not_due"
    assert pub.claim_next(db, DAY + timedelta(days=4)).batch_id != claim.batch_id


def test_report_rejects_unrelated_patron_post_timestamp(db):
    _ready(db)
    claim = pub.claim_next(db, DAY)
    with pytest.raises(pub.PublishingError) as exc:
        pub.report_attempt(db, claim.attempt_id, "published", post_url="https://patreon.com/posts/1",
                           published_at=(DAY - timedelta(days=2)).replace(tzinfo=timezone.utc))
    assert _code(exc) == "invalid_published_at"


def test_unknown_before_midnight_can_still_settle_overnight(db, monkeypatch):
    _ready(db)
    _ready(db)
    start = DAY.replace(hour=23, minute=58)
    claim = pub.claim_next(db, start)
    monkeypatch.setattr(pub, "_clock", lambda: start + timedelta(minutes=1))
    pub.report_attempt(db, claim.attempt_id, "unknown_after_publish")
    assert _claim_code(db, DAY + timedelta(days=1)) == "not_due"
    pub.resolve_needs_check(db, claim.batch_id, published=False, expected_attempt_id=claim.attempt_id)
    assert pub.claim_next(db, DAY + timedelta(days=1)).batch_id == claim.batch_id


def test_notification_poll_reports_lost_claim_without_another_caller(db, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.api.publishing import router
    app = FastAPI()
    app.include_router(router)
    _ready(db)
    claim = pub.claim_next(db, DAY)
    monkeypatch.setattr(pub, "_clock", lambda: DAY + timedelta(minutes=31))
    [notice] = TestClient(app).get("/api/publishing/notifications").json()
    assert (notice["attempt_id"], notice["error_code"], notice["resolved_published"]) == (claim.attempt_id, "claim_lost", None)


@pytest.mark.parametrize("post", ["https://patreon.com/Creator/posts/title-12", "https://patreon.com/Other/posts/title-11"])
def test_report_and_resolution_require_post_that_matches_known_draft(db, post):
    _ready(db)
    claim = pub.claim_next(db, DAY)
    draft = "https://patreon.com/Creator/posts/11/edit"
    with pytest.raises(pub.PublishingError) as exc:
        pub.report_attempt(db, claim.attempt_id, "published", draft_url=draft, post_url=post)
    assert _code(exc) == "post_draft_mismatch"
    pub.report_attempt(db, claim.attempt_id, "unknown_after_publish", draft_url=draft)
    with pytest.raises(pub.PublishingError) as exc:
        pub.resolve_needs_check(db, claim.batch_id, published=True, post_url=post, expected_attempt_id=claim.attempt_id)
    assert _code(exc) == "post_draft_mismatch"
    resolved = pub.resolve_needs_check(db, claim.batch_id, published=True,
        post_url="https://patreon.com/posts/title-11", expected_attempt_id=claim.attempt_id)
    assert resolved.status == pub.PUBLISHED
