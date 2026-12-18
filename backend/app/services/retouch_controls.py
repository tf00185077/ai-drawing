"""The editor and renderer share these bounds, neutral values and choices."""

import math
import re

ASSET_KEYS = ("mask_id", "reference_id", "background_id", "lut_id")
_DEFAULTS = {}
_CONTROLS = []


def _add(key, label, value, kind="range", low=0, high=100, step=1, *, requires=None, options=None):
    spec = dict(group=_group, key=key, label=label, type=kind)
    if requires:
        spec["requires"] = requires
    if kind == "range":
        spec.update(min=low, max=high, step=step)
    if options:
        spec["options"] = [dict(value=k, label=v) for k, v in options.items()]
    _CONTROLS.append(spec)
    _DEFAULTS[key] = value


def _slider(key, label, default=0, low=0, high=100, step=1, *, requires=None):
    _add(key, label, default, "range", low, high, step, requires=requires)


def _select(key, label, choices, *, requires=None):
    _add(key, label, next(iter(choices)), "select", requires=requires, options=choices)


_group = "輸出尺寸"
_select("size_mode", "尺寸基準", {"long": "長邊", "short": "短邊", "scale": "倍率", "custom": "自訂"})
_add("long_edge", "長邊", 4096, "select", options={"0": "原尺寸", "2048": "2K", "4096": "4K", "8192": "8K"})
_slider("short_edge", "短邊（像素）", 2048, 1, 8192)
_select("scale", "倍率", {k: k + "×" for k in ("2", "1.5", "3", "4", "8")})
_slider("width", "寬度", 4096, 1, 8192)
_slider("height", "高度", 4096, 1, 8192)
_select("fit", "適應方式", {"fit": "等比例縮放", "crop": "置中裁切", "pad": "補邊"})
_select("resample", "縮放演算法", {"bicubic": "雙三次", "lanczos": "Lanczos"})

_group = "修復"
_slider("ai", "AI 動漫 4× 混合", 85, requires="ai")
_slider("smooth", "平滑邊緣")
_slider("deblock", "減輕壓縮方塊")
_slider("denoise", "中值降噪")
_slider("dering", "抑制振鈴")
_slider("deband", "減輕色帶")
_slider("defocus", "失焦修正")
_slider("motion", "動態模糊修正")
_slider("motion_angle", "動態方向（度）", 0, -90, 90)
_slider("repair", "偵測並修補孤立亮暗點")
_slider("adaptive", "自動調整明暗範圍")

_group = "線條與細節"
_slider("sharpen", "銳利度", 6)
_slider("radius", "銳化半徑", 2, 1, 8)
_slider("sigma", "銳化標準差", 0.65, 0.1, 3, 0.01)
_slider("threshold", "銳化門檻", 0, 0, 64)
_add("edges_only", "只銳化邊緣", False, "toggle")
_slider("halo", "限制光暈")
_slider("line_weight", "線條粗細", 0, -100)
_slider("detail", "局部對比", 0, -100)

_group = "色彩與明暗"
_slider("saturation", "彩度", 111, 0, 200)
_slider("brightness", "亮度", 100, 0, 200)
_slider("contrast", "對比", 100, 0, 200)
_slider("exposure", "曝光（EV）", 0.0, -3, 3, 0.1)
_slider("gamma", "伽瑪", 1.0, 0.2, 3, 0.01)
_slider("temperature", "色溫", 0, -100)
_slider("tint", "色調", 0, -100)
for key, label in (("red", "紅"), ("green", "綠"), ("blue", "藍")):
    _slider(key, label, 0, -100)
_slider("black", "黑點", 0, 0, 127)
_slider("white", "白點", 255, 128, 255)
_slider("shadows", "陰影", 0, -100)
_slider("highlights", "亮部", 0, -100)
_slider("midtones", "中間調", 0, -100)
_slider("hue", "選取色相（度）", 0, 0, 359)
_slider("hue_range", "色相範圍（度）", 30, 1, 180)
_slider("hue_shift", "色相偏移（度）", 0, -180, 180)
_slider("grayscale", "灰階")
_slider("reference_mix", "參考圖配色", 100)
_slider("protect_color", "保留原圖色彩")

_group = "打光"
_slider("gradient", "上暖下冷漸層", 0, -100)
_slider("light_x", "光源水平位置", 50)
_slider("light_y", "光源垂直位置", 25)
_slider("fill", "局部補光")
_slider("shadow", "局部陰影")
_slider("rim", "主體輪廓光", requires="segment")
_slider("backlight", "主體逆光", requires="segment")
_slider("relight", "深度重新打光", requires="depth")
_slider("light_angle", "光源方位（度）", -45, -180, 180)
_slider("light_elevation", "光源仰角（度）", 45, 0, 90)
_slider("estimate_light", "估算並抵銷原有光影", requires="depth")

_group = "光效與風格"
_slider("glow", "柔光暈染")
_slider("bloom", "高光泛光")
_slider("soft_light", "柔光")
_slider("soft_focus", "柔焦")
_slider("vignette", "暗角")
_slider("grain", "顆粒")
_slider("chromatic_shift", "色差（像素）", 0, -16, 16)
_slider("palette", "每色階數（0 關閉）", 0, 0, 32)
_select("look", "風格", {"none": "無", "cinematic": "電影", "sepia": "懷舊", "mono": "黑白", "vivid": "鮮豔"})
_slider("lut_mix", "LUT 強度", 100)
_slider("gradient_map", "漸層對映")
_add("gradient_low", "暗部色彩", "#162B4B", "color")
_add("gradient_high", "亮部色彩", "#FFE2BC", "color")
_slider("flare", "鏡頭光斑")
_slider("halftone", "網點")

_group = "選區與保護"
_add("mask_as_subject", "使用手修遮罩定義主體", False, "toggle")
_select("region", "自動選區", {"all": "全部", "subject": "主體", "background": "背景"}, requires="segment")
_add("color_mask", "依顏色選取", False, "toggle")
_add("mask_color", "選取顏色", "#FFFFFF", "color")
_slider("mask_tolerance", "色差容許度", 20, 1, 100)
_add("invert", "反轉選區", False, "toggle")
_slider("feather", "羽化（像素）", 0, 0, 36)
_slider("grow", "擴張或縮小（像素）", 0, -12, 12)
_add("protect_faces", "保護偵測到的動漫臉部", False, "toggle", requires="face")
_add("protect_portraits", "保護偵測到的正面人臉", False, "toggle", requires="portrait")

_group = "背景與透明度"
_slider("background_blur", "背景模糊", requires="segment")
_slider("background_desaturate", "背景去色", requires="segment")
_slider("background_darken", "背景壓暗", requires="segment")
_slider("depth_blur", "景深模糊", requires="depth")
_slider("focus_depth", "焦平面（遠至近）", 75)
_add("cutout", "主體去背", False, "toggle", requires="segment")
_add("flatten", "合成純色背景", False, "toggle")
_add("background_color", "底色與補邊顏色", "#FFFFFF", "color")

_group = "檔案"
_select("format", "格式", {"png": "PNG", "jpeg": "JPEG", "webp": "WebP"})
_slider("quality", "JPEG / WebP 品質", 95, 1, 100)


def controls() -> dict:
    return {"controls": _CONTROLS, "defaults": _DEFAULTS.copy()}


def normalize(settings: dict) -> dict:
    if not isinstance(settings, dict) or settings.keys() - _DEFAULTS.keys() - set(ASSET_KEYS):
        raise ValueError("Unknown retouch setting.")
    values = _DEFAULTS.copy()
    for spec in _CONTROLS:
        key = spec["key"]
        if key not in settings:
            continue
        value = settings[key]
        match spec["type"]:
            case "range":
                valid = (type(value) in (int, float) and spec["min"] <= value <= spec["max"]
                         and math.isclose(value / spec["step"], round(value / spec["step"])))
                if valid:
                    value = int(value) if spec["step"] == 1 else round(float(value), 2)
            case "select":
                valid = (type(value) in (str, int, float)
                         and str(value) in {option["value"] for option in spec["options"]})
                if valid:
                    value = int(value) if key == "long_edge" else str(value)
            case "toggle":
                valid = type(value) is bool
            case "color":
                valid = isinstance(value, str) and re.fullmatch("#[a-fA-F0-9]{6}", value)
                if valid:
                    value = value.upper()
        if not valid:
            raise ValueError(f"Invalid retouch setting: {key}.")
        values[key] = value
    for key in ASSET_KEYS:
        value = settings.get(key)
        if value is not None:
            if not isinstance(value, str) or not re.fullmatch("[a-f0-9]{64}", value):
                raise ValueError("Invalid retouch asset ID.")
            values[key] = value
    if values["mask_as_subject"] and not values.get("mask_id"):
        raise ValueError("Choose the foreground mask before rendering.")
    return values


def output_size(size: tuple[int, int], settings: dict) -> tuple[int, int]:
    s = normalize(settings)
    width, height = size
    match s["size_mode"]:
        case "long":
            factor = s["long_edge"] / max(size) if s["long_edge"] else 1
        case "short":
            factor = s["short_edge"] / min(size)
        case "scale":
            factor = float(s["scale"])
        case "custom":
            if s["fit"] != "fit":
                return s["width"], s["height"]
            factor = min(s["width"] / width, s["height"] / height)
    target = tuple(max(1, int(edge * factor + 0.5)) for edge in size)
    if max(target) > 12288 or math.prod(target) > 8192**2:
        raise ValueError("Choose a smaller output (up to 8192² pixels and 12288 per edge).")
    return target
