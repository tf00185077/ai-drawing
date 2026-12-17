"""Private mobile series picker, preview confirmation and per-owner history."""

import asyncio
from dataclasses import dataclass, replace
from io import BytesIO
from uuid import uuid4

import discord
import httpx

from .api_client import BackendError
from .maintenance import guarded


NO_MENTIONS = discord.AllowedMentions.none()
REQUEST_ERRORS = (BackendError, httpx.HTTPError, OSError)
PRIMARY = discord.ButtonStyle.primary
SECONDARY = discord.ButtonStyle.secondary
CHANNEL_ERROR = "僅限本人在指定的年齡限制頻道操作。"
MODES = {"plain": "僅角色", "random": "隨機組合", "c": "固定服裝", "a": "固定動作", "pairs": "動作 × 服裝"}
PAIRINGS = {"cross": "交叉組合", "distinct": "各自不重複"}
STATUSES = {
    "queued": "排隊中", "running": "生成中", "paused": "已暫停",
    "completed": "已完成", "partial": "有未完成項目",
}
ERRORS = {
    "series_forbidden": "系列授權尚未就緒，請核對 Bot 與後端設定。",
    "series_selection_changed": "原組合已有變更，請重新開啟 /series 預覽。",
    "series_not_found": "此頻道找不到該系列，請用 /series_history 重新選擇。",
    "recipe_inventory_unavailable": "暫時無法讀取模型，請確認 ComfyUI 已就緒。",
    "recipe_unshared": "此風格已取消分享，請重新開啟 /series。",
    "recipe_revision_conflict": "風格已變更，請重新開啟 /series。",
    "series_preview_stale": "配方或組合已變更，請重新預覽。",
    "series_catalog_required": "尚未匯入組合清單，請使用「僅角色」。",
    "series_request_conflict": "這次送出的識別碼已使用，請先查 /series_history。",
    "series_incomplete": "符合條件的組合不足，請重新抽選或減少組數。",
    "series_image_limit": "超過系列張數上限，請減少組數或每組張數。",
    "series_preset_stale": "方案已變更，請重新開啟 /series。",
    "series_picker_changed": "選圖進度已變更，請從 /series_history 重新開啟。若已確認存入，請查 /publish。",
    "series_picker_unavailable": "部分圖片已分批或無法使用。請更新選圖並移除這些圖片。",
    "series_picker_limit": "超過批次上限，請減少張數或改用新草稿。",
    "series_picker_draft_changed": "草稿或發布設定已變更，請用 /publish 核對後重新操作。",
    "series_original_unavailable": "原圖尚未完成或無法核對，請更新或到工作台檢查。",
    "image_file_missing": "草稿內的原圖遺失，請先在工作台核對。",
    "tier_not_set": "請先在工作台設定發布會員等級。",
    "batch_too_small": "張數不足，請先加入更多圖片。",
    "batch_too_large": "已超過目前的批次張數上限。",
}


def _label(text, limit=80):
    return " ".join(str(text).split())[:limit] or "—"


def _text(text, limit=80):
    return discord.utils.escape_markdown(discord.utils.escape_mentions(_label(text, limit)))


async def _notice(interaction, text):
    send = interaction.followup.send if interaction.response.is_done() else interaction.response.send_message
    await send(text, ephemeral=True, allowed_mentions=NO_MENTIONS)


def _failure(exc):
    return ERRORS.get(getattr(exc, "code", None), "暫時無法完成操作，請確認風格及方案仍可使用後再試。")


class _View(discord.ui.View):
    def __init__(self, runtime, *, timeout=600):
        super().__init__(timeout=timeout)
        self.runtime = runtime
        self.api = runtime.api
        self.admission = runtime.admission
        self.lock = asyncio.Lock()

    @guarded("callback", operations=("series", "delivery"))
    async def handle(self, interaction, handler):
        if not self.runtime.allowed(interaction):
            await _notice(interaction, CHANNEL_ERROR)
            return
        if self.lock.locked() or self.is_finished():
            await _notice(interaction, "操作處理中或畫面已更新，請使用最新的按鈕。")
            return
        async with self.lock:
            try:
                await handler(interaction)
            except REQUEST_ERRORS as exc:
                await _notice(interaction, _failure(exc))

    def action(self, item, handler):
        async def callback(interaction):
            if not item.disabled:
                await self.handle(interaction, handler)

        item.callback = callback
        self.add_item(item)

    def button(self, label, handler, *, row=0, style=SECONDARY, disabled=False):
        self.action(discord.ui.Button(label=label, style=style, disabled=disabled, row=row), handler)

    def picker(self, prompt, choices, selected, choose, page, turn, *, page_row=1):
        # Use short opaque values even for long catalog labels and recipe IDs.
        pages = (len(choices) + 24) // 25
        start = page * 25
        options = [
            discord.SelectOption(label=_label(label, 100), description=_label(hint, 100),
                                 value=str(i), default=i == selected)
            for i, (label, hint) in enumerate(choices[start:start + 25], start)
        ]
        select = discord.ui.Select(placeholder=prompt, options=options, row=0)

        async def picked(interaction):
            index = int(select.values[0])
            if start <= index < start + len(options):
                await choose(interaction, index)

        self.action(select, picked)
        if pages > 1:
            self.button("上一頁", lambda i: turn(i, page - 1), row=page_row, disabled=not page)
            self.button(f"{page + 1} / {pages}", None, row=page_row, disabled=True)
            self.button("下一頁", lambda i: turn(i, page + 1), row=page_row, disabled=page + 1 == pages)

    async def change(self, interaction, view, *, deferred=False):
        if not self.runtime.allowed(interaction):
            return
        edit = interaction.edit_original_response if deferred else interaction.response.edit_message
        await edit(content=view.content, view=view, allowed_mentions=NO_MENTIONS)
        self.stop()

    async def cancel(self, interaction):
        await interaction.response.edit_message(content="已取消，沒有送出圖片。", view=None)
        self.stop()


class _Input(discord.ui.Modal):
    def __init__(self, parent, submit, *, max_count=None, default=None, caption="自訂張數"):
        label = f"{caption}（1–{max_count}）" if max_count else "角色提示詞"
        super().__init__(title=label, timeout=300)
        self.parent = parent
        self.submit = submit
        self.value = discord.ui.TextInput(
            label=label, max_length=len(str(max_count)) if max_count else 4000, default=default,
            style=discord.TextStyle.short if max_count else discord.TextStyle.paragraph,
        )
        self.add_item(self.value)

    async def on_submit(self, interaction):
        await self.parent.handle(interaction, self._submit)

    async def _submit(self, interaction):
        value = self.value.value
        if not value.strip():
            await _notice(interaction, "請填寫內容。")
            return
        await self.submit(interaction, value)


def _amount(data):
    spec = data["selection"] or {}
    groups = spec.get("count", 1)
    each = data["images_per_group"]
    amount = f"{groups} 組 × 每組 {each} 張，共 {groups * each} 張"
    if spec.get("action_mode") == spec.get("outfit_mode") == "vary" and _can_draw_again(data):
        pairing = PAIRINGS[spec.get("pairing") or "distinct"]
        return f"{pairing} · {amount}"
    return amount


@dataclass(frozen=True)
class _Choice:
    style: dict
    mode: str = "plain"
    count: int = 4
    axis: str = ""
    preset: dict | None = None
    draft: str | None = None
    pairing: str = "cross"
    actions: tuple[str, ...] = ()
    outfits: tuple[str, ...] = ()
    per_group: int = 1

    def pairs(self):
        return dict(count=self.count, action_mode="vary", outfit_mode="vary", pairing=self.pairing,
                    actions=list(self.actions), outfits=list(self.outfits))

    def settings(self):
        data = dict(selection=None, images_per_group=self.per_group)
        if self.preset:
            p = self.preset
            data.update(preset_id=p["id"], preset_revision=p["revision"], selection=p["selection"])
        elif self.mode == "plain":
            data.update(images_per_group=self.count)
        elif self.mode == "pairs":
            data.update(selection=self.pairs())
        else:
            selection = dict(count=self.count, action_mode="open", outfit_mode="open")
            if self.mode == "a":
                selection.update(action_mode="fixed", outfit_mode="vary", actions=[self.axis])
            elif self.mode == "c":
                selection.update(action_mode="vary", outfit_mode="fixed", outfits=[self.axis])
            data.update(selection=selection)
        return data

    def request(self, subject):
        return dict(recipe_id=self.style["id"], expected_revision=self.style["revision"],
                    subject=subject, **self.settings())


def _restore(options):
    styles = {item["id"]: item for item in options["styles"]}
    last = options.get("last_input") or {}
    style = styles.get(last.get("recipe_id"), options["styles"][0])
    if last.get("preset_id"):
        preset = next((p for p in options["presets"] if p["id"] == last["preset_id"]), None)
        if preset:
            return _Choice(styles[preset["recipe_id"]], preset=preset, per_group=preset["images_per_group"])
        return _Choice(style)
    spec = last.get("selection")
    if not spec:
        return _Choice(style, count=last.get("images_per_group", 4))
    each = last.get("images_per_group", 1) if options.get("supports_group_counts") else 1
    if spec.get("pairing"):
        actions, outfits = tuple(spec.get("actions", [])), tuple(spec.get("outfits", []))
        if (not options.get("supports_cross_pairs") or not set(actions).issubset(options["labels"]["a"])
                or not set(outfits).issubset(options["labels"]["c"])):
            return _Choice(style)
        return _Choice(style, mode="pairs", count=spec["count"], pairing=spec["pairing"],
                       actions=actions, outfits=outfits, per_group=each)
    for key, labels in (("a", "actions"), ("c", "outfits")):
        if spec.get(labels):
            if spec[labels][0] not in options["labels"][key]:
                return _Choice(style)
            return _Choice(style, key, spec["count"], spec[labels][0], per_group=each)
    return _Choice(style, "random", spec["count"], per_group=each)


class _Quick(_View):
    def __init__(self, runtime, options, choice):
        super().__init__(runtime)
        self.options, self.choice = options, choice
        # Older backends accepted only 25 and did not advertise a limit.
        self.max_images = options.get("max_series_images", 25)
        self.can_repeat = options.get("supports_group_counts") and (choice.preset is not None or choice.mode != "plain")
        self.capacity = self.max_images // choice.per_group

    def custom_button(self, label, caption, field, row):
        async def custom(interaction, value):
            if not value.isdecimal() or not 1 <= int(value) <= self.max_images:
                await _notice(interaction, f"請輸入 1 至 {self.max_images} 的整數。")
                return
            await self.update(interaction, **{field: int(value)})

        self.button(label, lambda i: i.response.send_modal(
            _Input(self, custom, max_count=self.max_images, caption=caption)), row=row)

    def input_buttons(self, *, pairs=False):
        settings = self.choice.settings()
        groups = (settings["selection"] or {}).get("count", 1)
        if not self.choice.preset:
            if self.choice.mode == "plain":
                self.custom_button("自訂", "自訂張數", "count", 2)
            else:
                self.custom_button("自訂組數", "組合數量", "count", 3 if pairs else 2)
        if self.can_repeat:
            if not pairs:
                for n in (1, 2, 4, 8):
                    self.button(f"每組 {n} 張", lambda i, each=n: self.update(i, per_group=each), row=3,
                                style=PRIMARY if self.choice.per_group == n else SECONDARY)
            self.custom_button("自訂每組", "每組張數", "per_group", 3)

        overflow = groups * settings["images_per_group"] > self.max_images
        if overflow:
            hint = f"目前 {groups} 組，每組最多 {self.max_images // groups} 張"
            if not self.choice.preset:
                hint += f"。若維持每組張數，最多可選 {self.capacity} 組"
            self.content += f"\n超過 {self.max_images} 張上限，{hint}。"
        self.button("輸入角色提示詞", lambda i: i.response.send_modal(_Input(self, self.subject, default=self.choice.draft)),
                    row=4, style=discord.ButtonStyle.success, disabled=overflow)

    async def subject(self, interaction, value):
        await interaction.response.defer()
        preview = await self.api.preview(self.choice.request(value))
        await self.change(interaction, _Preview(self.runtime, preview, self), deferred=True)


class _Builder(_Quick):
    def __init__(self, runtime, options, choice, page=None):
        super().__init__(runtime, options, choice)
        styles, presets = options["styles"], options["presets"]
        choices = [(f"風格 · {s['title']}", s["id"]) for s in styles]
        choices.extend((f"方案 · {p['name']}", f"{_amount(p)} · {p['recipe_id']}") for p in presets)
        selected = (len(styles) + presets.index(choice.preset) if choice.preset else styles.index(choice.style))
        self.picker("選擇共用風格或方案", choices, selected, self.pick,
                    selected // 25 if page is None else page, self.turn, page_row=4)
        self.content = f"**建立系列**　{_text(choice.style['title'])} · 每張隨機 Seed\n"
        if choice.preset:
            self.content += f"方案　{_text(choice.preset['name'])} · {_amount(choice.settings())}"
            self.button("改用快速設定", lambda i: self.update(i, preset=None, per_group=1), row=2)
            saved = choice.preset["images_per_group"]
            if choice.per_group != saved:
                self.content += f"\n僅本次調整，原方案為每組 {saved} 張。"
                self.button("恢復方案張數", lambda i: self.update(i, per_group=saved), row=2)
        else:
            axis = f" · {_text(choice.axis)}" if choice.axis else ""
            if choice.mode == "pairs":
                axis = " · 按「動作 × 服裝」調整配對"
            amount = f"{choice.count} 張" if choice.mode == "plain" else _amount(choice.settings())
            self.content += f"{MODES[choice.mode]}{axis} · {amount}"
            for mode, label in MODES.items():
                if mode == "pairs" and not options.get("supports_cross_pairs"):
                    continue
                self.button(label, lambda i, key=mode: self.mode(i, key), row=1,
                            style=PRIMARY if choice.mode == mode else SECONDARY)
            unit = "張" if choice.mode == "plain" else "組"
            for n in (1, 4, 8, 12):
                self.button(f"{n} {unit}", lambda i, count=n: self.update(i, count=count),
                            row=2, style=PRIMARY if choice.count == n else SECONDARY)
        self.input_buttons()
        self.button("取消", self.cancel, row=4)

    async def turn(self, interaction, page):
        await self.change(interaction, _Builder(self.runtime, self.options, self.choice, page))

    async def update(self, interaction, **values):
        await self.change(interaction, _Builder(self.runtime, self.options, replace(self.choice, **values)))

    async def pick(self, interaction, index):
        styles = self.options["styles"]
        if index < len(styles):
            await self.update(interaction, style=styles[index], preset=None,
                              per_group=1 if self.choice.preset else self.choice.per_group)
        else:
            preset = self.options["presets"][index - len(styles)]
            style = next(s for s in styles if s["id"] == preset["recipe_id"])
            await self.update(interaction, style=style, preset=preset, per_group=preset["images_per_group"])

    async def mode(self, interaction, mode):
        if mode == "pairs":
            labels = self.options["labels"]
            if not labels["a"] or not labels["c"]:
                await _notice(interaction, "請先到工作台建立動作和服裝組合。")
                return
            await _Pairs.open(self, interaction, self.options, replace(self.choice, mode=mode, axis=""))
            return
        if mode not in ("a", "c"):
            await self.update(interaction, mode=mode, axis="")
            return
        labels = self.options["labels"][mode]
        if not labels:
            await _notice(interaction, "尚無可選標籤，請先到工作台建立組合。")
            return
        await self.change(interaction, self.axis_picker(mode, labels, 0))

    def axis_picker(self, mode, labels, page):
        picker = _View(self.runtime)
        picker.content = f"**{MODES[mode]}**　選擇一項，另一項每組不同。"
        picker.picker(MODES[mode], [(value, f"#{i + 1}") for i, value in enumerate(labels)], None,
                      lambda i, n: picker.change(i, _Builder(
                          self.runtime, self.options, replace(self.choice, mode=mode, axis=labels[n]))),
                      page, lambda i, n: picker.change(i, self.axis_picker(mode, labels, n)))
        picker.button("返回", lambda i: picker.change(i, _Builder(self.runtime, self.options, self.choice)), row=2)
        return picker


class _Pairs(_Quick):
    """Each multi-select replaces only the visible page of its axis."""

    @classmethod
    async def open(cls, previous, interaction, options, choice, pages=(0, 0)):
        await interaction.response.defer()
        counts = None
        if choice.pairing == "cross":
            counts = await previous.api.pairs({**choice.pairs(), "count": 1})
        view = cls(previous.runtime, options, choice, pages, counts)
        await previous.change(interaction, view, deferred=True)

    def __init__(self, runtime, options, choice, pages, counts):
        super().__init__(runtime, options, choice)
        self.pages = pages
        self.content = f"**動作 × 服裝**　{_text(choice.style['title'])} · 每張隨機 Seed\n"
        sizes = [self.axis(0, "動作", "a", "actions"), self.axis(1, "服裝", "c", "outfits")]
        self.content += f"動作 {sizes[0]} 種 · 服裝 {sizes[1]} 種 · 未勾選時使用全部\n"
        for mode, label in PAIRINGS.items():
            self.button(label, lambda i, key=mode: self.update(i, pairing=key), row=3,
                        style=PRIMARY if choice.pairing == mode else SECONDARY)
        if counts is not None:
            available = counts["available"]
            target = min(available, self.capacity)
            self.content += f"可用配對 {available} / {counts['possible']} 組 · 同一配對只抽一次"
            self.button("全部選取" if available <= self.capacity else f"抽選 {target} 組",
                        lambda i: self.update(i, count=target), row=3, disabled=not target)
        else:
            self.content += f"動作與服裝各自不重複，最多 {min(min(sizes), self.capacity)} 組，依實際配對為準"
        self.content += f"\n{_amount(choice.settings())}"
        self.input_buttons(pairs=True)
        self.button("清空限制", lambda i: self.update(i, actions=(), outfits=()), row=4)
        self.button("返回", lambda i: self.change(i, _Builder(runtime, options, choice)), row=4)
        self.button("取消", self.cancel, row=4)

    def axis(self, row, title, key, field):
        labels = self.options["labels"][key]
        selected = set(getattr(self.choice, field))
        page = self.pages[row]
        pages = (len(labels) + 24) // 25
        start = page * 25
        visible = labels[start:start + 25]
        menu = discord.ui.Select(
            placeholder=f"{title}（可多選） · {page + 1}/{pages}", min_values=0, max_values=len(visible), row=row,
            options=[discord.SelectOption(label=_label(label, 100), value=str(n), default=label in selected)
                     for n, label in enumerate(visible, start)],
        )

        async def pick(interaction):
            values = set(menu.values)
            keep = selected.difference(visible)
            keep.update(label for n, label in enumerate(visible, start) if str(n) in values)
            if len(keep) > 512:
                await _notice(interaction, f"每項最多勾選 512 種{title}，清空限制可使用全部。")
                return
            await self.update(interaction, **{field: tuple(label for label in labels if label in keep)})

        self.action(menu, pick)
        if pages > 1:
            for delta, suffix in ((-1, "上頁"), (1, "下頁")):
                next_pages = list(self.pages)
                next_pages[row] += delta
                self.button(title + suffix, lambda i, p=next_pages: self.open(self, i, self.options, self.choice, p),
                            row=2, disabled=not 0 <= next_pages[row] < pages)
        return len(selected) or len(labels)

    async def update(self, interaction, **values):
        await self.open(self, interaction, self.options, replace(self.choice, **values), self.pages)


def _can_draw_again(data):
    spec = data["selection"]
    return bool(spec and not spec.get("entry_ids") and spec.get("row_start") is None)


def _summary(data):
    if data.get("preset_id"):
        return f"方案 #{data['preset_id']}"
    spec = data["selection"]
    if not spec:
        return MODES["plain"]
    if spec.get("pairing"):
        return MODES["pairs"]
    if spec.get("actions"):
        return f"固定動作 · {_text(spec['actions'][0])}"
    if spec.get("outfits"):
        return f"固定服裝 · {_text(spec['outfits'][0])}"
    return MODES["random"]


class _Preview(_View):
    def __init__(self, runtime, preview, builder=None, retry_key=None):
        super().__init__(runtime)
        self.preview, self.builder = preview, builder
        self.key = retry_key or uuid4().hex
        if retry_key:
            self.content = "送出結果尚未確認。請先查 /series_history，或重試同一請求，不會建立重複系列。"
            self.button("重試上次送出", self.start, style=PRIMARY)
            self.button("查詢紀錄", lambda i: open_history(i, self.runtime))
            return
        data, sampling = preview["input"], preview["sampling"]
        expected = (data["selection"] or {}).get("count", 1)
        ready = not preview["issues"] and len(preview["items"]) == expected
        self.content = (
            f"**系列預覽**　{_text(data['recipe_id'])} · v{preview['revision']}\n"
            f"{_summary(data)} · {_amount(data)}\n"
            f"角色　{_text(data['subject'], 150)}\n"
            f"{sampling['width']} × {sampling['height']} · 每張隨機 Seed\n"
        )
        if not ready and (data["selection"] or {}).get("pairing") == "cross":
            hint = "請在工作台調整方案的組合數或篩選條件。" if data.get("preset_id") else "請減少組合數或放寬條件。"
            self.content += f"可用配對 {len(preview['items'])} / {expected} 組。{hint}"
        elif not ready:
            self.content += f"只選到 {len(preview['items'])} / {expected} 組。請重抽或調整設定。"
        elif data["selection"]:
            entries = [f"{_text(row['a'], 16)}／{_text(row['c'], 16)}" for row in preview["items"][:3]]
            self.content += "、".join(entries) + (" …" if expected > 3 else "")
        self.content += "\n能查看頻道的人都能看到進度和原圖。原圖可能含有提示詞等生成資訊。"
        self.button("開始生成", self.start, style=discord.ButtonStyle.success, disabled=not ready)
        if _can_draw_again(data):
            self.button("重新抽選", self.redraw)
        self.button("查看詳細提示詞", self.details, row=1)
        if builder:
            self.button("調整設定", self.back, row=1)
        self.button("取消", self.cancel, row=1)

    async def back(self, interaction):
        choice = replace(self.builder.choice, draft=self.preview["input"]["subject"])
        if isinstance(self.builder, _Pairs):
            await _Pairs.open(self, interaction, self.builder.options, choice, self.builder.pages)
            return
        await self.change(interaction, _Builder(self.runtime, self.builder.options, choice))

    async def redraw(self, interaction):
        await interaction.response.defer()
        data = self.preview["input"].copy()
        data.pop("reuse_run_id", None)
        preview = await self.api.preview(data)
        await self.change(interaction, _Preview(self.runtime, preview, self.builder), deferred=True)

    async def details(self, interaction):
        rows = [f"第 {index} 組\n{row['positive_prompt']}" for index, row in enumerate(self.preview["items"], 1)]
        rows.append(f"共用負向提示詞\n{self.preview['negative_prompt']}")
        text = "\n\n".join(rows)
        if len(text) < 1700 and "```" not in text:
            await _notice(interaction, f"```\n{text}\n```")
        else:
            await interaction.response.send_message(
                "完整提示詞", file=discord.File(BytesIO(text.encode()), "prompts.txt"),
                ephemeral=True, allowed_mentions=NO_MENTIONS,
            )

    async def start(self, interaction):
        await interaction.response.defer()
        try:
            run = await self.api.start(self.key, self.preview)
        except REQUEST_ERRORS as exc:
            code = getattr(exc, "status_code", None)
            if code and 400 <= code < 500 and code != 408:
                await interaction.edit_original_response(
                    content=f"{_failure(exc)} 請用 /series 重新設定。", view=None, allowed_mentions=NO_MENTIONS)
                self.stop()
            else:
                await self.change(interaction, _Preview(self.runtime, self.preview, retry_key=self.key), deferred=True)
            return
        self.stop()
        await interaction.edit_original_response(
            content=f"已建立系列 **#{run['id']}**，共 {run['total']} 張。完成後會自動回圖，可用 /series_history 查詢。",
            view=None, allowed_mentions=NO_MENTIONS,
        )


def result_view(runtime, run):
    """Buttons can be posted on the channel. Their previews always open privately."""
    view = _View(runtime, timeout=3600)
    run_id = run["id"]

    async def repeat(interaction, *, subject=None, redraw=False):
        await interaction.response.defer(ephemeral=True, thinking=True)
        previous = await view.api.run(run_id)
        data = previous["input"].copy()
        if redraw:
            if not _can_draw_again(data):
                await interaction.edit_original_response(
                    content="此系列沒有自動抽選設定。請選「同組合再生成」或使用 /series。")
                return
            data.pop("reuse_run_id", None)
        else:
            data["reuse_run_id"] = run_id
        if subject is not None:
            data["subject"] = subject
        preview = _Preview(runtime, await view.api.preview(data))
        if runtime.allowed(interaction):
            await interaction.edit_original_response(content=preview.content, view=preview, allowed_mentions=NO_MENTIONS)

    if run["outstanding"]:
        view.button("查看已完成圖片", lambda i: runtime.images(i, run_id, originals=False), disabled=not run["completed"])
    else:
        view.button("同組合再生成", repeat, style=PRIMARY)
        if run.get("input") and _can_draw_again(run["input"]):
            view.button("重新抽選生成", lambda i: repeat(i, redraw=True))
        view.button("更換角色", lambda i: i.response.send_modal(
            _Input(view, lambda modal, value: repeat(modal, subject=value))))
        view.button("取得原圖", lambda i: runtime.images(i, run_id, originals=True), row=1,
                    disabled=not run["completed"])
    return view


def _progress(run):
    status = STATUSES.get(run["status"], "待確認")
    return f"#{run['id']} · {status} · 完成 {run['completed']} / {run['total']} 張"


class _History(_View):
    def __init__(self, runtime, runs, offset):
        super().__init__(runtime)
        self.content = f"**我的系列紀錄**　第 {offset // 10 + 1} 頁"
        if runs:
            choices = []
            for run in runs:
                source = "網頁" if run.get("origin") == "workbench" else "Discord"
                choices.append((_progress(run), f"{source} · {_label(run['recipe_id'], 28)} · {run['subject']}"))
            self.picker("查看系列", choices, None, lambda i, n: self.detail(i, runs[n]), 0, None)
        else:
            self.content += "\n沒有更早的系列。" if offset else "\n目前沒有紀錄，請使用 /series 建立系列。"
        if offset:
            self.button("上一頁", lambda i: self.page(i, offset - 10), row=1)
        self.button("更新紀錄", lambda i: self.page(i, offset), row=1)
        if len(runs) == 10:
            self.button("下一頁", lambda i: self.page(i, offset + 10), row=1)

    async def page(self, interaction, offset):
        await interaction.response.defer()
        await self.change(interaction, _History(self.runtime, await self.api.history(offset), offset), deferred=True)

    async def detail(self, interaction, record):
        await interaction.response.defer(ephemeral=True, thinking=True)
        run_id = record["id"]
        # Before private picking was supported, history contained only Discord deliveries.
        run = await (self.api.summary(run_id) if "origin" in record else self.api.run(run_id))
        if not self.runtime.allowed(interaction):
            return
        if run.get("origin") == "workbench":
            view = _View(self.runtime)
            description = "網頁系列"
        else:
            view = result_view(self.runtime, run)
            description = f"{_summary(run['input'])} · {_amount(run['input'])}"
        if "origin" in run:
            # Only this private history response can become a picker, never an automatic channel post.
            async def pick_images(i):
                from .series_picker import open_picker

                await i.response.defer()
                await open_picker(view, i, run_id)

            view.button("選圖發布", pick_images, row=1, style=discord.ButtonStyle.success,
                        disabled=not run["completed"])
        content = (
            f"**{_progress(run)}**\n{_text(run['recipe_id'])} · {description}\n"
            f"角色　{_text(run['subject'], 150)}\n"
            f"剩餘 {run['outstanding']} 張 · 失敗 {run['failed']} 張 · 待確認 {run['needs_review']} 張"
        )
        await interaction.edit_original_response(
            content=content, view=view, allowed_mentions=NO_MENTIONS,
        )


async def open_series(interaction, runtime):
    await interaction.response.defer(ephemeral=True, thinking=True)
    try:
        options = await runtime.api.options()
    except REQUEST_ERRORS as exc:
        await interaction.edit_original_response(content=_failure(exc))
        return
    if not runtime.allowed(interaction):
        return
    if not options["styles"]:
        await interaction.edit_original_response(content="請先到工作台分享一個可用的圖片風格，再重新開啟 /series。")
        return
    view = _Builder(runtime, options, _restore(options))
    await interaction.edit_original_response(content=view.content, view=view, allowed_mentions=NO_MENTIONS)


async def open_history(interaction, runtime):
    await interaction.response.defer(ephemeral=True, thinking=True)
    try:
        view = _History(runtime, await runtime.api.history(), 0)
    except REQUEST_ERRORS as exc:
        await interaction.edit_original_response(content=_failure(exc))
        return
    if runtime.allowed(interaction):
        await interaction.edit_original_response(content=view.content, view=view, allowed_mentions=NO_MENTIONS)
