"""Owner-only, paginated contact sheets and publishing from series history."""
from dataclasses import dataclass, replace
from io import BytesIO
import re

import discord

from .delivery import DISCORD_UPLOAD_LIMIT_BYTES
from .publishing_views import batch_name
from .series_views import NO_MENTIONS, PRIMARY, REQUEST_ERRORS, SECONDARY, _View, _failure, _notice, _text


PAGE_SIZE = 9
GREEN = discord.ButtonStyle.success


@dataclass(frozen=True)
class _Location:
    run_id: int
    state: dict
    page: int = 0
    review: int | None = None
    original: int | None = None


class _Input(discord.ui.Modal):
    def __init__(self, parent, label, submit, *, limit=3, default=None, placeholder=None):
        super().__init__(title=label, timeout=300)
        self.parent, self.submit = parent, submit
        self.value = discord.ui.TextInput(label=label, max_length=limit, default=default, placeholder=placeholder)
        self.add_item(self.value)

    async def on_submit(self, interaction):
        await self.parent.handle(interaction, lambda i: self.submit(i, self.value.value.strip()))


async def _show(previous, interaction, view, *, deferred=False, refresh=False):
    """Only edit the private history message. A toggle keeps its existing attachment."""
    if not deferred:
        await interaction.response.defer()
    kwargs = {}
    media = getattr(view, "media", None)
    if refresh or media != getattr(previous, "media", None):
        files = []
        if media:
            run_id = view.location.run_id
            if view.location.original:
                data = await previous.api.picker_original(run_id, media)
                filename = f"series-{run_id}-{media:03}.png"
            else:
                data = await previous.api.picker_sheet(run_id, media)
                filename = f"series-{run_id}-sheet.jpg"
            guild_limit = getattr(getattr(interaction, "guild", None), "filesize_limit", DISCORD_UPLOAD_LIMIT_BYTES)
            limit = getattr(interaction, "filesize_limit", None) or guild_limit
            if len(data) > min(limit, guild_limit, DISCORD_UPLOAD_LIMIT_BYTES):
                await _notice(interaction, "超過 Discord 上傳限制，請回工作台查看。")
                return
            files.append(discord.File(BytesIO(data), filename=filename))
        kwargs["attachments"] = files
    if previous.runtime.allowed(interaction):
        await interaction.edit_original_response(content=view.content, view=view, allowed_mentions=NO_MENTIONS, **kwargs)
        previous.stop()


async def open_picker(previous, interaction, run_id):
    """Called only from an already deferred, ephemeral history detail."""
    state = await previous.api.picker(run_id)
    await _show(previous, interaction, _Grid(previous.runtime, _Location(run_id, state)), deferred=True)


def _numbers(text, total):
    numbers = set()
    for part in re.split(r"[,、，\s]+", text):
        if not re.fullmatch(r"\d{1,3}(-\d{1,3})?", part):
            return None
        ends = list(map(int, part.split("-")))
        if not 1 <= ends[0] <= ends[-1] <= total:
            return None
        numbers.update(range(ends[0], ends[-1] + 1))
    return numbers


class _Grid(_View):
    def __init__(self, runtime, location):
        super().__init__(runtime)
        data = location.state
        self.selected = set(data["selected"])
        self.available = set(data["available"])
        reviewing = location.review is not None and bool(self.selected)
        self.numbers = sorted(self.selected) if reviewing else list(range(1, data["total"] + 1))
        self.pages = (len(self.numbers) + PAGE_SIZE - 1) // PAGE_SIZE
        self.page = min(location.review if reviewing else location.page, self.pages - 1)
        self.location = replace(location, review=self.page if reviewing else None)
        self.content = f"**系列 #{location.run_id} · {'檢查已選' if reviewing else '選圖發布'}**"
        self.content += f"　已選 {len(self.selected)} 張"
        visible = self.available.union(data["batched"], data["published"])
        self.viewable = [n for n in self.numbers if n in visible]
        if location.original in self.viewable:
            self.original(location.original)
            return
        self.location = replace(self.location, original=None)
        self.content += f"\n第 {self.page + 1} / {self.pages} 頁 · 按編號選取或取消，勾選自動保留。"
        if self.selected - self.available:
            self.content += "\n部分勾選已不可用，請先取消標有 ⚠ 的項目。"
        self.media = self.numbers[self.page * PAGE_SIZE:(self.page + 1) * PAGE_SIZE]
        for index, n in enumerate(self.media):
            self.number_button(n, index // 3)
        self.button("上一頁", lambda i: self.turn(i, self.page - 1), row=3, disabled=not self.page)
        self.button("跳頁", lambda i: i.response.send_modal(_Input(self, f"頁碼（1～{self.pages}）", self.jump)), row=3)
        if not reviewing:
            self.button("輸入編號", lambda i: i.response.send_modal(_Input(
                self, "輸入圖片編號或範圍", self.manual, limit=1000, placeholder="1, 5, 8, 12-20")), row=3)
        self.button("更新", self.refresh, row=3)
        self.button("下一頁", lambda i: self.turn(i, self.page + 1), row=3, disabled=self.page + 1 == self.pages)
        if reviewing:
            self.button("繼續挑選", lambda i: self.go(i, review=None), row=4)
        else:
            eligible = self.available.intersection(self.media)
            if eligible - self.selected:
                self.button("本頁全選", lambda i: self.update(i, self.selected | eligible), row=4)
            else:
                self.button("取消本頁", lambda i: self.update(i, self.selected.difference(self.media)),
                            row=4, disabled=self.selected.isdisjoint(self.media))
        first = next((n for n in self.media if n in self.viewable), None)
        self.button("看大圖", lambda i: i.response.send_modal(_Input(
            self, "查看圖片編號", self.enlarge, default=str(first))), row=4, disabled=not first)
        if reviewing:
            self.button("核准選項", self.destination, row=4, style=PRIMARY, disabled=not self.selected <= self.available)
        else:
            self.button(f"已選 ({len(self.selected)})", lambda i: self.go(i, review=0),
                        row=4, style=PRIMARY, disabled=not self.selected)
            recent = data.get("last_saved")
            if recent and recent["batch"]:
                self.content += f"\n上次已存入草稿 #{recent['batch']['id']}，尚未排程。"
                self.button("上次草稿", lambda i: _show(self, i, _Saved(runtime, location.run_id, recent)), row=4)
            elif recent:
                self.content += f"\n上次已核准 {recent['count']} 張，存入未分批圖片池。"

    def number_button(self, n, row):
        data = self.location.state
        label = f"{n:03}"
        if n in self.selected and n not in self.available:
            label = "⚠ " + label
        elif n in self.selected:
            label = "✓ " + label
        elif n in data["published"]:
            label += " 已發布"
        elif n in data["batched"]:
            label += " 已分批"
        elif n not in self.available:
            label += " 不可用"
        elif n in data["approved"]:
            label += " 已核准"
        style = GREEN if n in self.selected else SECONDARY
        if n in self.selected and n not in self.available:
            style = discord.ButtonStyle.danger
        self.button(label, lambda i: self.update(i, self.selected ^ {n}), row=row, style=style,
                    disabled=n not in self.available and n not in self.selected)

    def original(self, number):
        self.media = number
        idx = self.viewable.index(number)
        self.content += f"\n第 {number} 張原圖"
        self.button("上一張", lambda i: self.go(i, original=self.viewable[idx - 1]), disabled=not idx)
        self.number_button(number, 0)
        self.button("下一張", lambda i: self.go(i, original=self.viewable[idx + 1]),
                    disabled=idx + 1 == len(self.viewable))
        self.button("返回縮圖", lambda i: self.turn(i, self.numbers.index(number) // PAGE_SIZE), row=1)

    async def go(self, interaction, **changes):
        await _show(self, interaction, _Grid(self.runtime, replace(self.location, **changes)))

    async def turn(self, interaction, page):
        key = "review" if self.location.review is not None else "page"
        await self.go(interaction, original=None, **{key: page})

    async def jump(self, interaction, value):
        if not value.isdecimal() or not 1 <= int(value) <= self.pages:
            await _notice(interaction, f"請輸入 1 至 {self.pages} 的頁碼。")
            return
        await self.turn(interaction, int(value) - 1)

    async def enlarge(self, interaction, value):
        if not value.isdecimal() or int(value) not in self.viewable:
            await _notice(interaction, "請輸入目前清單中已完成的圖片編號。")
            return
        await self.go(interaction, original=int(value))

    async def manual(self, interaction, value):
        numbers = _numbers(value, self.location.state["total"])
        if not numbers or not numbers <= self.available:
            await _notice(interaction, "請只輸入可選取的圖片編號，例如 1,5,8,12-20。這次沒有加入圖片。")
            return
        await self.update(interaction, self.selected | numbers)

    async def refresh(self, interaction):
        await interaction.response.defer()
        state = await self.api.picker(self.location.run_id)
        await _show(self, interaction, _Grid(self.runtime, replace(self.location, state=state)),
                    deferred=True, refresh=True)

    async def update(self, interaction, numbers):
        maximum = self.location.state["max_images"]
        if len(numbers) > maximum and not numbers < self.selected:
            await _notice(interaction, f"一次最多選 {maximum} 張，請先存入草稿或減少選取。")
            return
        await interaction.response.defer()
        state = await self.api.set_picks(self.location.run_id, self.location.state["revision"], sorted(numbers))
        view = _Grid(self.runtime, replace(self.location, state=state))
        # A pending tile may have finished while the user was selecting another image.
        changed = set(self.viewable) ^ set(view.viewable)
        refresh = isinstance(self.media, list) and not changed.isdisjoint(self.media)
        await _show(self, interaction, view, deferred=True, refresh=refresh)

    async def destination(self, interaction):
        await interaction.response.defer()
        data = await self.api.picker(self.location.run_id)
        if data["revision"] != self.location.state["revision"] or not self.selected <= set(data["available"]):
            await _notice(interaction, "選圖或批次狀態有變動，請按「更新」後重新確認。")
            return
        await _show(self, interaction, _Destination(self.runtime, replace(self.location, state=data)), deferred=True)


class _Destination(_View):
    def __init__(self, runtime, location, page=0):
        super().__init__(runtime)
        self.location = location
        data = location.state
        self.content = f"**系列 #{location.run_id} · 選擇核准去向**　共 {len(data['selected'])} 張"
        choices = [("僅核准", "留在未分批圖片池"), ("建立新草稿", "輸入新批次名稱")]
        choices.extend((batch_name(b), f"草稿 #{b['id']} · 已有 {b['count']} 張") for b in data["drafts"])
        self.picker("選擇圖片池或草稿", choices, None, self.choose, page,
                    lambda i, n: _show(self, i, _Destination(runtime, location, n)))
        self.button("返回已選", lambda i: _show(self, i, _Grid(runtime, location)), row=2)

    async def choose(self, interaction, index):
        if index == 1:
            await interaction.response.send_modal(_Input(self, "新草稿名稱", self.name, limit=85))
            return
        batch = self.location.state["drafts"][index - 2] if index else None
        await _show(self, interaction, _Confirm(self.runtime, self.location, batch=batch))

    async def name(self, interaction, value):
        if not value:
            await _notice(interaction, "請輸入草稿名稱。")
            return
        await _show(self, interaction, _Confirm(self.runtime, self.location, name=value))


async def _write(view, interaction, request):
    """Never offer an implicit second write after an ambiguous response."""
    try:
        return await request
    except REQUEST_ERRORS as error:
        status = getattr(error, "status_code", None)
        if status and 400 <= status < 500 and status != 408:
            await _notice(interaction, _failure(error))
        else:
            view.stop()
            if view.runtime.allowed(interaction):
                await interaction.edit_original_response(
                    content="尚未確認操作結果，請先用 /publish 核對批次，再從 /series_history 繼續。",
                    view=None, allowed_mentions=NO_MENTIONS,
                )
        return None


class _Confirm(_View):
    def __init__(self, runtime, location, *, batch=None, name=None):
        super().__init__(runtime)
        self.location = location
        data = location.state
        self.target = {}
        selected = sorted(data["selected"])
        self.content = f"**系列 #{location.run_id} · 共 {len(selected)} 張**\n" + "、".join(map(str, selected))
        label, blocked = "僅核准", False
        if batch or name:
            if batch:
                self.target.update(batch_id=batch["id"], batch_version=batch["version"])
                title = f"草稿 #{batch['id']} · {_text(batch_name(batch))}"
            else:
                self.target.update(new_batch_name=name)
                title = f"新草稿 · {_text(name, 85)}"
            count = len(selected) + (batch["count"] if batch else 0)
            label = "核准並存入草稿"
            blocked = count > data["max_images"]
            self.content += f"\n{title}\n加入後共 {count} 張，發布範圍 {data['min_images']}～{data['max_images']} 張。"
            self.content += "\n超過上限，請減少選取或改選其他草稿。" if blocked else "\n存入草稿後可另行確認排程。"
        else:
            self.content += "\n保留在未分批圖片池。"
        self.button("更改去向", lambda i: _show(self, i, _Destination(runtime, location)))
        self.button(label, self.save, style=GREEN, disabled=blocked)

    async def save(self, interaction):
        await interaction.response.defer()
        loc = self.location
        result = await _write(self, interaction, self.api.save_picks(
            loc.run_id, loc.state["revision"], **self.target))
        if result:
            await _show(self, interaction, _Saved(self.runtime, loc.run_id, result), deferred=True)


class _Saved(_View):
    def __init__(self, runtime, run_id, result):
        super().__init__(runtime)
        self.run_id, self.result = run_id, result
        self.button("繼續挑選", self.more)
        self.content = f"系列 #{run_id} · 已核准 {result['count']} 張"
        batch = result["batch"]
        if not batch:
            self.content += "，已保留在未分批圖片池。"
            return
        tier, count = batch["tier"], batch["count"]
        self.content += f"\n草稿 #{batch['id']} · {_text(batch_name(batch))} · 共 {count} 張"
        self.content += f"\n會員等級　{_text(tier) if tier else '未設定'}"
        if count < result["min_images"]:
            self.content += f"\n還需 {result['min_images'] - count} 張才能排程。"
        elif count > result["max_images"] or not tier:
            self.content += "\n請先在工作台確認張數及會員等級。"
        else:
            self.content += "\n確認後才會加入發布佇列，依排程執行。"
            self.button("確認加入佇列", self.queue, style=GREEN)

    async def more(self, interaction):
        await interaction.response.defer()
        await open_picker(self, interaction, self.run_id)

    async def queue(self, interaction):
        await interaction.response.defer()
        batch_id = self.result["batch"]["id"]
        result = await _write(self, interaction, self.api.queue_picks(self.run_id, self.result["revision"], batch_id))
        if result and self.runtime.allowed(interaction):
            await interaction.edit_original_response(
                content=f"批次 #{batch_id} 已加入發布佇列，排在第 {result['position']} 位。",
                view=None, allowed_mentions=NO_MENTIONS,
            )
            self.stop()
