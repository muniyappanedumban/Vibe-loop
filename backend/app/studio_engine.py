"""The Studio video engine under staff control (owner 28 Dec): the admin Studio page shows the FFmpeg path in use and whether it answers,
and staff can set the path (default /usr/bin/ffmpeg, as production's compose has it). "No engine installed" is said only when it truly fails.
No switch: it is a staff setting (perm config), nothing people see. The path is kept in KV studio_engine/path; every queue worker takes it at its next tick."""
import os
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from . import studio_ffmpeg as SF
from .db import get_db
from .perms import perm
from .security import audit

router = APIRouter(tags=["studio-engine"])
NS, KEY = "studio_engine", "path"


def state() -> dict:
    b = SF.binary(); ok, why = SF.answers(b)
    return {"set": SF.SET.get("path") or "", "env": os.environ.get("STUDIO_FFMPEG") or "", "default": SF.DEFAULT_PATH, "inUse": b, "answers": ok, "version": why if ok else None, "why": None if ok else why}


@router.get("/admin/studio/engine")
def get_engine(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    SF.sync(db); return state()


class EngineIn(BaseModel): path: str = Field(default="", max_length=300)


@router.put("/admin/studio/engine")
def set_engine(b: EngineIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    """An empty path goes back to the server's own STUDIO_FFMPEG. A path is taken only when FFmpeg truly answers there."""
    p = b.path.strip()
    if p:
        if not os.path.isabs(p) or any(ch in p for ch in "\n\r\0"): raise HTTPException(422, "Give the whole path, from /")
        ok, why = SF.answers(p)
        if not ok: raise HTTPException(422, f"Not taken: {why}")
    r = db.get(M.KV, (NS, KEY), with_for_update=True); was = (r.value or {}).get("path") if r else None
    if r: r.value = {"path": p or None}
    else: db.add(M.KV(ns=NS, key=KEY, value={"path": p or None}))
    SF.SET["path"] = p or None; SF.install(again=True)
    audit(db, a.handle, "studio.engine", p or "(server default)", before=was, after=p or None); db.commit()
    return state()
