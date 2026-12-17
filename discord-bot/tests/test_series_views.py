"""Exercise the Discord series flow without opening a gateway or sending media."""
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock

import discord
import pytest

from bot.api_client import BackendError
from bot.maintenance import Admission
from bot.series_views import open_history, open_series, result_view


def interaction():
    return SimpleNamespace(
        response=SimpleNamespace(
            defer=AsyncMock(), edit_message=AsyncMock(), send_modal=AsyncMock(),
            send_message=AsyncMock(), is_done=lambda: False,
        ),
        edit_original_response=AsyncMock(), followup=SimpleNamespace(send=AsyncMock()),
    )


def preview(data):
    groups = (data["selection"] or {}).get("count", 1)
    return {
        "input": data, "sampling": {"width": 832, "height": 1216},
        "negative_prompt": "blur", "issues": [], "revision": 2,
        "items": [{"a": "wave", "c": "coat", "positive_prompt": data["subject"]} for _ in range(groups)],
    }


@pytest.fixture
def runtime():
    options = {
        "max_series_images": 200,
        "supports_group_counts": True,
        "styles": [{"id": "ink", "title": "Ink", "revision": 2}],
        "presets": [], "last_input": None,
        "labels": {"a": ["wave"], "c": [f"coat {i}" for i in range(26)]},
    }
    api = SimpleNamespace(
        options=AsyncMock(return_value=options), preview=AsyncMock(side_effect=preview),
        start=AsyncMock(return_value={"id": 123, "total": 4}),
        history=AsyncMock(), run=AsyncMock(),
    )
    return SimpleNamespace(
        api=api, allowed=lambda i: True, admission=Admission(owner="owner", epoch="test", version="1"),
        images=AsyncMock(),
    )


def view_of(interaction):
    edit = interaction.edit_original_response if interaction.edit_original_response.called else interaction.response.edit_message
    return edit.await_args.kwargs["view"]


async def builder(runtime):
    i = interaction()
    await open_series(i, runtime)
    return view_of(i)


def button(view, label):
    return next(b for b in view.children if isinstance(b, discord.ui.Button) and b.label == label)


async def click(view, label):
    i = interaction()
    await button(view, label).callback(i)
    return i


async def input_value(view, label, value):
    modal = (await click(view, label)).response.send_modal.await_args.args[0]
    assert len(value) <= modal.value.max_length
    modal.value._value = value
    i = interaction()
    await modal.on_submit(i)
    return i


async def pick(view, n, *others, row=0):
    i = interaction()
    select = next(c for c in view.children if isinstance(c, discord.ui.Select) and c.row == row)
    select._refresh_state(i, {"values": [select.options[index].value for index in (n, *others)]})
    await select.callback(i)
    return view_of(i)


async def test_subject_only_starts_exactly_the_confirmed_preview_once(runtime):
    screen = await builder(runtime)
    invalid = await input_value(screen, "自訂", "201")
    invalid.response.send_message.assert_awaited_once()
    assert "200" in invalid.response.send_message.await_args.args[0]
    screen = view_of(await input_value(screen, "自訂", "200"))
    confirm = view_of(await input_value(screen, "輸入角色提示詞", "blue vase"))
    data = runtime.api.preview.await_args.args[0]
    assert data == dict(recipe_id="ink", expected_revision=2, subject="blue vase",
                        selection=None, images_per_group=200)
    runtime.api.start.assert_not_called()
    await click(confirm, "開始生成")
    await click(confirm, "開始生成")
    runtime.api.start.assert_awaited_once()
    assert runtime.api.start.await_args.args[1] == preview(data)


async def test_older_backend_does_not_offer_larger_series(runtime):
    del runtime.api.options.return_value["max_series_images"]
    del runtime.api.options.return_value["supports_group_counts"]
    screen = await builder(runtime)
    assert all(getattr(item, "label", None) != "動作 × 服裝" for item in screen.children)
    invalid = await input_value(screen, "自訂", "26")
    invalid.response.send_message.assert_awaited_once()
    assert "25" in invalid.response.send_message.await_args.args[0]
    grouped = view_of(await click(screen, "隨機組合"))
    assert all(getattr(item, "label", None) != "自訂每組" for item in grouped.children)
    await input_value(grouped, "輸入角色提示詞", "Sam")
    assert runtime.api.preview.await_args.args[0]["images_per_group"] == 1


@pytest.mark.parametrize(("label", "selection"), [
    ("固定服裝", dict(action_mode="vary", outfit_mode="fixed", outfits=["coat 25"])),
    ("固定動作", dict(action_mode="fixed", outfit_mode="vary", actions=["wave"])),
    ("隨機組合", dict(action_mode="open", outfit_mode="open")),
])
async def test_quick_mode_remembers_groups_and_copies_through_redraw_and_reopen(runtime, label, selection):
    screen = view_of(await click(await builder(runtime), label))
    if label == "固定服裝":
        screen = view_of(await click(screen, "下一頁"))
    if label != "隨機組合":
        screen = await pick(screen, 0)
    screen = view_of(await click(screen, "8 組"))
    screen = view_of(await click(screen, "每組 4 張"))
    assert "8 組 × 每組 4 張，共 32 張" in screen.content
    confirm = view_of(await input_value(screen, "輸入角色提示詞", "Sam"))
    data = runtime.api.preview.await_args.args[0]
    assert data["selection"] == dict(selection, count=8)
    assert data["images_per_group"] == 4
    await click(confirm, "重新抽選")
    assert runtime.api.preview.await_args.args[0] == data
    runtime.api.options.return_value["last_input"] = data
    restored = await builder(runtime)
    await input_value(restored, "輸入角色提示詞", "Lee")
    assert runtime.api.preview.await_args.args[0] == {**data, "subject": "Lee"}
    runtime.api.start.assert_not_called()


@pytest.fixture
def pairs(runtime):
    options = runtime.api.options.return_value
    options["supports_cross_pairs"] = True
    options["labels"]["a"] = [f"pose {i}" for i in range(26)]

    def available(selection):
        actions = selection["actions"] or options["labels"]["a"]
        outfits = selection["outfits"] or options["labels"]["c"]
        count = len(actions) * len(outfits)
        return dict(available=count, possible=count)

    runtime.api.pairs = AsyncMock(side_effect=available)
    return runtime


async def test_cross_picker_keeps_both_pages_and_all_42_pairs_through_redraw_and_reopen(pairs):
    screen = view_of(await click(await builder(pairs), "動作 × 服裝"))
    screen = await pick(screen, *range(6))
    screen = view_of(await click(screen, "動作下頁"))
    screen = await pick(screen, 0)
    screen = await pick(screen, *range(5), row=1)
    screen = view_of(await click(screen, "服裝下頁"))
    screen = await pick(screen, 0, row=1)
    screen = view_of(await click(screen, "服裝上頁"))
    assert "可用配對 42 / 42 組" in screen.content
    screen = view_of(await input_value(screen, "自訂每組", "3"))
    screen = view_of(await click(screen, "全部選取"))
    confirm = view_of(await input_value(screen, "輸入角色提示詞", "Sam"))
    request = pairs.api.preview.await_args.args[0]
    assert request["images_per_group"] == 3
    spec = request["selection"]
    assert spec["action_mode"] == spec["outfit_mode"] == "vary"
    assert spec["pairing"] == "cross" and spec["count"] == 42
    assert set(spec["actions"]) == {f"pose {i}" for i in [0, 1, 2, 3, 4, 5, 25]}
    assert set(spec["outfits"]) == {f"coat {i}" for i in [0, 1, 2, 3, 4, 25]}
    redraw = view_of(await click(confirm, "重新抽選"))
    assert pairs.api.preview.await_args.args[0] == request
    back = view_of(await click(redraw, "調整設定"))
    await input_value(back, "輸入角色提示詞", "Chris")
    assert pairs.api.preview.await_args.args[0] == {**request, "subject": "Chris"}
    pairs.api.options.return_value["last_input"] = request
    restored = view_of(await click(await builder(pairs), "動作 × 服裝"))
    await input_value(restored, "輸入角色提示詞", "Lee")
    assert pairs.api.preview.await_args.args[0] == {**request, "subject": "Lee"}
    pairs.api.start.assert_not_called()


@pytest.mark.parametrize(("available", "possible", "label", "count"), [
    (40, 42, "全部選取", 40),
    (676, 676, "抽選 200 組", 200),
])
async def test_cross_picker_limits_selection_to_available_pairs_and_series_cap(pairs, available, possible, label, count):
    pairs.api.pairs = AsyncMock(return_value=dict(available=available, possible=possible))
    screen = view_of(await click(await builder(pairs), "動作 × 服裝"))
    assert f"可用配對 {available} / {possible} 組" in screen.content
    screen = view_of(await click(screen, label))
    await input_value(screen, "輸入角色提示詞", "Sam")
    assert pairs.api.preview.await_args.args[0]["selection"]["count"] == count


async def test_cross_picker_recalculates_capacity_after_repeat_change(pairs):
    screen = view_of(await click(await builder(pairs), "動作 × 服裝"))
    screen = view_of(await click(screen, "抽選 200 組"))
    screen = view_of(await input_value(screen, "自訂每組", "3"))
    assert button(screen, "輸入角色提示詞").disabled
    screen = view_of(await click(screen, "抽選 66 組"))
    confirm = view_of(await input_value(screen, "輸入角色提示詞", "Sam"))
    assert "66 組 × 每組 3 張，共 198 張" in confirm.content


async def test_quick_mode_blocks_overflow_and_keeps_subject_only_count_separate(runtime):
    screen = view_of(await click(await builder(runtime), "隨機組合"))
    screen = view_of(await input_value(screen, "自訂組數", "25"))
    invalid = await input_value(screen, "自訂每組", "0")
    invalid.response.send_message.assert_awaited_once()
    screen = view_of(await input_value(screen, "自訂每組", "9"))
    assert button(screen, "輸入角色提示詞").disabled
    screen = view_of(await click(screen, "每組 8 張"))
    assert not button(screen, "輸入角色提示詞").disabled
    assert "共 200 張" in screen.content
    plain = view_of(await click(screen, "僅角色"))
    await input_value(plain, "輸入角色提示詞", "Sam")
    data = runtime.api.preview.await_args.args[0]
    assert data["selection"] is None and data["images_per_group"] == 25


async def test_individually_distinct_picker_keeps_selected_axes_and_custom_count(pairs):
    screen = view_of(await click(await builder(pairs), "動作 × 服裝"))
    screen = await pick(screen, *range(7))
    screen = await pick(screen, *range(6), row=1)
    screen = view_of(await click(screen, "各自不重複"))
    screen = view_of(await input_value(screen, "自訂組數", "6"))
    confirm = view_of(await input_value(screen, "輸入角色提示詞", "Sam"))
    assert "各自不重複" in confirm.content
    await click(confirm, "開始生成")
    spec = pairs.api.start.await_args.args[1]["input"]["selection"]
    assert spec["pairing"] == "distinct" and spec["count"] == 6
    assert len(spec["actions"]) == 7 and len(spec["outfits"]) == 6


async def test_remembered_preset_uses_current_revisions_order_and_fresh_subject(runtime):
    options = runtime.api.options.return_value
    preset = dict(id=17, revision=3, name="Two cups", recipe_id="ink",
                  selection=dict(count=2, entry_ids=[7, 2]), images_per_group=4)
    options["presets"] = [preset]
    options["last_input"] = dict(preset_id=17, preset_revision=2, subject="previous text", recipe_id="ink")
    screen = await builder(runtime)
    assert "Two cups" in screen.content and "previous text" not in screen.content
    await input_value(screen, "輸入角色提示詞", "red vase")
    assert runtime.api.preview.await_args.args[0] == dict(
        preset_id=17, preset_revision=3, recipe_id="ink", expected_revision=2,
        selection=preset["selection"], images_per_group=4, subject="red vase",
    )


async def test_preset_repeat_override_keeps_filters_and_resets_on_next_open(runtime):
    options = runtime.api.options.return_value
    selection = dict(count=2, entry_ids=[7, 2])
    preset = dict(id=17, revision=3, name="Two cups", recipe_id="ink",
                  selection=selection, images_per_group=4)
    options["presets"] = [deepcopy(preset)]
    screen = await pick(await builder(runtime), 1)
    screen = view_of(await input_value(screen, "自訂每組", "3"))
    assert "2 組 × 每組 3 張，共 6 張" in screen.content
    confirm = view_of(await input_value(screen, "輸入角色提示詞", "Sam"))
    await click(confirm, "開始生成")
    data = runtime.api.start.await_args.args[1]["input"]
    assert data == dict(recipe_id="ink", expected_revision=2, subject="Sam", preset_id=17,
                        preset_revision=3, selection=selection, images_per_group=3)
    options["last_input"] = data
    restored = await builder(runtime)
    assert "2 組 × 每組 4 張，共 8 張" in restored.content
    assert options["presets"] == [preset]


async def test_preset_can_restore_saved_count_after_exceeding_the_limit(runtime):
    options = runtime.api.options.return_value
    options["presets"] = [dict(id=7, revision=2, name="Portraits", recipe_id="ink",
                               selection=dict(count=50), images_per_group=2)]
    screen = await pick(await builder(runtime), 1)
    screen = view_of(await click(screen, "每組 8 張"))
    assert button(screen, "輸入角色提示詞").disabled and "每組最多 4 張" in screen.content
    screen = view_of(await click(screen, "恢復方案張數"))
    confirm = view_of(await input_value(screen, "輸入角色提示詞", "Sam"))
    assert "50 組 × 每組 2 張，共 100 張" in confirm.content


@pytest.mark.parametrize(("pairing", "label"), [
    ("cross", "交叉組合"), ("distinct", "各自不重複"), (None, "各自不重複"),
])
async def test_preset_keeps_pairing_mode_through_preview_redraw_and_start(runtime, pairing, label):
    spec = dict(action_mode="vary", outfit_mode="vary", count=42 if pairing == "cross" else 6,
                actions=[f"pose {i}" for i in range(7)], outfits=[f"coat {i}" for i in range(6)])
    if pairing:
        spec["pairing"] = pairing
    preset = dict(id=8, revision=1, name="Studio", recipe_id="ink", selection=deepcopy(spec), images_per_group=1)
    runtime.api.options.return_value["presets"] = [preset]
    screen = await pick(await builder(runtime), 1)
    assert label in screen.content
    confirm = view_of(await input_value(screen, "輸入角色提示詞", "Sam"))
    assert label in confirm.content
    redraw = view_of(await click(confirm, "重新抽選"))
    assert label in redraw.content
    await click(redraw, "開始生成")
    assert runtime.api.start.await_args.args[1]["input"]["selection"] == spec


async def test_short_draw_cannot_start(runtime):
    def short(data):
        result = preview(data)
        return {**result, "items": result["items"][:1], "issues": ["short draw"]}

    runtime.api.preview.side_effect = short
    screen = view_of(await click(await builder(runtime), "隨機組合"))
    confirm = view_of(await input_value(screen, "輸入角色提示詞", "blue vase"))
    assert button(confirm, "開始生成").disabled
    await click(confirm, "開始生成")
    runtime.api.start.assert_not_called()


async def test_unconfirmed_start_requires_same_key_and_preview_on_retry(runtime):
    runtime.api.start.side_effect = [BackendError("lost"), {"id": 7, "total": 4}]
    confirm = view_of(await input_value(await builder(runtime), "輸入角色提示詞", "blue vase"))
    retry = view_of(await click(confirm, "開始生成"))
    await click(retry, "重試上次送出")
    first, second = runtime.api.start.await_args_list
    assert first == second and first.args[0]
    runtime.api.preview.assert_awaited_once()


async def test_history_reruns_and_changes_subject_with_the_original_rows_but_redraw_removes_reuse(runtime):
    data = dict(recipe_id="ink", expected_revision=2, images_per_group=1, subject="Sam",
                selection=dict(action_mode="open", outfit_mode="open", count=4), reuse_run_id=5)
    run = dict(id=7, input=deepcopy(data), recipe_id="ink", subject="Sam", status="completed",
               completed=4, outstanding=0, total=4, failed=0, needs_review=0)
    runtime.api.history.return_value = [run]
    runtime.api.run.return_value = run
    i = interaction()
    await open_history(i, runtime)
    controls = await pick(view_of(i), 0)
    await click(controls, "同組合再生成")
    assert runtime.api.preview.await_args.args[0] == {**data, "reuse_run_id": 7}
    await input_value(controls, "更換角色", "Chris")
    assert runtime.api.preview.await_args.args[0] == {**data, "reuse_run_id": 7, "subject": "Chris"}
    await click(controls, "重新抽選生成")
    assert "reuse_run_id" not in runtime.api.preview.await_args.args[0]
    assert run["input"] == data
    runtime.api.start.assert_not_called()


async def test_permissions_rechecked_for_image_buttons_and_after_modal_open(runtime):
    controls = result_view(runtime, {"id": 3, "outstanding": 0, "completed": 4})
    modal = (await click(controls, "更換角色")).response.send_modal.await_args.args[0]
    modal.value._value = "Sam"
    runtime.allowed = lambda i: False
    await modal.on_submit(interaction())
    await click(controls, "取得原圖")
    runtime.api.run.assert_not_called()
    runtime.api.preview.assert_not_called()
    runtime.images.assert_not_called()
