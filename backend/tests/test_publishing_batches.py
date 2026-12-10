"""Publishing approvals and batch rules."""
import pytest

from app.core.recording import save
from app.db import database
from app.db.models import PublishBatch
from app.services import publishing as pub


@pytest.fixture
def db():
    session = database.SessionLocal()
    try:
        yield session
    finally:
        session.close()


def _images(db, count, approve=True):
    ids = [save(image_path=f"2024-01/p{i}.png", db=db).id for i in range(count)]
    if approve:
        pub.approve_images(db, ids, via="test")
    return ids


def _code(exc_info):
    assert exc_info.value.hint
    return exc_info.value.code


def test_only_approved_images_join_a_batch(db):
    [img] = _images(db, 1, approve=False)
    with pytest.raises(pub.PublishingError) as exc:
        pub.create_batch(db, image_ids=[img])
    assert _code(exc) == "image_not_approved"


def test_image_moves_instead_of_duplicating(db):
    ids = _images(db, 2)
    a = pub.create_batch(db, name="A", image_ids=ids)
    b = pub.create_batch(db, name="B")
    pub.set_batch_images(db, b.id, [ids[0]])
    assert pub.publish_state_for(db, ids)[ids[0]]["batch_id"] == b.id
    assert pub.publish_state_for(db, ids)[ids[1]]["batch_id"] == a.id
    db.refresh(a)
    assert [m.image_id for m in sorted(a.members, key=lambda m: m.position)] == [ids[1]]


def test_ready_requires_min_and_max(db):
    pub.update_settings(db, default_tier="tier-1")
    ids = _images(db, 9)
    batch = pub.create_batch(db, image_ids=ids)
    with pytest.raises(pub.PublishingError) as exc:
        pub.mark_ready(db, batch.id)
    assert _code(exc) == "batch_too_small"

    pub.update_settings(db, max_images=10)
    more = _images(db, 2)
    pub.append_to_batch(db, batch.id, more)
    with pytest.raises(pub.PublishingError) as exc:
        pub.mark_ready(db, batch.id)
    assert _code(exc) == "batch_too_large"

    pub.set_batch_images(db, batch.id, ids + more[:1])
    ready = pub.mark_ready(db, batch.id)
    assert ready.status == pub.READY
    assert ready.queue_position == 1


def test_ready_requires_a_tier(db):
    batch = pub.create_batch(db, image_ids=_images(db, 10))
    with pytest.raises(pub.PublishingError) as exc:
        pub.mark_ready(db, batch.id)
    assert _code(exc) == "tier_not_set"
    pub.update_batch(db, batch.id, tier_override="tier-2")
    assert pub.mark_ready(db, batch.id).status == pub.READY


def test_withdraw_removes_from_batch_and_demotes(db):
    pub.update_settings(db, default_tier="tier-1")
    ids = _images(db, 10)
    batch = pub.create_batch(db, image_ids=ids)
    pub.mark_ready(db, batch.id)
    pub.withdraw_approval(db, ids[0])
    db.refresh(batch)
    assert batch.status == pub.DRAFT
    assert len(batch.members) == 9
    assert batch.queue_position is None
    assert pub.publish_state_for(db, [ids[0]])[ids[0]]["approved"] is False


def test_queue_positions_stay_contiguous(db):
    pub.update_settings(db, default_tier="tier-1")
    batches = []
    for _ in range(3):
        b = pub.create_batch(db, image_ids=_images(db, 10))
        batches.append(pub.mark_ready(db, b.id))
    assert [b.queue_position for b in batches] == [1, 2, 3]
    pub.reorder_queue(db, [batches[2].id, batches[0].id, batches[1].id])
    positions = {b.id: b.queue_position for b in db.query(PublishBatch).all()}
    assert positions == {batches[2].id: 1, batches[0].id: 2, batches[1].id: 3}
    pub.mark_draft(db, batches[2].id)
    positions = {b.id: b.queue_position for b in db.query(PublishBatch).all()}
    assert positions[batches[2].id] is None
    assert positions[batches[0].id] == 1
    assert positions[batches[1].id] == 2


@pytest.mark.parametrize("status", [pub.PUBLISHING, pub.PUBLISHED])
def test_locked_and_published_are_immutable(db, status):
    ids = _images(db, 2)
    batch = pub.create_batch(db, image_ids=ids[:1])
    batch.status = status
    db.commit()
    calls = [
        lambda: pub.append_to_batch(db, batch.id, ids[1:]),
        lambda: pub.set_batch_images(db, batch.id, ids),
        lambda: pub.update_batch(db, batch.id, name="x"),
        lambda: pub.mark_draft(db, batch.id),
    ]
    for call in calls:
        with pytest.raises(pub.PublishingError) as exc:
            call()
        assert _code(exc) == "batch_locked"
    if status == pub.PUBLISHED:
        with pytest.raises(pub.PublishingError) as exc:
            pub.withdraw_approval(db, ids[0])
        assert _code(exc) == "image_already_published"

@pytest.mark.parametrize("fields", [
    {"min_images": 9}, {"max_images": 61}, {"min_images": 41}, {"paused": None},
    {"publish_time": None}, {"min_images": None}, {"max_images": None},
])
def test_invalid_settings_preserve_existing_bounds(db, fields):
    pub.update_settings(db, max_images=40)
    with pytest.raises(pub.PublishingError) as exc:
        pub.update_settings(db, **fields)
    assert _code(exc) == "invalid_settings"
    assert pub.get_settings(db).max_images == 40


def test_settings_initialization_does_not_commit_caller_work(db):
    db.add(PublishBatch(name="uncommitted"))
    assert pub.get_settings(db).min_images == 10
    db.rollback()
    assert db.query(PublishBatch).count() == 0
