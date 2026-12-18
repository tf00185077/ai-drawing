"""CPU inference for the local segmentation, face and relative depth models."""

from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter


@lru_cache(maxsize=2)
def _session(ort, path: Path):
    config = ort.SessionOptions()
    config.intra_op_num_threads = 4
    config.inter_op_num_threads = 1
    return ort.InferenceSession(str(path), config, providers=["CPUExecutionProvider"])


def _faces(image: Image.Image, path: Path) -> Image.Image:
    detector = cv2.CascadeClassifier(str(path))
    if detector.empty():
        raise ValueError("Restore the local face detector.")
    scale = min(1.0, 1024 / max(image.size))
    size = tuple(max(1, round(side * scale)) for side in image.size)
    gray = np.asarray(image.resize(size).convert("L"))
    faces = detector.detectMultiScale(cv2.equalizeHist(gray), 1.05, 8, minSize=(24, 24))
    mask = Image.new("L", size)
    draw = ImageDraw.Draw(mask)
    for x, y, w, h in faces:
        draw.ellipse((x - w * .1, y - h * .18, x + w * 1.1, y + h * 1.1), fill=255)
    return mask.filter(ImageFilter.GaussianBlur(radius=max(size) / 256))


def _lighting(depth: np.ndarray, image: Image.Image, s: dict) -> Image.Image:
    # Relative near values rise toward the camera. Fit a diffuse lighting
    # gradient on approximate surface normals, retaining a neutral ambient level.
    dy, dx = np.gradient(cv2.GaussianBlur(depth, (7, 7), 1.8))
    normals = np.stack([-dx * 48, -dy * 48, np.ones_like(depth)], axis=-1)
    normals /= np.linalg.norm(normals, axis=-1, keepdims=True)
    angle, elevation = np.radians([s["light_angle"], s["light_elevation"]])
    light = np.array([np.cos(angle) * np.cos(elevation), np.sin(angle) * np.cos(elevation),
                      np.sin(elevation)], dtype=np.float32)
    diffuse = np.maximum(0, normals @ light)
    correction = (diffuse - diffuse.mean()) * s["relight"] * 1.2
    if s["estimate_light"]:
        luminance = np.asarray(image.resize(depth.shape[::-1]).convert("L"), dtype=np.float32)
        centered = normals - normals.mean(axis=(0, 1))
        source, *_ = np.linalg.lstsq(centered.reshape(-1, 3),
                                     (luminance - luminance.mean()).ravel(), rcond=1e-4)
        correction -= (centered @ source).clip(-80, 80) * (s["estimate_light"] / 100)
    return Image.fromarray(np.rint(correction + 128).clip(0, 255).astype(np.uint8))


def predict(ort, path: Path, kind: str, image: Image.Image, s: dict) -> dict[str, Image.Image]:
    if kind in ("face", "portrait"):
        return {kind: _faces(image, path)}
    if kind == "segment":
        pixels = np.asarray(image.resize((320, 320), Image.Resampling.LANCZOS).convert("RGB"),
                            dtype=np.float32)
        pixels /= max(1.0, float(pixels.max()))
    else:
        size = tuple(14 * max(2, round(37 * side / max(image.size))) for side in image.size)
        pixels = np.asarray(image.resize(size, Image.Resampling.BICUBIC).convert("RGB"),
                            dtype=np.float32) / 255
    pixels -= (.485, .456, .406)
    pixels /= (.229, .224, .225)
    session = _session(ort, path)
    feed = {session.get_inputs()[0].name: pixels.transpose(2, 0, 1)[None]}
    prediction = session.run([session.get_outputs()[0].name], feed)[0].squeeze()
    if not np.isfinite(prediction).all() or np.ptp(prediction) < 1e-6:
        raise ValueError("The model produced no usable selection. Inspect this source or paint a mask.")
    relative = (prediction - prediction.min()) / np.ptp(prediction)
    mask = Image.fromarray(np.rint(relative * 255).astype(np.uint8))
    if kind == "segment":
        return {"subject": mask}
    maps = {}
    if s["depth_blur"]:
        maps["depth"] = mask
    if s["relight"] or s["estimate_light"]:
        maps["lighting"] = _lighting(relative, image, s)
    return maps
