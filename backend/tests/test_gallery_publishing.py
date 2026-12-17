"""Filtering Gallery originals by their current publication state."""
from datetime import datetime
from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from app.config import get_settings
from app.db import database
from app.db.models import GeneratedImage
from app.services import publishing as pub


def test_gallery_filters_before_paging_and_separates_approvals_from_batches(client):
    with database.SessionLocal() as db:
        # Tied timestamps reproduce a single multi-image generation.
        db.add_all(
            GeneratedImage(id=i, image_path=f"{i}.png", checkpoint="A" if i <= 25 else "B",
                           created_at=datetime(2026, 12, 17))
            for i in range(1, 27)
        )
        db.commit()
        pub.approve_images(db, [1, 2, 3, 4, 5, 26], "web")
        unnamed = pub.create_batch(db, image_ids=[2, 3, 26]).id
        failed = pub.create_batch(db, name="Same name", image_ids=[4])
        failed.status = pub.FAILED
        db.commit()
        sent = pub.create_batch(db, name="Same name", image_ids=[5])
        sent.status = pub.PUBLISHED
        db.commit()
        sent_id = sent.id
        empty = pub.create_batch(db).id

    def query(status, **kw):
        res = client.get("/api/gallery/", params=dict(checkpoint="A", publish_status=status, **kw))
        assert res.status_code == 200
        return res.json()

    page = query("batched", batch_id=unnamed, limit=1, offset=1)
    assert (page["total"], [item["id"] for item in page["items"]]) == (2, [2])
    assert page["status_counts"] == {
        "all": 25, "unapproved": 20, "approved": 1, "batched": 3, "published": 1,
    }
    options = {b["id"]: b for b in page["batches"]}
    assert options[unnamed]["count"] == 2 and options[unnamed]["name"] is None
    assert options[empty]["count"] == 0 and sent_id not in options
    assert query("batched", batch_id=sent_id)["total"] == 0
    assert [i["id"] for i in query("batched")["items"]] == [4, 3, 2]
    assert [i["id"] for i in query("approved")["items"]] == [1]
    assert [i["id"] for i in query("published", batch_id=sent_id)["items"]] == [5]
    assert query("unapproved")["total"] == 20
    assert not query("approved", lora="absent")["total"]


def test_actions_cannot_withdraw_or_approve_a_stale_filtered_selection(client):
    with database.SessionLocal() as db:
        db.add_all(GeneratedImage(id=i, image_path=f"{i}.png") for i in range(1, 4))
        db.commit()
        pub.approve_images(db, [1, 2, 3], "web")
        first = pub.create_batch(db, image_ids=[1, 2, 3]).id
        second = pub.create_batch(db, image_ids=[2]).id
    scope = dict(publish_status="batched", batch_id=first)
    page = client.get("/api/gallery/", params=dict(**scope, checked_ids="2,3,1", limit=1)).json()
    assert set(page["matching_ids"]) == {1, 3}
    body = dict(image_ids=[1, 2, 3], expected_scope=scope)
    for path, extra in [("/withdraw", {}), ("", {"via": "web"})]:
        response = client.post("/api/publishing/approvals" + path, json={**body, **extra})
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "selection_changed"
    with database.SessionLocal() as db:
        states = pub.publish_state_for(db, [1, 2, 3])
        assert [state["batch_id"] for state in states.values()] == [first, second, first]


def test_local_previews_and_gallery_distinguish_working_copy_from_uploaded_post(client, tmp_path, monkeypatch):
    client = TestClient(client.app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000))
    config = get_settings()
    gallery = tmp_path / "gallery"
    gallery.mkdir()
    monkeypatch.setattr(config, "gallery_dir", str(gallery))
    monkeypatch.setattr(config, "publishing_dir", str(tmp_path / "private"))
    monkeypatch.setattr(pub, "_clock", lambda: datetime(2026, 12, 17, 9))
    with database.SessionLocal() as db:
        pub.update_settings(db, default_tier="Gold", publish_time="09:00")
        ids = list(range(1, 11))
        for i in ids:
            Image.new("RGB", (610, 30), "white").save(gallery / f"{i}.png")
            db.add(GeneratedImage(id=i, image_path=f"{i}.png"))
        db.commit()
        pub.approve_images(db, ids, "web")
        batch = pub.create_batch(db, "First", ids).id
        pub.mark_ready(db, batch)
    endpoint = f"/api/publishing/batches/{batch}/folder"
    assert client.get(endpoint, headers={"Origin": "https://other.example"}).status_code == 403
    initial = client.get(endpoint).json()
    working = Path(initial["path"]) / initial["files"][0]["name"]
    Image.new("RGB", (610, 30), "red").save(working)
    with database.SessionLocal() as db:
        attempt = pub.claim_next(db).attempt_id
        pub.capture_attempt(db, attempt, title="First", tier="Gold")
    saved = client.get(endpoint).json()["captured"]
    Image.new("RGB", (610, 30), "blue").save(working)
    with database.SessionLocal() as db:
        pub.update_batch(db, batch, name="Later")
        pub.report_attempt(db, attempt, "published", post_url="https://www.patreon.com/creator/posts/42")
        pub.withdraw_approval(db, 10)
    info = client.get(endpoint).json()
    assert info["history"][0]["files"] == saved["files"]
    assert info["history"][0]["title"] == "First"
    assert info["files"][0]["modified"] and len(info["files"]) == 9
    assert info["files"][0]["url"] != initial["files"][0]["url"]
    assert client.get(initial["files"][0]["url"]).status_code == 404
    for item, channel in [(saved["files"][0], 0), (info["files"][0], 2)]:
        assert client.get(item["url"], headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
        preview = client.get(item["url"])
        assert "no-store" in preview.headers["cache-control"]
        with Image.open(BytesIO(preview.content)) as image:
            assert max(image.size) <= 480 and image.getpixel((0, 0))[channel] > 240
    with Image.open(gallery / "1.png") as source:
        assert source.getpixel((0, 0)) == (255, 255, 255)
    result = client.get("/api/gallery/?publish_status=published").json()
    assert result["total"] == 9 and result["batches"][0]["name"] == "First"
    after = client.get("/api/gallery/?publish_status=unapproved").json()
    assert after["items"][0]["publish_state"]["previous_batch_id"] == batch
