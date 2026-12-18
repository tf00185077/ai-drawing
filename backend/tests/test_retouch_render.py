import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageOps
from PIL.PngImagePlugin import PngInfo

from app.services import retouch_render as rr


NEUTRAL = dict(long_edge=0, ai=0, sharpen=0, saturation=100)


def test_brush_can_replace_the_inferred_subject_for_cutout_or_background(tmp_path, monkeypatch):
    files = [tmp_path / f"{kind}.png" for kind in ("source", "brush", "plate", "result")]
    source, brush, plate, dest = files
    Image.new("RGB", (30, 16), "red").save(source)
    Image.new("RGB", (30, 16), "blue").save(plate)
    mask = Image.new("L", (30, 16))
    mask.paste(255, (0, 0, 15, 16))
    mask.save(brush)
    monkeypatch.setattr(rr, "_verified_path", lambda _: pytest.fail("Do not recompute the painted subject"))
    opts = dict(NEUTRAL, mask_id="b" * 64, mask_as_subject=True, cutout=True)
    rr.render(source, None, opts, dest, {"mask_id": brush})
    with Image.open(dest) as result:
        assert result.getchannel("A").tobytes() == mask.tobytes()
    rr.render(source, None, dict(opts, background_id="c" * 64), dest, {"mask_id": brush, "background_id": plate})
    with Image.open(dest) as result:
        assert result.getpixel((5, 3)) == (255, 0, 0)
        assert result.getpixel((23, 3)) == (0, 0, 255)


def test_publishing_geometry_preserves_portrait_and_handles_8x():
    assert rr.output_size((832, 1216), {}) == (2803, 4096)
    assert rr.output_size((1216, 832), {"size_mode": "short"}) == (2993, 2048)
    assert rr.output_size((832, 1216), {"size_mode": "scale", "scale": "8"}) == (6656, 9728)
    with pytest.raises(ValueError):
        rr.output_size((4096, 4096), {"size_mode": "scale", "scale": "8"})


def test_zero_ai_keeps_oriented_rgba_and_strips_workflow(tmp_path, monkeypatch):
    monkeypatch.setattr(rr, "model_path", lambda: pytest.fail("must bypass model"))
    src, dst = tmp_path / "input.png", tmp_path / "out.png"
    original = Image.new("RGBA", (23, 14), (11, 75, 221, 153))
    original.putpixel((0, 0), (255, 64, 8, 210))
    info, exif = PngInfo(), Image.Exif()
    info.add_text("workflow", "private")
    exif[274] = 6
    original.save(src, pnginfo=info, exif=exif)
    assert rr.render(src, None, NEUTRAL, dst, {}) == (14, 23)
    with Image.open(dst) as result:
        assert result.tobytes() == ImageOps.exif_transpose(Image.open(src)).tobytes()
        assert not result.info


def test_ai_blends_native_x4_and_protects_outside_brush(tmp_path, monkeypatch):
    src, base, mask, dst = [tmp_path / f"{n}.png" for n in ("in", "base", "mask", "out")]
    Image.new("RGB", (16, 8), "red").save(src)
    Image.new("RGB", (64, 32), "blue").save(base)
    brush = Image.new("L", (16, 8))
    ImageDraw.Draw(brush).rectangle((8, 0, 15, 7), fill=255)
    brush.save(mask)
    monkeypatch.setattr(rr, "model_path", lambda: base)
    settings = {**NEUTRAL, "ai": 85, "mask_id": "a" * 64}
    with pytest.raises(ValueError):
        rr.render(src, None, settings, dst, {"mask_id": mask})
    rr.render(src, base, settings, dst, {"mask_id": mask})
    with Image.open(dst) as result:
        assert result.getpixel((0, 3)) == (255, 0, 0)
        assert result.getpixel((12, 3)) == pytest.approx((38, 0, 217), abs=1)


def test_invalid_or_changed_model_blocks_dependent_presets(tmp_path, monkeypatch):
    monkeypatch.setattr(rr.get_settings(), "comfyui_upscale_models_dir", str(tmp_path))
    (tmp_path / rr.MODEL_NAME).write_bytes(b"unexpected model")
    assert not rr.capabilities()["ai"]
    with pytest.raises(ValueError):
        rr.identity({})
    with pytest.raises(ValueError):
        rr.identity({**NEUTRAL, "depth_blur": 40})
    assert rr.identity(NEUTRAL) == rr.identity(rr.normalize(NEUTRAL))


def test_custom_fit_crop_and_pad_are_distinct(tmp_path):
    src, out = tmp_path / "source.png", tmp_path / "out.png"
    Image.new("RGB", (24, 12), "blue").save(src)
    s = dict(NEUTRAL, size_mode="custom", width=64, height=64)
    for fit, size, corner in [
        ("fit", (64, 32), (0, 0, 255)),
        ("crop", (64, 64), (0, 0, 255)),
        ("pad", (64, 64), (255, 255, 255)),
    ]:
        assert rr.render(src, None, dict(s, fit=fit), out, {}) == size
        with Image.open(out) as img:
            assert img.getpixel((0, 0)) == corner


def test_lut_rejects_incomplete_cube_and_transforms_colors(tmp_path):
    src, cube, out = tmp_path / "in.png", tmp_path / "lut", tmp_path / "out.png"
    Image.new("RGB", (4, 4), "red").save(src)
    s = dict(NEUTRAL, lut_id="3" * 64)
    cube.write_text("LUT_3D_SIZE 2\n0 0 0\n")
    with pytest.raises(ValueError):
        rr.render(src, None, s, out, {"lut_id": cube})
    cube.write_text("LUT_3D_SIZE 2\n" + "".join(
        f"{b} {g} {r}\n" for b in range(2) for g in range(2) for r in range(2)
    ))
    rr.render(src, None, s, out, {"lut_id": cube})
    with Image.open(out) as img:
        assert img.getpixel((0, 0)) == (0, 0, 255)


def test_jpeg_mattes_alpha_and_webp_keeps_transparency(tmp_path):
    src, dst = tmp_path / "in.png", tmp_path / "out"
    Image.new("RGBA", (48, 48), (255, 0, 0, 0)).save(src)
    for fmt, mode in (("jpeg", "RGB"), ("webp", "RGBA")):
        rr.render(src, None, dict(NEUTRAL, format=fmt), dst, {})
        with Image.open(dst) as img:
            assert img.mode == mode and img.format == fmt.upper()
            if fmt == "jpeg":
                assert img.getpixel((0, 0)) == (255, 255, 255)
            else:
                assert img.getchannel("A").getextrema() == (0, 0)


def test_grain_and_lighting_repeat_without_changing_source(tmp_path):
    src, dst = tmp_path / "in.png", tmp_path / "out"
    Image.new("RGB", (600, 670), (90, 180, 120)).save(src)
    original = src.read_bytes()
    params = dict(NEUTRAL, vignette=45, grain=35, glow=12)
    rr.render(src, None, params, dst, {})
    first = dst.read_bytes()
    rr.render(src, None, params, dst, {})
    assert src.read_bytes() == original != first == dst.read_bytes()


def test_publish_sharpen_and_chroma_preserve_the_edge_across_tiles(tmp_path):
    src, dst = tmp_path / "in.png", tmp_path / "out.png"
    low, high = (80, 105, 140), (140, 165, 200)
    image = Image.new("RGB", (14, 1024), low)
    ImageDraw.Draw(image).rectangle((0, 512, 13, 1023), fill=high)
    image.save(src)
    rr.render(src, None, {"long_edge": 0, "ai": 0}, dst, {})
    # First dark row, with the adjoining two light rows contributing
    # through the normalized radius-2 Gaussian.
    weights = np.exp(-np.linspace(-1, 1, 5)**2 / (2 * .65**2))
    sharpen = .6 * 60 * weights[3:].sum() / weights.sum()
    luma = np.dot(low, [.299, .587, .114])
    chroma = (np.array(low) - luma) * .11
    with Image.open(dst) as result:
        assert result.getpixel((3, 510)) == pytest.approx(low + chroma - .6 * 60 * weights[-1] / weights.sum(), abs=1)
        assert result.getpixel((3, 511)) == pytest.approx(low + chroma - sharpen, abs=1)
        assert result.getpixel((3, 512)) == pytest.approx(high + chroma + sharpen, abs=1)


def test_inverted_color_selection_protects_a_signature(tmp_path):
    src, dst = tmp_path / "in.png", tmp_path / "out.png"
    image = Image.new("RGB", (32, 32), "blue")
    ImageDraw.Draw(image).rectangle((10, 10, 21, 21), fill="red")
    image.save(src)
    rr.render(src, None, dict(NEUTRAL, brightness=0, color_mask=True, mask_color="#ff0000",
                              invert=True, grow=-2), dst, {})
    with Image.open(dst) as out:
        assert out.getpixel((10, 12)) == (255, 0, 0)
        assert out.getpixel((8, 12)) == (0, 0, 255)
        assert out.getpixel((7, 12)) == (0, 0, 0)


def test_frozen_reference_matches_different_sources(tmp_path):
    src, ref, out = tmp_path / "src.png", tmp_path / "ref.png", tmp_path / "out.png"
    target = (36, 112, 174)
    Image.new("RGB", (10, 8), target).save(ref)
    settings = dict(NEUTRAL, reference_id="b" * 64)
    for color in ["red", "green"]:
        Image.new("RGB", (25, 50), color).save(src)
        rr.render(src, None, settings, out, {"reference_id": ref})
        with Image.open(out) as result:
            assert result.getpixel((2, 2)) == target


def test_replacement_plate_respects_background_grade_and_subject(tmp_path, monkeypatch):
    from app.services import retouch_models

    src, plate, out = tmp_path / "src.png", tmp_path / "bg.png", tmp_path / "out.png"
    Image.new("RGB", (40, 20), "blue").save(src)
    Image.new("RGB", (40, 20), (200, 20, 40)).save(plate)
    mask = Image.new("L", (40, 20))
    ImageDraw.Draw(mask).rectangle((20, 0, 39, 19), fill=255)
    monkeypatch.setattr(rr, "_verified_path", lambda _: src)
    monkeypatch.setattr(rr, "_runtime", lambda: Image)
    monkeypatch.setattr(retouch_models, "predict", lambda *args: {"subject": mask})
    settings = dict(NEUTRAL, background_id="d" * 64, background_darken=50)
    rr.render(src, None, settings, out, {"background_id": plate})
    with Image.open(out) as result:
        assert result.getpixel((30, 15)) == (0, 0, 255)
        assert result.getpixel((5, 15)) == (100, 10, 20)


def test_isolated_defect_repair_leaves_genuine_edges_intact(tmp_path):
    src, out = tmp_path / "src.png", tmp_path / "out.png"
    original = Image.new("RGB", (40, 20), "white")
    ImageDraw.Draw(original).rectangle((20, 0, 39, 19), fill="black")
    damaged = original.copy()
    damaged.putpixel((8, 6), (0, 0, 0))
    damaged.save(src)
    rr.render(src, None, dict(NEUTRAL, repair=100), out, {})
    with Image.open(out) as result:
        assert result.tobytes() == original.tobytes()
