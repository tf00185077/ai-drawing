"""Internal admission for the fixed Windows-local image-to-video workflow."""

import os
from pathlib import Path
import secrets
from tempfile import NamedTemporaryFile

from PIL import Image, ImageOps
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core import queue
from app.core.fixed_video_workflows import IMAGE_MAX_BYTES, phase4_staging_root
from app.core.workflow import load_template
from app.db.models import GeneratedArtifact
from app.services import phase4_video_resources
from app.services.nvidia_worker import get_generation_client


PROFILE_ID = "wan22_ti2v_film_v1"
SIZE = (512, 512)
SOURCE_FRAMES = 25
SOURCE_FPS = 8
INTERPOLATION_MULTIPLIER = 2
OUTPUT_FPS = SOURCE_FPS * INTERPOLATION_MULTIPLIER
OUTPUT_FRAMES = (SOURCE_FRAMES - 1) * INTERPOLATION_MULTIPLIER + 1
OUTPUT_NODE = "108"
_SOURCE_NODE = "57"
_NEGATIVE_PROMPT = (
    "flickering, camera shake, abrupt motion, cuts, changing outfit, warped face, "
    "distorted eyes, identity drift, stretched hands"
)


class Phase4SourceError(ValueError):
    code = "video_source_unavailable"
    hint = "Select a usable canonical Gallery image artifact or generate a new image."


def _source_image(db: Session, artifact_id: int, gallery_dir: str) -> Image.Image:
    row = db.get(GeneratedArtifact, artifact_id)
    if row is None or row.artifact_type != "image" or not row.gallery_path:
        raise Phase4SourceError("The source must be a canonical Gallery still image.")

    gallery = Path(gallery_dir).resolve()
    try:
        path = (gallery / row.gallery_path.replace("\\", "/")).resolve(strict=True)
        if not path.is_relative_to(gallery) or not path.is_file():
            raise Phase4SourceError("The source file must be inside the configured Gallery.")
        with path.open("rb") as source:
            if not 0 < os.fstat(source.fileno()).st_size <= IMAGE_MAX_BYTES:
                raise Phase4SourceError("The source file is empty or exceeds the still-image limit.")
            with Image.open(source, formats=("PNG", "JPEG", "WEBP")) as image:
                if getattr(image, "is_animated", False):
                    raise Phase4SourceError("The source must be a still PNG, JPEG, or WebP.")
                if row.mime_type and row.mime_type != Image.MIME.get(image.format):
                    raise Phase4SourceError("The source image does not match its Gallery MIME type.")
                return ImageOps.fit(ImageOps.exif_transpose(image).convert("RGB"), SIZE, Image.Resampling.LANCZOS)
    except (OSError, RuntimeError, Image.DecompressionBombError):
        raise Phase4SourceError("The Gallery still is missing, unreadable, or unsupported.") from None


def _workflow(motion_prompt: str, seed: int) -> dict:
    graph = load_template("gen_img2video_wan_first_frame")
    graph[_SOURCE_NODE]["inputs"]["image"] = "staged.png"
    graph["6"]["inputs"]["text"] = motion_prompt
    graph["7"]["inputs"]["text"] = _NEGATIVE_PROMPT
    graph["3"]["inputs"].update(seed=seed, steps=16, cfg=4.5, sampler_name="uni_pc", scheduler="simple")
    graph["55"]["inputs"].update(width=SIZE[0], height=SIZE[1], length=SOURCE_FRAMES, batch_size=1)
    graph["109"] = {"class_type": "FrameInterpolationModelLoader", "inputs": {"model_name": ""}}
    graph["110"] = {
        "class_type": "FrameInterpolate",
        "inputs": {"interp_model": ["109", 0], "images": ["8", 0], "multiplier": INTERPOLATION_MULTIPLIER},
    }
    graph["94"]["inputs"].update(images=["110", 0], fps=OUTPUT_FPS)
    graph[OUTPUT_NODE]["inputs"].update(filename_prefix="video/phase4", format="mp4", **{"format.codec": "h264"})
    graph[OUTPUT_NODE]["inputs"].pop("codec", None)
    return graph


def submit_phase4_video(db: Session, *, source_image_artifact_id: int, motion_prompt: str) -> str:
    """Stage one canonical Gallery still and enqueue the server-owned local graph."""
    if type(source_image_artifact_id) is not int or not 0 < source_image_artifact_id < 2**63:
        raise Phase4SourceError("The source artifact ID is outside the valid Gallery ID range.")
    motion_prompt = motion_prompt.strip()
    if not motion_prompt:
        raise ValueError("The motion prompt must contain text.")

    settings = get_settings()
    seed = secrets.randbelow(2**32)
    staged = None
    try:
        with _source_image(db, source_image_artifact_id, settings.gallery_dir) as image:
            graph = _workflow(motion_prompt, seed)
            inventory = phase4_video_resources.read_phase4_inventory(get_generation_client("local"), settings)
            missing = sorted({node["class_type"] for node in graph.values()} - inventory.keys())
            if missing:
                raise phase4_video_resources.Phase4ProfileError(
                    f"Local ComfyUI is missing: {', '.join(missing)}.",
                    "Load the required nodes in the configured local ComfyUI environment."
                )
            bindings = phase4_video_resources.bind_phase4_resources(db, settings, inventory)
            graph["37"]["inputs"]["unet_name"] = bindings["diffusion_model"]["locator"]
            graph["38"]["inputs"]["clip_name"] = bindings["text_encoder"]["locator"]
            graph["39"]["inputs"]["vae_name"] = bindings["vae"]["locator"]
            graph["109"]["inputs"]["model_name"] = bindings["frame_interpolation"]["locator"]

            try:
                root = phase4_staging_root(settings.output_dir, settings.gallery_dir)
                root.mkdir(parents=True, exist_ok=True)
                with NamedTemporaryFile(dir=root, prefix="phase4-", suffix=".png", delete=False) as handle:
                    staged = Path(handle.name)
                    image.save(handle, format="PNG")
            except (OSError, ValueError, RuntimeError):
                raise phase4_video_resources.Phase4ProfileError(
                    "The Phase 4 staging directory is unavailable.",
                    "Set a writable Backend output directory with staging outside Gallery."
                ) from None

        return queue.submit({
            "workflow": graph,
            "server_owned_verbatim": True,
            "execution_target": "local",
            "phase4_profile": PROFILE_ID,
            "phase4_source_artifact_id": source_image_artifact_id,
            "phase4_resource_bindings": bindings,
            "staged_input_paths": [str(staged)],
            "fixed_video_input_bindings": [
                {"staged_index": 0, "node_id": _SOURCE_NODE, "input_name": "image"},
            ],
            "prompt": motion_prompt,
            "negative_prompt": _NEGATIVE_PROMPT,
            "seed": seed,
        })
    except Exception:
        if staged is not None:
            staged.unlink(missing_ok=True)
        raise
