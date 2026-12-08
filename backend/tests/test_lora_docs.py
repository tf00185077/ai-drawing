from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from app.config import get_settings


def test_nested_caption_locator_round_trip(client, tmp_path, monkeypatch):
    root = tmp_path / "datasets"
    monkeypatch.setattr(get_settings(), "lora_train_dir", root)
    image = root / "portraits" / "session" / "frame.png"
    image.parent.mkdir(parents=True)
    image.write_bytes(b"image fixture")
    caption = image.with_suffix(".txt")
    caption.write_text("first caption", encoding="utf-8")

    files = client.get("/api/lora-docs/files", params={"folder": "portraits"})
    assert files.status_code == 200
    item, = files.json()["items"]
    assert item == {
        "path": "portraits/session/frame.png",
        "caption_path": "portraits/session/frame.txt",
    }
    endpoint = "/api/lora-docs/caption/"
    read = client.get(endpoint + item["path"])
    assert read.status_code == 200
    assert read.json() == {"path": item["caption_path"], "content": "first caption"}
    assert client.get(endpoint + item["caption_path"]).json() == read.json()
    content = "edited café"
    changed = client.put(endpoint + read.json()["path"], json={"content": content})
    assert changed.status_code == 200
    assert changed.json() == {"path": item["caption_path"], "updated": True}
    assert caption.read_bytes() == content.encode("utf-8")

    download = client.get("/api/lora-docs/download-zip", params={"folder": "portraits"})
    assert download.status_code == 200
    with ZipFile(BytesIO(download.content)) as archive:
        assert set(archive.namelist()) == {"session/frame.png", "session/frame.txt"}
        assert archive.read("session/frame.txt") == caption.read_bytes()

    # Model a native resolution into a similarly named sibling for either file.
    resolve = Path.resolve
    for redirected in (image, caption):
        def resolve_fixture(path, *args, **kwargs):
            if path == redirected:
                return tmp_path / "datasets-archive" / path.name
            return resolve(path, *args, **kwargs)

        with monkeypatch.context() as patch:
            patch.setattr(Path, "resolve", resolve_fixture)
            assert client.get(endpoint + item["path"]).status_code == 400
