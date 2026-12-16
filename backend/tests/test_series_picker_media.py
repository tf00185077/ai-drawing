"""Page-local previews and original identity for the Discord picker."""

from io import BytesIO
from pathlib import Path

import pytest
from fastapi import HTTPException
from PIL import Image, PngImagePlugin

from app.db import database
from app.db.models import GeneratedImage
from app.services import series_picker_media as media
from .test_recipe_admission import recipe_generation
from .test_series_runs import _generate, _request, _run, _start, series, series_runtime


def _png(color):
    output = BytesIO()
    metadata = PngImagePlugin.PngInfo()
    metadata.add_text("prompt", "private source metadata")
    Image.new("RGB", (512, 640), color).save(output, "PNG", pnginfo=metadata)
    return output.getvalue()


def test_picker_sheet_reads_only_the_requested_tiles_and_reuses_them(client, series, monkeypatch):
    run = _start(client, _request(client, ids=None, images_per_group=200))
    for color in ("red", "green", "blue"):
        series.content = _png(color)
        _generate(series)
    rows = _run(client)["items"]
    opened = []
    read_bytes = Path.read_bytes

    def read(path):
        opened.append(path.stem)
        return read_bytes(path)

    monkeypatch.setattr(Path, "read_bytes", read)
    with database.SessionLocal() as db:
        data = media.sheet(db, run["id"], [2, 0, 199])
        assert b"private source metadata" not in data
        with Image.open(BytesIO(data)) as preview:
            assert preview.format == "JPEG"
            assert preview.getpixel((preview.width // 6, preview.height // 2))[2] > 240
            assert preview.getpixel((preview.width // 2, preview.height // 2))[0] > 240
        media.sheet(db, run["id"], [0, 2])
        assert opened == [rows[i]["job_id"] for i in (2, 0)]
        assert media.original(db, run["id"], 2) == series.content
        assert opened[-1] == rows[2]["job_id"]


def test_picker_never_serves_unverified_or_relinked_originals(client, series, tmp_path):
    run = _start(client)
    for _ in range(2):
        series.content = _png("red")
        _generate(series)
    rows = _run(client)["items"]
    with database.SessionLocal() as db:
        media.sheet(db, run["id"], [0, 1])
        path = tmp_path / "originals" / "series" / (rows[0]["job_id"] + ".png")
        path.write_bytes(_png("blue"))
        db.get(GeneratedImage, rows[1]["image_id"]).job_id = rows[0]["job_id"]
        db.commit()
        with Image.open(BytesIO(media.sheet(db, run["id"], [0, 1]))) as preview:
            # Neither a cached source nor a replacement can appear on a broken tile.
            for x in (preview.width // 6, preview.width // 2):
                red, _, blue = preview.getpixel((x, preview.height // 2))
                assert abs(red - blue) < 50
        for position in (0, 1, 2):
            with pytest.raises(HTTPException) as exc:
                media.original(db, run["id"], position)
            assert exc.value.detail["code"] == "series_original_unavailable"


def test_picker_eligibility_uses_no_files_and_save_checks_only_selected_originals(client, series, monkeypatch):
    run = _start(client)
    _generate(series)
    _generate(series)
    rows = _run(client)["items"]
    paths = []
    local_path = media._artifact_local_path

    def resolve(relative):
        path = local_path(relative)
        paths.append(Path(path))
        return path

    monkeypatch.setattr(media, "_artifact_local_path", resolve)
    with database.SessionLocal() as db:
        assert media.eligible(db, run["id"]) == {n: row["image_id"] for n, row in enumerate(rows)}
        assert not paths
        media.verify(db, run["id"], [1])
        assert [path.stem for path in paths] == [rows[1]["job_id"]]
        paths[0].write_bytes(_png("blue"))
        with pytest.raises(HTTPException) as exc:
            media.verify(db, run["id"], [0, 1])
        assert exc.value.detail["code"] == "series_original_unavailable"
