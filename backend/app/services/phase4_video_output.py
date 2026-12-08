"""Validate the frozen Phase 4 MP4 profile with a CPU-only media probe."""

from fractions import Fraction
import json
from pathlib import Path
import shutil
import subprocess
from typing import Any


_PROBE_TIMEOUT_SECONDS = 20
# ffprobe shares a demuxer across MOV, MP4, and several other ISO BMFF formats.
_MP4_BRANDS = {"isom", "mp41", "mp42", "avc1", *(f"iso{i}" for i in range(2, 10))}


class Phase4VideoOutputError(ValueError):
    code = "video_output_invalid"
    hint = "Check the fixed local video profile and the Backend's ffprobe, then submit a new video job."


def ffprobe_path() -> str | None:
    return shutil.which("ffprobe")


def probe_phase4_video(path: Path) -> dict[str, Any]:
    from app.services.phase4_video import OUTPUT_FPS, OUTPUT_FRAMES, SIZE, SOURCE_FPS, SOURCE_FRAMES

    executable = ffprobe_path()
    if not executable:
        raise Phase4VideoOutputError("ffprobe is unavailable in the Backend runtime.")
    try:
        result = subprocess.run(
            [
                executable, "-v", "error", "-protocol_whitelist", "file", "-threads", "1", "-count_frames",
                "-show_entries", "stream=codec_type,codec_name,width,height,nb_read_frames,r_frame_rate,avg_frame_rate:"
                "format=format_name,duration:format_tags=major_brand",
                "-of", "json", str(path),
            ],
            capture_output=True, encoding="utf-8", check=True, timeout=_PROBE_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        raise Phase4VideoOutputError("ffprobe timed out decoding the final MP4.") from None
    except (OSError, subprocess.CalledProcessError, UnicodeError):
        raise Phase4VideoOutputError("ffprobe could not read the final MP4.") from None
    if result.stderr.strip():
        raise Phase4VideoOutputError("ffprobe reported an error decoding the final MP4.")

    try:
        media = json.loads(result.stdout)
        stream, = media["streams"]
        container = media["format"]
        codec = stream["codec_name"]
        is_mp4 = (
            "mp4" in container["format_name"].split(",")
            and container["tags"]["major_brand"] in _MP4_BRANDS
        )
        width, height = stream["width"], stream["height"]
        frame_count = int(stream["nb_read_frames"])
        fps = Fraction(stream["avg_frame_rate"])
        nominal_fps = Fraction(stream["r_frame_rate"])
        duration = Fraction(container["duration"])
        is_h264 = stream["codec_type"] == "video" and codec == "h264"
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError, ZeroDivisionError):
        raise Phase4VideoOutputError("ffprobe did not report complete media measurements for one video stream.") from None

    if not is_mp4 or not is_h264:
        raise Phase4VideoOutputError("The final output must be an H.264 MP4.")
    if (width, height) != SIZE:
        raise Phase4VideoOutputError(f"The final MP4 must be {SIZE[0]} × {SIZE[1]} pixels.")
    if frame_count != OUTPUT_FRAMES or fps != OUTPUT_FPS or nominal_fps != OUTPUT_FPS:
        raise Phase4VideoOutputError(f"The final MP4 must contain {OUTPUT_FRAMES} decoded frames at {OUTPUT_FPS} FPS.")

    timeline_span = Fraction(frame_count - 1, 1) / fps
    expected_span = Fraction(SOURCE_FRAMES - 1, SOURCE_FPS)
    expected_duration = Fraction(OUTPUT_FRAMES, OUTPUT_FPS)
    tolerance = Fraction(1, OUTPUT_FPS)
    if abs(timeline_span - expected_span) > tolerance or abs(duration - expected_duration) > tolerance:
        raise Phase4VideoOutputError("The final MP4 timeline or container duration differs from the fixed profile.")

    return {
        "codec": codec,
        "container": "mp4",
        "width": width,
        "height": height,
        "fps": float(fps),
        "frame_count": frame_count,
        "timeline_span_seconds": float(timeline_span),
        "container_duration_seconds": float(duration),
    }
