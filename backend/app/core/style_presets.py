"""Parse, summarize and compose the style data stored by migrated recipes."""


from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping


class ProfileNotFoundError(KeyError):
    """preset 存在但找不到指定 profile。"""

    def __init__(self, preset_id: str, profile: str, available: list[str]) -> None:
        self.preset_id = preset_id
        self.profile = profile
        self.available = available
        super().__init__(profile)


_ID_SLUG = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")


def is_valid_preset_id(preset_id: str) -> bool:
    """preset id 須為簡單 slug（英數開頭，僅含英數／底線／連字號，無路徑分隔或空白）。"""
    return bool(preset_id) and bool(_ID_SLUG.match(preset_id))


@dataclass(frozen=True)
class StyleProfile:
    """preset 下的具名 profile，可調整 prompt 與覆寫部分生成參數。"""

    name: str
    prompt_prefix: str = ""
    prompt_suffix: str = ""
    negative_prompt: str = ""
    params: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class StylePreset:
    """單一創作者 / 風格食譜。"""

    id: str
    name: str
    chinese_name: str | None = None
    note_path: str | None = None
    template: str | None = None
    checkpoint: str | None = None
    lora: str | None = None
    lora_strength: float | None = None
    loras: tuple[Mapping[str, Any], ...] = ()  # 多 lora：[{name, strength_model, strength_clip?}]，優先於單一 lora
    diffusion_model: str | None = None
    text_encoder: str | None = None
    vae: str | None = None
    base_prompt: str = ""
    negative_prompt: str = ""
    default_params: Mapping[str, Any] = field(default_factory=dict)
    profiles: Mapping[str, StyleProfile] = field(default_factory=dict)

    @property
    def profile_names(self) -> list[str]:
        return list(self.profiles.keys())


@dataclass(frozen=True)
class ComposeResult:
    """compose 結果：可直接交給 generate_image 的 generation payload。"""

    preset_id: str
    profile: str | None
    generation: dict[str, Any]


def join_prompt_parts(*parts: str) -> str:
    """以逗號合併非空 prompt 片段，已 strip 兩端空白；空白片段略過。"""
    cleaned = [p.strip() for p in parts if p and p.strip()]
    return ", ".join(cleaned)


def compose_prompt(
    base_prompt: str,
    prompt_prefix: str,
    content_prompt: str,
    prompt_suffix: str,
) -> str:
    """
    依固定順序組裝最終 prompt（見 design.md Decision 4）：
    1. preset base_prompt
    2. profile prompt_prefix
    3. user content_prompt
    4. profile prompt_suffix
    """
    return join_prompt_parts(base_prompt, prompt_prefix, content_prompt, prompt_suffix)


def merge_negative_prompt(preset_negative: str, profile_negative: str) -> str:
    """合併 preset 與 profile 層級的負面 prompt。"""
    return join_prompt_parts(preset_negative, profile_negative)


# --- 解析 -----------------------------------------------------------------


def _parse_profile(name: str, raw: Mapping[str, Any]) -> StyleProfile:
    return StyleProfile(
        name=name,
        prompt_prefix=raw.get("prompt_prefix", "") or "",
        prompt_suffix=raw.get("prompt_suffix", "") or "",
        negative_prompt=raw.get("negative_prompt", "") or "",
        params=dict(raw.get("params") or {}),
    )


def _parse_preset(raw: Mapping[str, Any]) -> StylePreset:
    if "id" not in raw or "name" not in raw:
        raise ValueError("style preset 需要 id 與 name 欄位")
    profiles = {
        pname: _parse_profile(pname, praw or {})
        for pname, praw in (raw.get("profiles") or {}).items()
    }
    return StylePreset(
        id=str(raw["id"]),
        name=str(raw["name"]),
        chinese_name=raw.get("chinese_name"),
        note_path=raw.get("note_path"),
        template=raw.get("template"),
        checkpoint=raw.get("checkpoint"),
        lora=raw.get("lora"),
        lora_strength=raw.get("lora_strength"),
        loras=tuple(dict(x) for x in (raw.get("loras") or [])),
        diffusion_model=raw.get("diffusion_model"),
        text_encoder=raw.get("text_encoder"),
        vae=raw.get("vae"),
        base_prompt=raw.get("base_prompt", "") or "",
        negative_prompt=raw.get("negative_prompt", "") or "",
        default_params=dict(raw.get("default_params") or {}),
        profiles=profiles,
    )


def build_summary(preset: StylePreset) -> dict[str, Any]:
    """由完整 preset 產生輕量索引條目（list 用，不含 prompt/params/profile 內文）。"""
    return {
        "id": preset.id,
        "name": preset.name,
        "chinese_name": preset.chinese_name,
        "profiles": preset.profile_names,
        "note_path": preset.note_path,
        "template": preset.template,
        "checkpoint": preset.checkpoint,
        "lora": preset.lora,
        "loras": [dict(x) for x in preset.loras],
        "diffusion_model": preset.diffusion_model,
    }


def compose_preset(
    preset: StylePreset,
    content_prompt: str,
    profile: str | None = None,
    overrides: Mapping[str, Any] | None = None,
) -> ComposeResult:
    """把 preset + content_prompt 組成 generate_image 相容的 generation payload（純函式）。"""
    selected_profile: StyleProfile | None = None
    if profile is not None:
        selected_profile = preset.profiles.get(profile)
        if selected_profile is None:
            raise ProfileNotFoundError(preset.id, profile, preset.profile_names)

    prompt_prefix = selected_profile.prompt_prefix if selected_profile else ""
    prompt_suffix = selected_profile.prompt_suffix if selected_profile else ""
    profile_negative = selected_profile.negative_prompt if selected_profile else ""

    final_prompt = compose_prompt(
        preset.base_prompt, prompt_prefix, content_prompt, prompt_suffix
    )
    final_negative = merge_negative_prompt(preset.negative_prompt, profile_negative)

    generation: dict[str, Any] = {}
    if preset.template:
        generation["template"] = preset.template
    if preset.checkpoint:
        generation["checkpoint"] = preset.checkpoint
    # 多 lora 優先：有 loras 就帶清單，否則退回單一 lora（維持相容）
    if preset.loras:
        generation["loras"] = [dict(x) for x in preset.loras]
    elif preset.lora:
        generation["lora"] = preset.lora
        if preset.lora_strength is not None:
            generation["lora_strength"] = preset.lora_strength
    if preset.diffusion_model:
        generation["diffusion_model"] = preset.diffusion_model
    if preset.text_encoder:
        generation["text_encoder"] = preset.text_encoder
    if preset.vae:
        generation["vae"] = preset.vae

    generation["prompt"] = final_prompt
    if final_negative:
        generation["negative_prompt"] = final_negative

    merged_params: dict[str, Any] = dict(preset.default_params)
    if selected_profile:
        merged_params.update(selected_profile.params)
    generation.update(merged_params)

    if overrides:
        for key, value in overrides.items():
            if value is not None:
                generation[key] = value

    return ComposeResult(preset_id=preset.id, profile=profile, generation=generation)


DEFAULT_AGENT_DIR = (
    Path(__file__).resolve().parent.parent.parent.parent / "style_presets" / "agent"
)
