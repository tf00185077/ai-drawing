"""Local-only Gallery edits. Source files, working copies and receipts stay private."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse
from PIL import Image
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from app.api.publishing import PublishingRoute, require_local_publisher, tx_db
from app.db.models import PublishApproval
from app.db.retouch import RetouchJob as Job, RetouchState as State
from app.schemas.retouch import AssetKind, Digest, Draft, Pin, Preset, Run, Selection, Source, Token
from app.services import publishing_inventory as fs
from app.services import retouch as service, retouch_render as renderer, retouch_runs as runs

_PRIVATE = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}


class RetouchRoute(PublishingRoute):
    def get_route_handler(self):
        original = super().get_route_handler()

        async def handler(request: Request):
            try:
                response = await original(request)
                response.headers.update(_PRIVATE)
                return response
            except fs.FolderError as exc:
                raise HTTPException(409, exc.hint) from exc
            except (OSError, Image.DecompressionBombError, SyntaxError) as exc:
                raise HTTPException(409, "Check the file, available storage and image dimensions.") from exc
            except ValueError as exc:
                raise HTTPException(409, str(exc)) from exc

        return handler


router = APIRouter(prefix="/api/retouch", tags=["retouch"], route_class=RetouchRoute,
                   dependencies=[Depends(require_local_publisher)])


@router.get("/controls")
def controls():
    return renderer.controls()


@router.get("/state")
def state(image_id: int | None = Query(None, gt=0), db=Depends(tx_db)):
    result = dict(presets=service.presets(db), capabilities=renderer.capabilities(), draft=None,
                  source_url=None, working_url=None, pinned_id=None, approved=False)
    query = select(Job).order_by(Job.created_at.desc(), Job.id.desc())
    if image_id is None:
        query = query.where(~Job.run_id.startswith("auto-"), Job.preview.is_(False)).limit(200)
    else:
        from app.services.retouch_folders import working_path
        sha = fs.digest(service.source_path(db, image_id, "original"))
        result.update(source_hash=sha, working_hash=None, pin_token=service.pin_token(db, image_id))
        url = f"/api/retouch/images/{image_id}/source"
        result["source_url"] = f"{url}?expected_hash={sha}"
        result["approved"] = bool(db.get(PublishApproval, image_id))
        working = working_path(db, image_id)
        if working:
            result["working_hash"] = fs.digest(working)
            result["working_url"] = f"{url}?source=working&expected_hash={result['working_hash']}"
        draft = db.get(State, f"draft:{image_id}")
        if draft:
            result["draft"] = dict(revision=draft.revision, **draft.value)
        pin = db.get(State, f"pin:{image_id}")
        if pin:
            result["pinned_id"] = pin.value["job_id"]
        query = query.filter_by(image_id=image_id)
    result["jobs"] = runs.describe(db, list(db.scalars(query)))
    return result


@router.get("/badges")
def badges(ids: str = Query(pattern=r"^[1-9][0-9]{0,17}(,[1-9][0-9]{0,17}){0,499}$"), db=Depends(tx_db)):
    return runs.badges(db, [int(value) for value in ids.split(",")])


@router.post("/selection")
def selection(body: Selection, db=Depends(tx_db)):
    return [dict(image_id=image_id, pin_token=service.pin_token(db, image_id),
                 expected_hash=fs.digest(service.source_path(db, image_id, body.source)))
            for image_id in body.image_ids]


def image_response(path, name=None):
    with Image.open(path, formats=("PNG", "JPEG", "WEBP")) as im:
        if getattr(im, "is_animated", False) or im.width * im.height > 70_000_000:
            raise ValueError("Select one still image up to 70 megapixels.")
        media = Image.MIME[im.format]
    return FileResponse(path, media_type=media, filename=name, content_disposition_type="inline")


@router.get("/images/{image_id}/source")
def source(image_id: int, source: Token = "original", expected_hash: Digest | None = None, db=Depends(tx_db)):
    sha, frozen = service.snapshot(service.source_path(db, image_id, source))
    if expected_hash and sha != expected_hash:
        raise ValueError("Source changed. Reopen the image.")
    return image_response(frozen)


@router.get("/jobs/{job_id}/file")
def version(job_id: Token, db=Depends(tx_db)):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Version not found.")
    path = service.job_path(job)
    return image_response(path, f"retouch-{job.id[:12]}{path.suffix}")


def store_asset(path: Path, kind: str):
    if kind == "lut":
        renderer.validate_lut(path)
    else:
        with Image.open(path, formats=("PNG", "JPEG", "WEBP")) as im:
            if getattr(im, "is_animated", False) or im.width * im.height > 70_000_000:
                raise ValueError("Select one still image up to 70 megapixels.")
            im.load()
    token = fs.digest(path)
    dest = service.storage("assets", kind, token)
    dest.parent.mkdir(exist_ok=True, parents=True)
    os.replace(path, dest)
    return dict(id=token, url=f"/api/retouch/assets/{token}?kind={kind}")


@router.post("/assets")
async def upload(request: Request, kind: AssetKind):
    limit = (16 if kind == "lut" else 96) * 1024 * 1024
    service.space_for(limit)
    with TemporaryDirectory(dir=service.storage()) as scratch:
        path = Path(scratch) / ("asset.cube" if kind == "lut" else "asset")
        with path.open("xb") as destination:
            async for chunk in request.stream():
                if destination.tell() + len(chunk) > limit:
                    raise HTTPException(413, "Asset is too large.")
                destination.write(chunk)
        return await run_in_threadpool(store_asset, path, kind)


@router.get("/assets/{token}")
def asset(token: Token, kind: AssetKind = "mask"):
    key = f"{kind}_id"
    path = service.assets_for({key: token})[key]
    if kind == "lut":
        return FileResponse(path, media_type="application/octet-stream", filename="retouch.cube")
    return image_response(path)


@router.post("/images/{image_id}/mask")
def auto_mask(image_id: int, body: Source, db=Depends(tx_db)):
    service.space_for(0)
    sha, frozen = service.snapshot(service.source_path(db, image_id, body.source))
    if body.expected_hash and sha != body.expected_hash:
        raise ValueError("Source changed. Reopen the image.")
    with TemporaryDirectory(dir=service.storage()) as scratch:
        mask = Path(scratch) / "mask.png"
        renderer.segmentation(frozen, mask)
        return store_asset(mask, "mask")


@router.post("/drafts/{image_id}")
def draft(image_id: int, body: Draft, db=Depends(tx_db)):
    fs.reserve(db)
    sha = fs.digest(service.source_path(db, image_id, body.source))
    if body.expected_hash and sha != body.expected_hash:
        raise ValueError("Source changed. Reopen the image.")
    values = dict(settings=renderer.normalize(body.settings), source=body.source, expected_hash=sha)
    service.assets_for(values["settings"])
    revision = service.put_state(db, f"draft:{image_id}", values, body.revision)
    db.commit()
    return dict(revision=revision, **values)


@router.post("/presets")
def preset(body: Preset, db=Depends(tx_db)):
    fs.reserve(db)
    result = service.save_preset(db, body)
    db.commit()
    return result


@router.post("/runs")
def start(body: Run, request: Request, db=Depends(tx_db)):
    if body.pin:
        # A combined save and pin needs the same permission as the standalone pin.
        from app.main import release_control
        if release_control and release_control.gate.policy:
            gate = release_control.gate
            gate.policy.authorize(Request({**request.scope, "path": "/api/retouch/images/1/pin"}), gate.live())
    fs.reserve(db)
    result = runs.accept(db, body)
    db.commit()
    return result


@router.get("/runs/{run_id}")
def progress(run_id: Token, db=Depends(tx_db)):
    return runs.run_info(db, run_id)


@router.post("/runs/{run_id}/{action}")
def action(run_id: Token, action: Literal["pause", "resume", "cancel", "retry"], db=Depends(tx_db)):
    fs.reserve(db)
    result = runs.change(db, run_id, action)
    db.commit()
    return result


@router.post("/images/{image_id}/pin")
def pin(image_id: int, body: Pin, db=Depends(tx_db)):
    fs.reserve(db)
    if body.pin_token and body.pin_token != service.pin_token(db, image_id):
        raise ValueError("Approval or pinned version changed. Reload before publishing.")
    service.set_pin(db, image_id, body.job_id)
    token = service.pin_token(db, image_id)
    db.commit()
    return {"pinned_id": body.job_id, "pin_token": token}
