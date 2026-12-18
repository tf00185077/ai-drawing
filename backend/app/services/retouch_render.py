"""Private, prompt-free still renderer. The worker supplies the cached native 4× pass."""

from functools import lru_cache
import hashlib
import json
from pathlib import Path
import stat

import cv2
import numpy as np
from PIL import Image, ImageColor, ImageFilter, ImageOps, features

from app.config import get_settings
from app.services.retouch_controls import ASSET_KEYS, controls, normalize, output_size


MODEL_NAME = "RealESRGAN_x4plus_anime_6B.pth"
_MODELS = {
    "ai": (MODEL_NAME, "f872d837d3c90ed2e05227bed711af5671a6fd1c9f7d7e91c911a61f155e99da"),
    "segment": ("u2netp.onnx", "309c8469258dda742793dce0ebea8e6dd393174f89934733ecc8b14c76f4ddd8"),
    "depth": ("depth-anything-v2-small.onnx", "afb6a5c28f3b6bf1618c6e43f02073ef9dfdc70e937502d51603e57b0a1df10c"),
    "face": ("lbpcascade_animeface.xml", "9376d30ac38db6bda2a68b88b3b76bbd7e6aa33af47f7f5c76bc88ca75f1ce30"),
    "portrait": ("haarcascade_frontalface_default.xml", "0f7d4527844eb514d4a4948e822da90fbb16a34a0bbbbc6adc6498747a5aafb0"),
}


@lru_cache(maxsize=16)
def _digest(path: Path, signature: tuple) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _verified_path(kind: str) -> Path:
    name, expected = _MODELS[kind]
    entries = get_settings().comfyui_upscale_models_dir.split(",")
    if kind == "portrait":
        entries = [cv2.data.haarcascades]
    for entry in entries:
        if not entry.strip():
            continue
        directory = Path(entry.strip())
        if kind not in ("ai", "portrait"):
            directory = directory.parent / "retouch"
        path = directory / name
        try:
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode) or path.resolve(strict=True) != path.absolute():
                break
            sig = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
            if _digest(path, sig) == expected:
                return path
            break  # Never skip an earlier conflicting model with the same loader name.
        except FileNotFoundError:
            continue
        except (OSError, RuntimeError):
            break
    raise ValueError(f"Install or restore the verified local model {name}.")


def model_path() -> Path:
    return _verified_path("ai")


@lru_cache(maxsize=1)
def _runtime():
    try:
        import onnxruntime as ort
    except (ImportError, OSError) as exc:
        raise ValueError("Install the Backend CPU ONNX Runtime dependency.") from exc
    if "CPUExecutionProvider" not in ort.get_available_providers():
        raise ValueError("Enable the ONNX Runtime CPU provider.")
    ort.disable_telemetry_events()
    return ort


def capabilities() -> dict:
    result = {"lut": True, "jpeg": features.check("jpg"), "webp": features.check("webp")}
    for key in _MODELS:
        try:
            _verified_path(key)
            if key in ("segment", "depth"):
                _runtime()
        except ValueError:
            result[key] = False
        else:
            result[key] = True
    return result


def _required(s: dict) -> set[str]:
    defaults = controls()["defaults"]
    needed = {c["requires"] for c in controls()["controls"] if c.get("requires")
              and s[c["key"]] != (0 if c["key"] == "ai" else defaults[c["key"]])}
    if s.get("background_id"):
        needed.add("segment")
    if s["mask_as_subject"]:
        needed.discard("segment")
    return needed


def identity(settings: dict) -> str:
    s = normalize(settings)
    versions = ["retouch-v1", Image.__version__, np.__version__, cv2.__version__, s]
    for kind in sorted(_required(s)):
        if kind == "ai":
            model_path()
        else:
            _verified_path(kind)
            if kind in ("segment", "depth"):
                versions.append(_runtime().__version__)
        versions.append(_MODELS[kind][1])
    if s["format"] != "png" and not features.check("jpg" if s["format"] == "jpeg" else "webp"):
        raise ValueError(f'Install Pillow with {s["format"]} support.')
    return hashlib.sha256(json.dumps(versions, sort_keys=True).encode()).hexdigest()


def _cube(path: Path) -> ImageFilter.Color3DLUT:
    """Read strict .cube RGB tables. Red varies fastest in both .cube and Pillow."""
    if path.stat().st_size > 16 * 1024**2:
        raise ValueError("Choose a .cube LUT up to 16 MiB.")
    size = None
    data = None
    index = 0
    invalid = "Use a complete RGB .cube file with a 2–65 point grid and values in [0, 1]."
    with path.open(encoding="utf-8-sig") as stream:
        for line in stream:
            if len(line) > 4096:
                raise ValueError(invalid)
            parts = line.partition("#")[0].split(maxsplit=4)
            if not parts or parts[0] == "TITLE":
                continue
            if parts[0] == "LUT_3D_SIZE" and size is None and len(parts) == 2:
                size = int(parts[1])
                if not 2 <= size <= 65:
                    raise ValueError(invalid)
                data = np.empty((size**3, 3), dtype=np.float32)
            elif parts[0] in ("DOMAIN_MIN", "DOMAIN_MAX"):
                expected = 0 if parts[0] == "DOMAIN_MIN" else 1
                if list(map(float, parts[1:])) != [expected] * 3:
                    raise ValueError(invalid)
            elif data is not None and index < len(data) and len(parts) == 3:
                data[index] = parts
                index += 1
            else:
                raise ValueError(invalid)
    if data is None or index != len(data) or not ((data >= 0) & (data <= 1)).all():
        raise ValueError(invalid)
    return ImageFilter.Color3DLUT(size, data)


def validate_lut(path: Path) -> None:
    _cube(path)


def _load(path: Path) -> Image.Image:
    with Image.open(path, formats=("PNG", "JPEG", "WEBP")) as image:
        if getattr(image, "is_animated", False) or image.width * image.height > 70_000_000:
            raise ValueError("Choose a single still up to 70 megapixels.")
        ImageOps.exif_transpose(image, in_place=True)
        alpha = "A" in image.getbands() or "transparency" in image.info
        return image.convert("RGBA" if alpha else "RGB")


def segmentation(source: Path, dest: Path) -> None:
    from app.services.retouch_models import predict

    image = _load(source)
    mask = predict(_runtime(), _verified_path("segment"), "segment", image, {})["subject"]
    mask.resize(image.size, Image.Resampling.BICUBIC).save(dest, format="PNG")


def render(source: Path, ai_base: Path | None, settings: dict, destination: Path,
           assets: dict[str, Path]) -> tuple[int, int]:
    from app.services.retouch_effects import apply_tiles, reference_match
    from app.services.retouch_models import predict

    s = normalize(settings)
    identity(s)
    if any(key in s and key not in assets for key in ASSET_KEYS):
        raise ValueError("Restore the missing retouch asset.")
    original = _load(source)
    native = original.size
    target = output_size(native, s)
    custom = s["size_mode"] == "custom"
    size = output_size(native, dict(s, fit="fit")) if custom and s["fit"] == "pad" else target
    method = Image.Resampling.LANCZOS if s["resample"] == "lanczos" else Image.Resampling.BICUBIC

    def resize(image):
        if custom and s["fit"] == "crop":
            # Networks can work on square or patch-aligned maps. Compute
            # their visible subrectangle in normalized source coordinates.
            ratio = (size[0] / size[1]) / (native[0] / native[1])
            dx = image.width * max(0, 1 - ratio) / 2
            dy = image.height * max(0, 1 - 1 / ratio) / 2
            box = (dx, dy, image.width - dx, image.height - dy)
            return image.resize(size, method, box=box)
        return image.resize(size, method) if size != image.size else image

    layers = {}
    for key in _required(s) - {"ai"}:
        ort = _runtime() if key in ("segment", "depth") else None
        predictions = predict(ort, _verified_path(key), key, original, s)
        layers.update({name: resize(image) for name, image in predictions.items()})
    if "reference_id" in s:
        layers["match"] = reference_match(original, _load(assets["reference_id"]))
    if "mask_id" in s:
        layers["subject" if s["mask_as_subject"] else "brush"] = resize(_load(assets["mask_id"]).convert("L"))
    if "background_id" in s:
        layers["plate"] = ImageOps.fit(_load(assets["background_id"]).convert("RGB"), size, method=method)
    if "lut_id" in s:
        layers["lut"] = _cube(assets["lut_id"])

    scaled = resize(original)
    del original
    if scaled.mode == "RGBA":
        layers["alpha"] = scaled.getchannel("A")
        scaled = scaled.convert("RGB")
    layers["source"] = scaled

    if s["ai"]:
        if ai_base is None:
            raise ValueError("Render the native 4× base before blending.")
        ai = _load(ai_base)
        # The worker can assemble a reduced native pass when the full 4×
        # intermediate would exceed the decode budget. Allow nearest rounding.
        if (ai.width > native[0] * 4 or ai.height > native[1] * 4
                or abs(ai.width * native[1] - ai.height * native[0]) > max(native)):
            raise ValueError("The cached AI base has incorrect dimensions.")
        layers["ai"] = resize(ai.convert("RGB") if ai.mode != "RGB" else ai)
        del ai

    result = apply_tiles(layers, s)
    layers.clear()
    del scaled
    matte = ImageColor.getrgb(s["background_color"])
    if result.mode == "RGBA" and (s["format"] == "jpeg" or s["flatten"]):
        canvas = Image.new("RGB", size, matte)
        canvas.paste(result, mask=result.getchannel("A"))
        result = canvas
    if size != target:
        canvas = Image.new(result.mode, target, matte if result.mode == "RGB" else (0, 0, 0, 0))
        canvas.paste(result, tuple((a - b) // 2 for a, b in zip(target, size)))
        result = canvas
    result.info.clear()
    options = {} if s["format"] == "png" else {"quality": s["quality"]}
    result.save(destination, format=s["format"].upper(), **options)
    return result.size
