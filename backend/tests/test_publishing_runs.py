"""Publish runs: claims, reports, expiry, notifications."""
from datetime import datetime, timedelta
from pathlib import Path

import pytest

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
def settings(db):
    return pub.update_settings(db, default_tier="tier-1", min_images=1, publish_time="20:00")


_counter = iter(range(10_000))


def _ready(db, name=None, tier_override=None, count=1, write_files=True):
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
    pub.report_attempt(db, claim.attempt_id, "published", post_url="https://p/1")
    assert _claim_code(db, DAY + timedelta(hours=1)) == "not_due"
    assert pub.claim_next(db, DAY + timedelta(days=1)).batch_id == second.id


def test_claim_waits_for_publish_time(db):
    _ready(db)
    assert _claim_code(db, DAY - timedelta(minutes=1)) == "not_due"
    claim = pub.claim_next(db, DAY)
    pub.report_attempt(db, claim.attempt_id, "failed_before_publish", error_code="x")
    pub.retry_batch(db, claim.batch_id)
    assert pub.claim_next(db, DAY.replace(hour=23)).batch_id == claim.batch_id


def test_claim_after_sleep_past_publish_time(db):
    _ready(db)
    assert pub.claim_next(db, DAY.replace(hour=23)).attempt_id


def test_failed_today_can_publish_after_retry(db):
    _ready(db)
    claim = pub.claim_next(db, DAY)
    pub.report_attempt(db, claim.attempt_id, "failed_before_publish", error_code="login_required")
    pub.retry_batch(db, claim.batch_id)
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
    batch = _ready(db, count=3)
    claim = pub.claim_next(db, DAY)
    gallery = Path(get_settings().gallery_dir).resolve()
    assert len(claim.files) == 3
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
    batch = pub.report_attempt(
        db, claim.attempt_id, "failed_before_publish", error_code="login_required", draft_url="https://d/1"
    )
    assert batch.id == first.id
    assert (batch.status, batch.queue_position, batch.last_error_code) == (pub.FAILED, 1, "login_required")
    db.refresh(second)
    assert second.queue_position == 2
    retried = pub.retry_batch(db, batch.id)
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
        pub.resolve_needs_check(db, claim.batch_id, published=True)
    assert _code(exc) == "post_url_required"
    done = pub.resolve_needs_check(db, claim.batch_id, published=True, post_url="https://p/2")
    assert (done.status, done.post_url, done.queue_position) == (pub.PUBLISHED, "https://p/2", None)

    _ready(db)
    claim2 = pub.claim_next(db, DAY + timedelta(days=1))
    pub.report_attempt(db, claim2.attempt_id, "unknown_after_publish")
    back = pub.resolve_needs_check(db, claim2.batch_id, published=False)
    assert (back.status, back.queue_position) == (pub.READY, 1)


def test_resolve_needs_check_rejects_other_states(db):
    batch = _ready(db)
    with pytest.raises(pub.PublishingError) as exc:
        pub.resolve_needs_check(db, batch.id, published=False)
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
