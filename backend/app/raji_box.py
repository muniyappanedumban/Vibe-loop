"""RAJI on its own private computer (owner via vibeloop4, 21 Dec): ONLY the switch and the admin side. features.rajiOwnComputer OFF.
The paid server it would run on needs the owner's separate, named yes, so `ready` stays False here and nothing is started or billed.
GET/PUT /admin/rji/own-computer (config): limits staff set in advance (minutes per task, tasks per person a day, who may use it)."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .security import audit

BASE["features"].setdefault("rajiOwnComputer", False); META["rajiOwnComputer"] = ("core", "vibeloop10", "high", ["rji"])
router = APIRouter(tags=["rji"])
NS, KEY = "rji", "ownComputer"
DEFAULTS = {"minutesPerTask": 10, "tasksPerDay": 3, "who": "owner", "server": None}


def config(db: Session) -> dict:
    r = db.get(M.KV, (NS, KEY)); return {**DEFAULTS, **((r.value if r else None) or {})}


class CfgIn(BaseModel):
    minutesPerTask: int | None = Field(None, ge=1, le=120); tasksPerDay: int | None = Field(None, ge=0, le=100)
    who: str | None = Field(None, pattern="^(owner|staff|named|plan)$")


@router.get("/admin/rji/own-computer")
def get_cfg(db: Session = Depends(get_db), _=Depends(perm("config.read"))):
    return {**config(db), "ready": False, "note": "Only the settings. No server is set up: running RAJI on its own computer needs the owner's yes for a paid server."}


@router.put("/admin/rji/own-computer")
def put_cfg(b: CfgIn, db: Session = Depends(get_db), staff: M.User = Depends(perm("config"))):
    row = kv_lock(db, NS, KEY, {}); v = {**(row.value or {}), **b.model_dump(exclude_none=True)}; row.value = v
    audit(db, staff.handle, "rji.own_computer", str(b.model_dump(exclude_none=True))); db.commit(); return {**config(db), "ready": False}
