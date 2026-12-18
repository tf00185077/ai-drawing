"""Local owner controls for the existing publishing inventory."""
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.api.publishing import PublishingRoute, require_local_publisher, tx_db
from app.api.publishing_folders import _private
from app.schemas.retouch import Token
from app.services import retouch_folders as folders

router = APIRouter(prefix="/api/retouch", tags=["retouch"], route_class=PublishingRoute,
                   dependencies=[Depends(require_local_publisher), Depends(_private)])


class Policy(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    enabled: bool
    preset_id: Token | None = None
    preset_revision: int | None = Field(None, ge=1)
    revision: int = Field(ge=0)
    inherit: bool = False
    include_ready: bool = False


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(pattern="^[a-f0-9]{64}$")
    action: Literal["use_working", "retouch", "retry", "reset"]


@router.get("/folders")
def inventory(batch_id: int | None = Query(None, ge=0, lt=2**63), db: Session = Depends(tx_db)):
    return folders.view(db, batch_id)


@router.post("/folders/preview")
def preview(body: Policy, batch_id: int | None = Query(None, ge=0, lt=2**63), db: Session = Depends(tx_db)):
    return folders.view(db, batch_id, body.model_dump())


@router.post("/folders")
def select(body: Policy, batch_id: int | None = Query(None, ge=0, lt=2**63), db: Session = Depends(tx_db)):
    folders.set_policy(db, batch_id, body.model_dump())
    return folders.view(db, batch_id)


@router.post("/folders/action")
def decide(body: Decision, db: Session = Depends(tx_db)):
    folders.apply_action(db, body.key, body.action)
    return {"ok": True}
