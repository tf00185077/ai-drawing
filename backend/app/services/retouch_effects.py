"""Bounded, overlapping full-width strips. RGB floats are in display range 0…255."""

import math

import cv2
import numpy as np
from PIL import Image, ImageColor


def _rgb(value):
    return np.asarray(ImageColor.getrgb(value), dtype=np.float32)


def _luma(rgb):
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)[..., None]


def _bytes(values):
    return np.rint(values).clip(0, 255).astype(np.uint8)


def _mix(image, other, amount):
    return image + (other - image) * amount


def _blur(image, radius):
    # Three box passes approximate a wide Gaussian with constant work per pixel.
    kernel = (2 * radius + 1,) * 2
    for _ in range(3):
        image = cv2.blur(image, kernel)
    return image


def _sample(image):
    scale = min(1, 384 / max(image.size))
    size = tuple(max(1, int(n * scale)) for n in image.size)
    return np.asarray(image.resize(size).convert("RGB"), dtype=np.float32)


def reference_match(original, reference):
    a, b = _sample(original), _sample(reference)
    gain = (b.std((0, 1)) / np.maximum(1, a.std((0, 1)))).clip(.5, 2)
    return gain, b.mean((0, 1)) - gain * a.mean((0, 1))


def _restore(image, s, noise):
    if s["repair"] or s["denoise"]:
        median = cv2.medianBlur(image, 3)
        if s["repair"]:
            outliers = (np.abs(_luma(image - median)) > 45)
            image = _mix(image, median, outliers.astype(np.float32) * (s["repair"] / 100))
        if s["denoise"]:
            image = _mix(image, median, s["denoise"] / 100)
    if s["smooth"]:
        image = _mix(image, cv2.GaussianBlur(image, (5, 5), 1.1), s["smooth"] / 100)
    if s["dering"]:
        # Limit overshoots using the envelope of a lightly smoothed signal.
        low = cv2.GaussianBlur(image, (3, 3), .75)
        limited = image.clip(cv2.erode(low, None) - 2, cv2.dilate(low, None) + 2)
        image = _mix(image, limited, s["dering"] / 100)
    if s["deblock"] or s["deband"]:
        y = _luma(image)[:, :, 0]
        local_range = (cv2.dilate(y, None) - cv2.erode(y, None))[..., None]
        if s["deblock"]:
            weight = (1 - local_range / 38).clip(0, 1)
            image = _mix(image, cv2.GaussianBlur(image, (5, 5), 1.4), weight * (s["deblock"] / 100))
        if s["deband"]:
            weight = (1 - local_range / 12).clip(0, 1)
            image = _mix(image, _blur(image, 3) + noise * 1.5, weight * (s["deband"] / 100))
    for kind in ("motion", "defocus"):
        if not s[kind]:
            continue
        # Damped Landweber iterations for a short linear motion or disc PSF.
        kernel = np.zeros((5, 5), np.float32)
        if kind == "motion":
            angle = math.radians(s["motion_angle"])
            x, y = round(2 * math.cos(angle)), round(2 * math.sin(angle))
            cv2.line(kernel, (2 - x, 2 - y), (2 + x, 2 + y), 1)
        else:
            cv2.circle(kernel, (2, 2), 2, 1, thickness=-1)
        kernel /= kernel.sum()
        restored = image
        for _ in range(3):
            residual = image - cv2.filter2D(restored, -1, kernel)
            restored = (restored + .85 * cv2.filter2D(residual, -1, kernel[::-1, ::-1])).clip(0, 255)
        image = _mix(image, restored, s[kind] / 100)
    return image


def _structure(image, s):
    if s["line_weight"]:
        lines = cv2.erode if s["line_weight"] > 0 else cv2.dilate
        image = _mix(image, lines(image, None), abs(s["line_weight"]) / 100)
    if s["detail"]:
        image = image + (image - _blur(image, 4)) * (s["detail"] / 100)
    if not s["sharpen"]:
        return image
    # ComfyUI ImageSharpen samples a normalized -1..1 Gaussian, then
    # applies alpha * 10 to the high-pass signal with reflected borders.
    radius = s["radius"]
    low = cv2.GaussianBlur(image, (2 * radius + 1,) * 2, radius * s["sigma"])
    difference = image - low
    if s["threshold"] or s["edges_only"]:
        magnitude = np.abs(_luma(difference))
        difference *= magnitude >= s["threshold"]
        if s["edges_only"]:
            difference *= (magnitude / 12).clip(0, 1)
    sharpened = image + difference * (s["sharpen"] / 10)
    if s["halo"]:
        clamped = sharpened.clip(cv2.erode(image, None), cv2.dilate(image, None))
        sharpened = _mix(sharpened, clamped, s["halo"] / 100)
    return sharpened.clip(0, 255)


def _grade(image, s, layers):
    if "match" in layers:
        gain, bias = layers["match"]
        image = _mix(image, image * gain + bias, s["reference_mix"] / 100)
    if s["adaptive"]:
        floor, ceiling = layers["limits"]
        image = _mix(image, (image - floor) * (255 / (ceiling - floor)), s["adaptive"] / 100)
    if s["white"] != 255 or s["black"]:
        image = (image - s["black"]) * (255 / (s["white"] - s["black"]))
    if s["brightness"] != 100 or s["exposure"]:
        image *= (s["brightness"] / 100) * 2 ** s["exposure"]
    if s["contrast"] != 100:
        image = (image - 127.5) * (s["contrast"] / 100) + 127.5
    if s["gamma"] != 1:
        image = (image.clip(0, 255) / 255) ** (1 / s["gamma"]) * 255
    if s["shadows"] or s["highlights"] or s["midtones"]:
        y = (_luma(image) / 255).clip(0, 1)
        image += (.75 * s["shadows"] * (1 - y)**2 + .75 * s["highlights"] * y**2
                  + 3 * s["midtones"] * y * (1 - y))
    t, tint = s["temperature"] * .5, s["tint"] * .35
    image += np.array([s["red"] + t + tint, s["green"] - tint, s["blue"] - t + tint], np.float32)
    # Scaling both chroma axes leaves BT.601 luma unchanged.
    chroma = (s["saturation"] / 100) * (1 - s["grayscale"] / 100)
    if chroma != 1:
        image = _mix(_luma(image), image, chroma)
    if s["hue_shift"]:
        hsv = cv2.cvtColor(image.clip(0, 255) / 255, cv2.COLOR_RGB2HSV)
        delta = np.abs((hsv[..., 0] - s["hue"] + 180) % 360 - 180)
        hsv[..., 0] = (hsv[..., 0] + s["hue_shift"] * (1 - delta / s["hue_range"]).clip(0, 1)) % 360
        image = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB) * 255
    return image.clip(0, 255)


def _mask_edges(selected, s):
    if s["invert"]:
        selected = 1 - selected
    if s["grow"]:
        morph = cv2.dilate if s["grow"] > 0 else cv2.erode
        selected = morph(selected, None, iterations=abs(s["grow"]))
    if s["feather"]:
        selected = _blur(selected, s["feather"])
    return selected


def _selection(source, s, tile, subject):
    selected = np.ones(source.shape[:2], np.float32)
    if "brush" in tile:
        selected *= tile["brush"] / 255
    if s["region"] != "all":
        selected *= subject if s["region"] == "subject" else 1 - subject
    if s["color_mask"]:
        distance = np.linalg.norm(source - _rgb(s["mask_color"]), axis=-1)
        selected *= (1 - distance / (4.42 * s["mask_tolerance"])).clip(0, 1)
    if not s["mask_as_subject"]:
        selected = _mask_edges(selected, s)
    for kind in ("face", "portrait"):
        if kind in tile:
            selected *= 1 - tile[kind] / 255
    return selected[..., None]


def _light(image, s, tile, subject, x, y):
    if s["gradient"]:
        image += (1 - 2 * y) * (s["gradient"] * .65) * np.array([1, .22, -.86], np.float32)
    if "lighting" in tile:
        image += (tile["lighting"] - 128)[..., None]
    if s["rim"]:
        contour = (subject - cv2.erode(subject, None, iterations=5)).clip(0, 1)
        image += contour[..., None] * s["rim"] * 1.8
    if s["fill"] or s["shadow"] or s["backlight"] or s["flare"]:
        dx, dy = x - s["light_x"] / 100, y - s["light_y"] / 100
        d2 = dx**2 + dy**2
        spread = np.exp(-5 * d2)
        image += spread * (s["fill"] - s["shadow"])
        if s["backlight"]:
            image += spread * (1 - subject[..., None]) * s["backlight"] * 1.8
        if s["flare"]:
            beam = np.exp(-1300 * dy**2 - 8 * dx**2)
            ring = np.exp(-1800 * (np.sqrt(d2) - .16)**2)
            image += (np.exp(-150 * d2) + .28 * beam + .10 * ring) * (
                np.array([2.4, 1.8, 1.35], np.float32) * s["flare"])
    if s["vignette"]:
        image *= (1 - ((x - .5)**2 + (y - .5)**2) * (s["vignette"] / 50)).clip(0, 1)
    return image.clip(0, 255)


def _finish(image, s, lut, noise, x, y):
    if s["soft_light"]:
        image += (image - 127.5) * (1 - np.abs(image - 127.5) / 127.5) * (s["soft_light"] / 100)
    if s["soft_focus"] or s["glow"]:
        soft = _blur(image, 6)
        image = _mix(image, soft, s["soft_focus"] / 100)
        image += (1 - image / 255) * soft * (s["glow"] / 100)
    if s["bloom"]:
        image += _blur((image - 175).clip(0, 80), 12) * (s["bloom"] / 50)
    if s["chromatic_shift"]:
        indices = np.arange(image.shape[1])
        for ch, shift in [(0, -s["chromatic_shift"]), (2, s["chromatic_shift"])]:
            image[:, :, ch] = image[:, (indices + shift).clip(0, len(indices) - 1), ch]
    match s["look"]:
        case "cinematic":
            image = (image - 128) * 1.08 + 128
            image += (_luma(image) / 255 - .45) * np.array([42, -9, -47], np.float32)
        case "mono":
            image = np.repeat(_luma(image), 3, axis=2)
        case "sepia":
            image = _luma(image) * np.array([1.15, 1, .78], np.float32)
        case "vivid":
            image = _mix(_luma(image), image, 1.26)
    if s["gradient_map"]:
        colors = _mix(_rgb(s["gradient_low"]), _rgb(s["gradient_high"]), _luma(image) / 255)
        image = _mix(image, colors, s["gradient_map"] / 100)
    if lut is not None:
        mapped = Image.fromarray(_bytes(image)).filter(lut)
        image = _mix(image, np.asarray(mapped, dtype=np.float32), s["lut_mix"] / 100)
    if s["palette"]:
        steps = max(1, s["palette"] - 1)
        image = np.rint(image * (steps / 255)) * (255 / steps)
    if s["halftone"]:
        screen = (np.sin(x * .82) + np.sin(y * .82) + 2) * 63.75
        dots = (image - screen + 16).clip(0, 32) * (255 / 32)
        image = _mix(image, dots, s["halftone"] / 100)
    if s["grain"]:
        image += noise * (s["grain"] * .32)
    return image


def _overlap(s):
    # Sum supports along the deepest chain, including three-pass blur radii.
    margin = s["radius"] + 4
    margin += 12 * (bool(s["motion"]) + bool(s["defocus"]) + bool(s["detail"]))
    margin += 16 if s["deband"] or s["deblock"] or s["dering"] or s["smooth"] else 0
    margin += 18 if s["soft_focus"] or s["glow"] else 0
    margin += 36 if s["bloom"] else 0
    margin += 45 * (bool(s["depth_blur"]) + bool(s["background_blur"]))
    return max(margin, abs(s["grow"]) + 3 * s["feather"])


def apply_tiles(layers, s):
    source = layers["source"]
    width, height = source.size
    if s["adaptive"]:
        low, high = np.percentile(_luma(_sample(source)), [1, 99]).tolist()
        layers["limits"] = (low, high) if high - low > 15 else (0, 255)
    rgba = ("alpha" in layers or s["cutout"]) and "plate" not in layers
    result = Image.new("RGBA" if rgba else "RGB", source.size)
    margin = _overlap(s)
    step = max(128, min(512, 1_250_000 // width))
    x = np.arange(width, dtype=np.float32)[None, :, None]
    for row in range(0, height, step):
        end = min(height, row + step)
        top, bottom = max(0, row - margin), min(height, end + margin)
        box = (0, top, width, bottom)
        tile = {key: np.asarray(value.crop(box), dtype=np.float32)
                for key, value in layers.items() if isinstance(value, Image.Image)}
        y = np.arange(top, bottom, dtype=np.float32)[:, None, None]
        noise = None
        if s["grain"] or s["deband"]:
            noise = np.random.default_rng(top).standard_normal((bottom - top, width, 1), dtype=np.float32)
        pixels = _tile(tile, s, layers, x, y, noise)
        result.paste(pixels.crop((0, row - top, width, end - top)), (0, row))
    return result


def _tile(tile, s, layers, x, y, noise):
    source = tile["source"]
    alpha = tile.get("alpha")
    subject = tile["subject"] / 255 if "subject" in tile else None
    if s["mask_as_subject"]:
        subject = _mask_edges(subject, s)
    selection = _selection(source, s, tile, subject)
    image = _mix(source, tile["ai"], s["ai"] / 100) if "ai" in tile else source.copy()
    image = _restore(image, s, noise)
    image = _grade(image, s, layers)
    image = _structure(image, s)
    width, height = layers["source"].size
    image = _light(image, s, tile, subject, x / max(1, width - 1), y / max(1, height - 1))
    image = _finish(image, s, layers.get("lut"), noise, x, y)
    if s["protect_color"]:
        image = _mix(image, source + _luma(image - source), s["protect_color"] / 100)
    if "depth" in tile:
        distance = np.abs(tile["depth"] / 255 - s["focus_depth"] / 100)
        image = _mix(image, _blur(image, 15), (distance[..., None] * (s["depth_blur"] / 50)).clip(0, 1))
    if subject is not None and ("plate" in tile or s["background_blur"]
                                or s["background_desaturate"] or s["background_darken"]):
        background = tile.get("plate", image)
        if s["background_blur"]:
            background = _mix(background, _blur(background, 15), s["background_blur"] / 100)
        if s["background_desaturate"]:
            background = _mix(background, _luma(background), s["background_desaturate"] / 100)
        if "plate" in tile and alpha is not None:
            subject = subject * (alpha / 255)
            alpha = None
        image = _mix(background * (1 - s["background_darken"] / 100), image, subject[..., None])
    if s["cutout"] and "plate" not in tile:
        alpha = (255 if alpha is None else alpha) * _mix(1, subject, selection[..., 0])
    result = Image.fromarray(_bytes(_mix(source, image.clip(0, 255), selection)))
    if alpha is not None:
        result.putalpha(Image.fromarray(_bytes(alpha)))
    return result
