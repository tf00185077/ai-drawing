"""Padded previews and bounded native 4× passes for large sources."""
import math
from pathlib import Path

from PIL import Image, ImageOps

from app.services import retouch_render as renderer

BORDER = 32
TILE = 1536


def _expand(bounds, w, h):
    x, y, right, bottom = bounds
    return max(0, x - BORDER), max(0, y - BORDER), min(w, right + BORDER), min(h, bottom + BORDER)


def _portion(path, dest, box, size, mode=None):
    with Image.open(path) as image:
        ImageOps.exif_transpose(image, in_place=True)
        if mode is None:
            mode = "RGBA" if "A" in image.getbands() or "transparency" in image.info else "RGB"
        image = image.convert(mode)
        if size != image.size:
            image = ImageOps.fit(image, size, method=Image.Resampling.LANCZOS)
        out = image.crop(box)
        out.info.clear()
        out.save(dest, "PNG", compress_level=1)


def prepare(job, source, assets, scratch: Path):
    w, h = job.provenance["source_width"], job.provenance["source_height"]
    crop = job.provenance.get("crop")
    if not crop:
        return source, job.settings, None, (w, h)
    x, y = int(w * crop["x"]), int(h * crop["y"])
    right = min(w, max(x + 1, round(w * (crop["x"] + crop["width"]))))
    bottom = min(h, max(y + 1, round(h * (crop["y"] + crop["height"]))))
    area = _expand((x, y, right, bottom), w, h)
    l, t, r, b = area
    cropped = scratch / "crop.png"
    _portion(source, cropped, area, (w, h))
    for key in ("mask_id", "background_id"):
        if key in assets:
            part = scratch / (key + ".png")
            _portion(assets[key], part, area, (w, h))
            assets[key] = part
    width, height = renderer.output_size((w, h), job.settings)
    scale = (max if job.settings["size_mode"] == "custom" and job.settings["fit"] == "crop"
             else min)(width / w, height / h)
    scale = min(scale, 8192 / max(b - t, r - l))
    dx, dy = max(1, round((r - l) * scale)), max(1, round((b - t) * scale))
    opts = dict(job.settings, size_mode="custom", width=dx, height=dy, fit="pad", format="png")
    # Trim the model's context pixels only after filters have run.
    left, top = min(dx - 1, round((x - l) * scale)), min(dy - 1, round((y - t) * scale))
    trim = (left, top, max(left + 1, round((right - l) * scale)), max(top + 1, round((bottom - t) * scale)))
    return cropped, opts, trim, (r - l, b - t)


def tiles(size):
    w, h = size
    if w * h * 16 <= 70_000_000 and max(size) <= 4096:
        yield (0, 0, w, h), (0, 0, w, h)
        return
    for y in range(0, h, TILE):
        for x in range(0, w, TILE):
            core = (x, y, min(w, x + TILE), min(h, y + TILE))
            yield core, _expand(core, w, h)


def upload_input(source, area, size, dest):
    _portion(source, dest, area, size, mode="RGB")


def assemble(paths, blocks, size, scratch):
    if len(paths) == 1:
        return paths[0]
    scale = min(4.0, 8192 / math.sqrt(math.prod(size)), 12288 / max(size))
    merged = Image.new("RGB", tuple(max(1, int(d * scale)) for d in size))
    for path, (core, area) in zip(paths, blocks, strict=True):
        x, y, right, bottom = [int(d * scale) for d in core]
        if x == right or y == bottom:
            continue
        with Image.open(path) as tile:
            bounds = tuple((c - a) * 4 for c, a in zip(core, area[:2] * 2))
            region = tile.resize((right - x, bottom - y), Image.Resampling.LANCZOS, box=bounds)
            merged.paste(region, (x, y))
    dest = scratch / "combined.png"
    merged.save(dest, compress_level=1)
    return dest
