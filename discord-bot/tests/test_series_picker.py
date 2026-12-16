"""Private Discord history interactions with a synthetic 200-image series."""
from types import SimpleNamespace
from unittest.mock import AsyncMock

import discord
import pytest

from bot.maintenance import Admission
from bot.series_views import open_history, result_view
from test_series_views import button, click, input_value, interaction, pick, view_of


@pytest.fixture
def runtime():
    run = dict(id=28, origin="workbench", recipe_id="ink", subject="Still life",
               status="running", total=200, completed=199, outstanding=1, failed=0, needs_review=0)
    state = dict(total=200, revision=5, selected=[], available=list(range(1, 198)),
                 batched=[198], published=[199], approved=[196], min_images=10, max_images=60,
                 default_tier="Art", drafts=[
                     dict(id=i, name=f"Draft {i}", count=59 if i == 1 else 8, tier="Art", version=f"v{i}")
                     for i in range(1, 25)
                 ])

    def change(run_id, revision, numbers):
        assert run_id == 28 and revision == state["revision"]
        state.update(revision=revision + 1, selected=numbers)
        return state.copy()

    api = SimpleNamespace(
        history=AsyncMock(return_value=[run]), summary=AsyncMock(return_value=run),
        picker=AsyncMock(return_value=state), picker_sheet=AsyncMock(return_value=b"sheet"),
        picker_original=AsyncMock(return_value=b"original"), set_picks=AsyncMock(side_effect=change),
        save_picks=AsyncMock(), queue_picks=AsyncMock(return_value={"position": 3}),
    )
    return SimpleNamespace(api=api, allowed=lambda i: True, admission=Admission(owner="owner", epoch="test", version="1"))


async def detail(runtime):
    i = interaction()
    await open_history(i, runtime)
    return await pick(view_of(i), 0)


async def open_grid(runtime):
    return view_of(await click(await detail(runtime), "選圖發布"))


async def test_only_visible_numbers_load_and_toggles_reuse_the_attachment(runtime):
    api = runtime.api
    history = await detail(runtime)
    api.picker_sheet.assert_not_called()
    api.picker_original.assert_not_called()
    public = result_view(runtime, api.summary.return_value)
    assert all(b.label != "選圖發布" for b in public.children)
    grid = view_of(await click(history, "選圖發布"))
    api.picker_sheet.assert_awaited_once_with(28, list(range(1, 10)))
    changed = await click(grid, "002")
    assert "attachments" not in changed.edit_original_response.await_args.kwargs
    assert api.picker_sheet.await_count == 1
    end = view_of(await input_value(view_of(changed), "跳頁", "23"))
    api.picker_sheet.assert_awaited_with(28, [199, 200])
    assert button(end, "199 已發布").disabled and button(end, "200 不可用").disabled
    page = view_of(await click(end, "上一頁"))
    assert button(page, "198 已分批").disabled
    page = view_of(await input_value(page, "輸入編號", "197, 3, 4-5, 3"))
    api.set_picks.assert_awaited_with(28, 6, [2, 3, 4, 5, 197])
    review = view_of(await click(page, "已選 (5)"))
    api.picker_sheet.assert_awaited_with(28, [2, 3, 4, 5, 197])
    api.picker_original.assert_not_called()
    original = view_of(await input_value(review, "看大圖", "197"))
    api.picker_original.assert_awaited_once_with(28, 197)
    await click(original, "✓ 197")
    api.picker_sheet.assert_awaited_with(28, [2, 3, 4, 5])
    assert button(await open_grid(runtime), "✓ 002")


async def test_bulk_selection_rejects_blocked_or_excess_numbers_as_a_unit(runtime):
    grid = await open_grid(runtime)
    for group in ("1, 198", "4-2", "1-61"):
        response = await input_value(grid, "輸入編號", group)
        assert response.response.send_message.await_args.kwargs["ephemeral"]
    runtime.api.set_picks.assert_not_called()
    grid = view_of(await click(grid, "本頁全選"))
    runtime.api.set_picks.assert_awaited_with(28, 5, list(range(1, 10)))
    await click(grid, "取消本頁")
    runtime.api.set_picks.assert_awaited_with(28, 6, [])


async def test_completed_neighbor_replaces_its_placeholder_during_selection(runtime):
    api = runtime.api
    api.picker.return_value['available'].remove(3)
    grid = await open_grid(runtime)
    assert button(grid, "003 不可用").disabled
    api.picker.return_value['available'].append(3)
    updated = view_of(await click(grid, "001"))
    assert api.picker_sheet.await_count == 2
    assert not button(updated, "003").disabled


async def test_stale_selections_can_be_removed_before_confirming(runtime):
    runtime.api.picker.return_value["selected"] = [1, 198, 199]
    review = view_of(await click(await open_grid(runtime), "已選 (3)"))
    assert button(review, "核准選項").disabled
    review = view_of(await click(review, "⚠ 199"))
    review = view_of(await click(review, "⚠ 198"))
    assert not button(review, "核准選項").disabled
    runtime.api.picker.return_value["revision"] += 1
    changed = await click(review, "核准選項")
    assert "更新" in changed.response.send_message.await_args.args[0]
    runtime.api.save_picks.assert_not_called()


async def test_private_media_requires_continued_access_and_respects_upload_limit(runtime):
    grid = await open_grid(runtime)
    modal = (await click(grid, "看大圖")).response.send_modal.await_args.args[0]
    modal.value._value = "2"
    too_large = interaction()
    too_large.filesize_limit = 5
    await modal.on_submit(too_large)
    too_large.edit_original_response.assert_not_called()
    assert "上傳限制" in too_large.response.send_message.await_args.args[0]
    modal = (await click(grid, "看大圖")).response.send_modal.await_args.args[0]
    modal.value._value = "3"
    runtime.allowed = lambda i: False
    await modal.on_submit(interaction())
    runtime.api.picker_original.assert_awaited_once_with(28, 2)
    await click(grid, "001")
    runtime.api.set_picks.assert_not_called()


async def destination(runtime):
    runtime.api.picker.return_value["selected"] = [3, 9]
    review = view_of(await click(await open_grid(runtime), "已選 (2)"))
    return view_of(await click(review, "核准選項"))


async def test_existing_draft_checks_capacity_and_queue_requires_separate_confirmation(runtime):
    api = runtime.api
    over = await pick(await destination(runtime), 2)
    assert button(over, "核准並存入草稿").disabled
    menu = view_of(await click(over, "更改去向"))
    last = view_of(await click(menu, "下一頁"))
    confirm = await pick(last, 0)
    api.save_picks.assert_not_called()
    batch = dict(id=24, name="Draft 24", count=10, tier="Art", version="v25")
    api.save_picks.return_value = dict(revision=6, batch=batch, count=2, min_images=10, max_images=60)
    saved = view_of(await click(confirm, "核准並存入草稿"))
    api.save_picks.assert_awaited_once_with(28, 5, batch_id=24, batch_version="v24")
    api.queue_picks.assert_not_called()
    result = await click(saved, "確認加入佇列")
    assert "第 3 位" in result.edit_original_response.await_args.kwargs["content"]
    await click(saved, "確認加入佇列")
    api.queue_picks.assert_awaited_once_with(28, 6, 24)


async def test_small_new_draft_and_pool_approval_remain_off_queue(runtime):
    api = runtime.api
    choices = await destination(runtime)
    menu = next(item for item in choices.children if isinstance(item, discord.ui.Select))
    i = interaction()
    menu._refresh_state(i, {"values": ["1"]})
    await menu.callback(i)
    modal = i.response.send_modal.await_args.args[0]
    modal.value._value = "Landscape"
    submitted = interaction()
    await modal.on_submit(submitted)
    batch = dict(id=25, name="Landscape", count=2, tier="Art", version="v1")
    api.save_picks.return_value = dict(revision=6, batch=batch, count=2, min_images=10, max_images=60)
    saved = view_of(await click(view_of(submitted), "核准並存入草稿"))
    api.save_picks.assert_awaited_once_with(28, 5, new_batch_name="Landscape")
    assert "還需 8 張" in saved.content and len(saved.children) == 1
    api.save_picks.return_value["batch"] = None
    confirm = await pick(await destination(runtime), 0)
    pool = view_of(await click(confirm, "僅核准"))
    api.save_picks.assert_awaited_with(28, 5)
    assert "未分批" in pool.content and len(pool.children) == 1
    api.queue_picks.assert_not_called()


async def test_ambiguous_approval_stops_duplicate_attempts(runtime):
    runtime.api.save_picks.side_effect = TimeoutError()
    confirm = await pick(await destination(runtime), 0)
    response = await click(confirm, "僅核准")
    assert "/publish" in response.edit_original_response.await_args.kwargs["content"]
    await click(confirm, "僅核准")
    runtime.api.save_picks.assert_awaited_once()


async def test_reopening_an_unchanged_saved_draft_can_finish_without_saving_again(runtime):
    batch = dict(id=30, name="Sky", count=10, tier="Art", version="v1")
    runtime.api.picker.return_value["last_saved"] = dict(
        revision=5, batch=batch, count=2, min_images=10, max_images=60)
    grid = await open_grid(runtime)
    saved = view_of(await click(grid, "上次草稿"))
    runtime.api.queue_picks.assert_not_called()
    await click(saved, "確認加入佇列")
    runtime.api.queue_picks.assert_awaited_once_with(28, 5, 30)
    runtime.api.save_picks.assert_not_called()
