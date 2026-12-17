"""Workbench preset reuse, Discord admission and durable per-channel delivery."""

import hashlib

import pytest
from pydantic import SecretStr

from app.config import get_settings
from app.core import queue
from app.db import database
from app.db.series import SeriesPreset
from app.db.series_catalog import SeriesEntry, SeriesImport
from app.services import series_worker
from .test_recipe_admission import recipe_generation, shared_style
from .test_series_runs import Server, _generate, _request, _start


BOT = "/api/series/discord"
PRESETS = "/api/series/presets"
AUTH = {"Authorization": "Bearer fixture-token", "X-Series-Scope": "10:20:30"}
PLAIN = {"recipe_id": "cup", "expected_revision": 1, "subject": "teapot", "selection": None}
RANDOM = {"count": 2, "action_mode": "open", "outfit_mode": "open"}
NAMED = {"name": "Tea", "recipe_id": "cup", "selection": None, "images_per_group": 2}


@pytest.fixture(autouse=True)
def bot_token(monkeypatch):
    monkeypatch.setattr(get_settings(), "discord_series_token", SecretStr("fixture-token"))


@pytest.fixture
def catalog(shared_style):
    with database.SessionLocal() as db:
        db.add(SeriesImport(id="book", sha256="b" * 64, sheet="Sheet", active=True))
        for action in ("seated", "reading"):
            for outfit in ("blue", "white"):
                db.add(SeriesEntry(import_id="book", a=action, b="full", c=outfit, d="base",
                                   e=f"{action}, {outfit} shirt"))
        db.commit()


@pytest.fixture
def runtime(shared_style, tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "gallery_dir", str(tmp_path / "originals"))
    monkeypatch.setattr(queue, "SessionLocal", database.SessionLocal)
    queue._reset_for_test()
    series_worker.enable()
    yield Server()
    series_worker.disable()
    queue._reset_for_test()


def _ok(response):
    assert response.is_success, response.text
    return response.json()


def _reject(response, code, status=409):
    assert response.status_code == status, response.text
    assert response.json()["detail"]["code"] == code


def _preview(client, key="one", **values):
    view = _ok(client.post(BOT + "/preview", headers=AUTH, json={**PLAIN, **values}))
    return {"request_key": key, "input": view.pop("input"), "preview": view}


def _admit(client, request, headers=AUTH):
    return _ok(client.post(BOT + "/start", headers=headers, json=request))


def _pending(client, headers=AUTH):
    return _ok(client.get(BOT + "/notifications", headers=headers))["items"]


def test_preset_opt_in_and_revision_guard_leave_the_recipe_untouched(client, catalog):
    settings = {**NAMED, "selection": {**RANDOM, "locked": {"0": 1}}}
    item = _ok(client.post(PRESETS, json=settings))
    assert item["selection"]["locked"] == {}
    assert _ok(client.get(PRESETS))["items"] == [item]
    assert not _ok(client.get(BOT + "/options", headers=AUTH))["presets"]
    _reject(client.post(PRESETS, json=settings), "series_preset_duplicate")

    path = f"{PRESETS}/{item['id']}"
    edit = {**settings, "revision": item["revision"], "discord_enabled": True, "name": "Morning"}
    updated = _ok(client.put(path, json=edit))
    assert _ok(client.get(BOT + "/options", headers=AUTH))["presets"] == [updated]
    _reject(client.put(path, json=edit), "series_preset_stale")
    _reject(client.delete(path, params={"revision": item["revision"]}), "series_preset_stale")
    assert client.delete(path, params={"revision": updated["revision"]}).status_code == 204
    assert not _ok(client.get(PRESETS))["items"]
    assert _ok(client.get("/api/recipes/cup"))["revision"] == 1


def test_only_ready_shared_recipes_and_explicitly_enabled_presets_are_available(client, shared_style, recipe_generation):
    document, _, _ = recipe_generation
    private = _ok(client.post("/api/recipes", json={**document, "id": "private"}))
    _reject(client.post(PRESETS, json={**NAMED, "recipe_id": private["id"], "discord_enabled": True}),
            "recipe_unshared")
    _reject(client.post(BOT + "/preview", headers=AUTH, json={**PLAIN, "recipe_id": private["id"]}),
            "recipe_unshared")
    _ok(client.post(PRESETS, json={**NAMED, "discord_enabled": True}))
    before = _ok(client.get(BOT + "/options", headers=AUTH))
    assert [s["id"] for s in before["styles"]] == ["cup"] and len(before["presets"]) == 1
    request = _preview(client)
    shared_style[3].pop("VAEDecode")
    after = _ok(client.get(BOT + "/options", headers=AUTH))
    assert not after["styles"] and not after["presets"]
    _reject(client.post(BOT + "/start", json=request, headers=AUTH), "recipe_incompatible_template")
    assert not _pending(client)


def test_bot_access_requires_both_configured_credentials_and_a_complete_scope(client, shared_style, monkeypatch):
    for headers in ({}, {**AUTH, "Authorization": "Bearer wrong"}, {**AUTH, "X-Series-Scope": "10:20"}):
        _reject(client.get(BOT + "/options", headers=headers), "series_forbidden", 403)
    monkeypatch.setattr(get_settings(), "discord_series_token", None)
    _reject(client.post(BOT + "/preview", headers=AUTH, json=PLAIN), "series_forbidden", 403)


def test_scope_isolates_history_repeat_delivery_and_request_keys_from_workbench(client, catalog):
    request = _preview(client)
    original = _admit(client, request)
    run_id = original["id"]
    workbench = _start(client, _request(client, ids=None))
    assert workbench["id"] != run_id
    assert _ok(client.get(f"/api/series/runs/{run_id}"))["items"][0]["seed"] == original["items"][0]["seed"]
    assert [r["id"] for r in _ok(client.get(BOT + "/runs", headers=AUTH))["items"]] == [run_id]
    _reject(client.get(f"{BOT}/runs/{workbench['id']}", headers=AUTH), "series_not_found", 404)
    last = _ok(client.get(BOT + "/options", headers=AUTH))["last_input"]
    assert "subject" not in last and last["recipe_id"] == "cup"
    other_channel = "10:21:30"
    for scope in ("11:20:30", other_channel, "10:20:31"):
        other = {**AUTH, "X-Series-Scope": scope}
        assert _ok(client.get(BOT + "/options", headers=other))["last_input"] is None
        assert not _ok(client.get(BOT + "/runs", headers=other))["items"] and not _pending(client, other)
        _reject(client.get(f"{BOT}/runs/{run_id}", headers=other), "series_not_found", 404)
        _reject(client.post(f"{BOT}/notifications/{run_id}/ack?revision=1", headers=other), "series_not_found", 404)
        _reject(client.post(BOT + "/preview", headers=other, json={**PLAIN, "reuse_run_id": run_id}),
                "series_not_found", 404)
    distinct = _admit(client, request, {**AUTH, "X-Series-Scope": other_channel})
    assert distinct["id"] not in {run_id, workbench["id"]}


def test_preset_freezes_group_order_and_replay_precedes_live_revision_checks(client, catalog):
    fields = {**NAMED, "discord_enabled": True, "selection": {"count": 2, "entry_ids": [3, 1]},
              "images_per_group": 100}
    _reject(client.post(PRESETS, json={**fields, "images_per_group": 101}), "series_image_limit", 422)
    preset = _ok(client.post(PRESETS, json=fields))
    request = _preview(client, preset_id=preset["id"], preset_revision=preset["revision"],
                       selection=preset["selection"], images_per_group=preset["images_per_group"])
    first = _admit(client, request)
    assert [i["entry"]["id"] for i in first["items"]] == [3] * 100 + [1] * 100
    assert len({i["seed"] for i in first["items"]}) == 200
    _ok(client.put(f"{PRESETS}/{preset['id']}", json={**fields, "revision": preset["revision"], "discord_enabled": False}))
    assert _admit(client, request) == first
    changed = {**request, "input": {**request["input"], "subject": "mug"}}
    _reject(client.post(BOT + "/start", headers=AUTH, json=changed), "series_request_conflict")
    _reject(client.post(BOT + "/start", headers=AUTH, json={**request, "request_key": "two"}), "series_preset_stale")
    assert len(_pending(client)) == 1


def test_existing_discord_preset_without_pairing_still_varies_each_axis_individually(client, catalog):
    legacy = dict(count=3, action_mode="vary", outfit_mode="vary", actions=[], outfits=[],
                  b=None, d=None, entry_ids=[], row_start=None, row_end=None, locked={})
    with database.SessionLocal() as db:
        db.add(SeriesPreset(name="Legacy", recipe_id="cup", selection=legacy, images_per_group=1,
                            discord_enabled=True))
        db.commit()
    preset, = _ok(client.get(BOT + "/options", headers=AUTH))["presets"]
    request = _preview(client, preset_id=preset["id"], preset_revision=preset["revision"],
                       selection=preset["selection"])
    rows = request["preview"]["items"]
    assert len(rows) == len({r["a"] for r in rows}) == len({r["c"] for r in rows}) == 2
    _reject(client.post(BOT + "/start", headers=AUTH, json=request), "series_incomplete")


def test_cross_preset_keeps_the_selected_pairs_and_order_on_discord_subject_swap(client, catalog):
    selection = dict(count=4, action_mode="vary", outfit_mode="vary", pairing="cross")
    preset = _ok(client.post(PRESETS, json={**NAMED, "discord_enabled": True, "selection": selection}))
    request = _preview(client, preset_id=preset["id"], preset_revision=preset["revision"],
                       selection=preset["selection"], images_per_group=preset["images_per_group"])
    assert request["preview"]["matching"] == 4 and not request["preview"]["issues"]
    original = _admit(client, request)
    ordered = [row["id"] for row in request["preview"]["items"]]
    assert set(ordered) == {1, 2, 3, 4}
    saved = _ok(client.get(f"{BOT}/runs/{original['id']}", headers=AUTH))["input"]
    assert saved["selection"]["pairing"] == "cross"
    repeat = _preview(client, "repeat", **{**saved, "subject": "vase", "reuse_run_id": original["id"]})
    assert [row["id"] for row in repeat["preview"]["items"]] == ordered
    repeated = _admit(client, repeat)
    assert [item["entry"]["id"] for item in repeated["items"]] == [i for i in ordered for _ in range(2)]


def test_preset_repeat_override_applies_only_to_the_run_and_its_replay(client, catalog):
    fields = {**NAMED, "discord_enabled": True, "selection": {"count": 2, "entry_ids": [3, 1]}}
    preset = _ok(client.post(PRESETS, json=fields))
    request = _preview(client, preset_id=preset["id"], preset_revision=preset["revision"],
                       selection=preset["selection"], images_per_group=3)
    changed = {**request, "input": {**request["input"], "images_per_group": 2}}
    _reject(client.post(BOT + "/start", headers=AUTH, json=changed), "series_preview_stale")
    run = _admit(client, request)
    assert [i["entry"]["id"] for i in run["items"]] == [3, 3, 3, 1, 1, 1]
    assert _ok(client.get(PRESETS))["items"] == [preset]
    repeat = {**run["input"], "reuse_run_id": run["id"]}
    _reject(client.post(BOT + "/preview", headers=AUTH, json={**repeat, "images_per_group": 2}),
            "series_preview_stale")
    assert _admit(client, _preview(client, "repeat", **repeat))["total"] == 6


def test_cannot_forge_a_preset_or_submit_a_different_input_than_previewed(client, catalog):
    preset = _ok(client.post(PRESETS, json={**NAMED, "discord_enabled": True}))
    arbitrary = {**PLAIN, "selection": {"count": 1, "entry_ids": [1]}}
    _reject(client.post(BOT + "/preview", headers=AUTH, json=arbitrary), "series_mode_invalid", 422)
    forged = {**arbitrary, "preset_id": preset["id"], "preset_revision": preset["revision"], "images_per_group": 2}
    _reject(client.post(BOT + "/preview", headers=AUTH, json=forged), "series_preset_stale")
    request = _preview(client)
    request["input"]["images_per_group"] = 8
    _reject(client.post(BOT + "/start", headers=AUTH, json=request), "series_preview_stale")
    assert not _pending(client)


def test_bot_rejects_a_valid_workbench_preview_with_run_only_sampling_changes(client, shared_style):
    request = _request(client, ids=None, overrides={"seed_policy": "fixed", "steps": 24})
    request["input"] = {**PLAIN, "subject": request["preview"]["subject"]}
    _reject(client.post(BOT + "/start", headers=AUTH, json=request), "series_preview_stale")
    assert not _pending(client)


def test_unsharing_after_preview_blocks_new_admission_and_further_previews(client, shared_style):
    request = _preview(client)
    original = shared_style[0]
    _ok(client.put("/api/recipes/cup", headers={"If-Match": original.headers["ETag"]}, json={
        "document": {**original.json(), "shared_style": False}, "expected_revision": 1,
    }))
    _reject(client.post(BOT + "/start", headers=AUTH, json=request), "series_preview_stale")
    _reject(client.post(BOT + "/preview", headers=AUTH, json=PLAIN), "recipe_unshared")
    assert not _pending(client)


@pytest.mark.parametrize(("rule", "field", "target"), [
    ({"action_mode": "fixed", "outfit_mode": "vary", "actions": ["reading"]}, "a", "reading"),
    ({"action_mode": "vary", "outfit_mode": "fixed", "outfits": ["blue"]}, "c", "blue"),
])
def test_quick_modes_keep_the_requested_label_and_vary_the_other(client, catalog, rule, field, target):
    run = _admit(client, _preview(client, selection={"count": 2, **rule}))
    rows = [i["entry"] for i in run["items"]]
    assert len(rows) == 2 and {row[field] for row in rows} == {target}
    assert len({row["c" if field == "a" else "a"] for row in rows}) == 2


@pytest.mark.parametrize("rule", [
    RANDOM,
    {"action_mode": "fixed", "outfit_mode": "vary", "actions": ["reading"]},
    {"action_mode": "vary", "outfit_mode": "fixed", "outfits": ["blue"]},
    {"action_mode": "vary", "outfit_mode": "vary", "pairing": "cross"},
    {"action_mode": "vary", "outfit_mode": "vary", "pairing": "distinct"},
])
def test_quick_selection_repeats_each_previewed_group_with_fresh_seeds(client, catalog, rule):
    request = _preview(client, selection={"count": 2, **rule}, images_per_group=3)
    first, second = [row["id"] for row in request["preview"]["items"]]
    run = _admit(client, request)
    assert [i["entry"]["id"] for i in run["items"]] == [first, first, first, second, second, second]
    assert len({i["seed"] for i in run["items"]}) == 6
    options = _ok(client.get(BOT + "/options", headers=AUTH))
    assert options["supports_group_counts"] and options["last_input"]["images_per_group"] == 3


def test_quick_pairing_counts_and_draws_only_authorized_combinations(client, catalog):
    _ok(client.post("/api/series/catalog/entries", json=dict(
        a="sketching", b="full", c="green", d="base", e="sketching, green shirt")))
    rule = dict(count=1, action_mode="vary", outfit_mode="vary", pairing="cross",
                actions=["seated", "reading"], outfits=["blue", "white"])
    _reject(client.post(BOT + "/pairs", json=rule), "series_forbidden", 403)
    assert _ok(client.post(BOT + "/pairs", headers=AUTH, json=rule)) == {"possible": 4, "available": 4}
    unrestricted = {**rule, "actions": [], "outfits": []}
    assert _ok(client.post(BOT + "/pairs", headers=AUTH, json=unrestricted)) == {"possible": 9, "available": 5}
    request = _preview(client, selection={**rule, "count": 4})
    assert {item["entry"]["id"] for item in _admit(client, request)["items"]} == {1, 2, 3, 4}

    distinct = {**rule, "pairing": "distinct", "count": 2}
    _reject(client.post(BOT + "/pairs", headers=AUTH, json=distinct), "series_pairing_invalid", 422)
    rows = _preview(client, selection=distinct)["preview"]["items"]
    assert len({r["a"] for r in rows}) == len({r["c"] for r in rows}) == 2
    for override in ({"b": "full"}, {"d": "base"}, {"locked": {"0": 1}}):
        _reject(client.post(BOT + "/pairs", headers=AUTH, json={**rule, **override}), "series_mode_invalid", 422)
        _reject(client.post(BOT + "/preview", headers=AUTH, json={**PLAIN, "selection": {**rule, **override}}),
                "series_mode_invalid", 422)


def test_reuse_changes_only_subject_and_seeds_while_a_fresh_draw_uses_current_entries(client, catalog):
    original = _admit(client, _preview(client, selection=RANDOM))
    ids = [i["entry"]["id"] for i in original["items"]]
    repeat = {**original["input"], "subject": "pitcher", "reuse_run_id": original["id"]}
    next_run = _admit(client, _preview(client, "repeat", **repeat))
    assert [i["entry"]["id"] for i in next_run["items"]] == ids
    assert all(i["entry"]["positive_prompt"].startswith("pitcher,") for i in next_run["items"])
    assert [i["seed"] for i in original["items"]] != [i["seed"] for i in next_run["items"]]
    for entry_id in ids:
        _ok(client.delete(f"/api/series/catalog/entries/{entry_id}?revision=1"))
    assert client.post(BOT + "/preview", headers=AUTH, json=repeat).status_code == 409
    fresh = _preview(client, "redraw", **original["input"])
    assert {i["id"] for i in fresh["preview"]["items"]} == {1, 2, 3, 4} - set(ids)


def test_delivery_survives_restart_and_requires_the_current_completed_revision(client, runtime):
    run = _admit(client, _preview(client))
    ack = f"{BOT}/notifications/{run['id']}/ack"
    stale = {"revision": run["notification_revision"]}
    _reject(client.post(ack, headers=AUTH, params=stale), "series_in_progress")
    series_worker.tick(runtime)
    queue._reset_for_test()
    assert _pending(client)[0]["id"] == run["id"]
    _generate(runtime)
    delivery, = _pending(client)
    item, = delivery["items"]
    assert len(runtime.sent) == 1 and delivery["status"] == "completed"
    assert item["png_sha256"] == hashlib.sha256(runtime.content).hexdigest()
    assert item["original_url"] == _ok(client.get(f"/api/series/runs/{run['id']}"))["items"][0]["original_url"]
    _reject(client.post(ack, headers=AUTH, params=stale), "series_delivery_changed")
    assert client.post(ack, headers=AUTH, params={"revision": delivery["notification_revision"]}).status_code == 204
    assert not _pending(client)
    assert _ok(client.get(f"{BOT}/runs/{run['id']}", headers=AUTH)) == delivery


def test_workbench_retry_reopens_delivery_without_reusing_an_old_ack(client, runtime):
    run = _admit(client, _preview(client))
    runtime.error = True
    _generate(runtime)
    failed, = _pending(client)
    assert failed["status"] == "partial" and failed["failed"] == 1
    ack = f"{BOT}/notifications/{run['id']}/ack?revision={failed['notification_revision']}"
    assert client.post(ack, headers=AUTH).status_code == 204
    assert not _pending(client)
    _ok(client.post(f"/api/series/runs/{run['id']}/items/0/retry"))
    _reject(client.post(ack, headers=AUTH), "series_delivery_changed")
    runtime.error = False
    _generate(runtime)
    updated, = _pending(client)
    assert updated["completed"] == 1
    assert updated["items"][0]["seed"] == failed["items"][0]["seed"]


def _acknowledged_review(client, runtime, monkeypatch):
    run = _admit(client, _preview(client))
    runtime.lose_reply = True
    _generate(runtime)
    with monkeypatch.context() as patch:
        patch.setattr(runtime, "get_full_history", lambda: {})
        series_worker.tick(runtime)
    unknown, = _pending(client)
    assert unknown["needs_review"] == 1
    ack = f"{BOT}/notifications/{run['id']}/ack"
    prior = {"revision": unknown["notification_revision"]}
    assert client.post(ack, headers=AUTH, params=prior).status_code == 204
    assert not _pending(client)
    return ack, prior


def _poll_late_result(runtime, monkeypatch):
    monkeypatch.setattr(series_worker, "_last_history_check", float("-inf"))
    series_worker.tick(runtime)
    series_worker.tick(runtime)


def test_late_confirmed_failure_replaces_an_acknowledged_review_only_once(client, runtime, monkeypatch):
    ack, prior = _acknowledged_review(client, runtime, monkeypatch)
    runtime.error = True
    _poll_late_result(runtime, monkeypatch)
    failed, = _pending(client)
    assert failed["failed"] == 1 and failed["needs_review"] == 0
    _reject(client.post(ack, headers=AUTH, params=prior), "series_delivery_changed")
    assert client.post(ack, headers=AUTH, params={"revision": failed["notification_revision"]}).status_code == 204
    _poll_late_result(runtime, monkeypatch)
    assert not _pending(client) and len(runtime.sent) == 1


def test_late_history_without_a_readable_original_does_not_repeat_a_review_notification(client, runtime, monkeypatch):
    ack, prior = _acknowledged_review(client, runtime, monkeypatch)
    original = runtime.content
    runtime.content = b"not yet a PNG"
    _poll_late_result(runtime, monkeypatch)
    assert runtime.fetched and not _pending(client)
    runtime.content = original
    _poll_late_result(runtime, monkeypatch)
    resolved, = _pending(client)
    assert resolved["completed"] == 1 and len(runtime.sent) == 1
    _reject(client.post(ack, headers=AUTH, params=prior), "series_delivery_changed")
