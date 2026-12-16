"""Saving without the watermark: free, part of a plan, or paid (owner's yes 16 Dec 2026, "Watermark: on, off or paid"). Release 23; features.cleanSaves, OFF.

Nothing new is kept for what already exists. The limits, plans, prices and packs are the Design maker's (maker.py, tool "clean": free ones for the day and the
month, plans that include it, a price for one, a pack), paid with service credits only (maker_pay.py), so nothing is sold until the owner opens payments.
The unlock is media_rights' own, for one photo or video: once unlocked, saving it again costs nothing.
  POST /posts/{pid}/clean-save {item, payPaise?, idem}   counts one (or pays the price the person saw) and unlocks the file; then GET /posts/{pid}/download?clean=1
  GET, PUT /admin/clean-saves/person/{uid} {rule}        one person: "" as everyone, "free" always without the mark, "closed" never
Who may save at all is unchanged: the creator allows it on the post, and a post whose mark is off has nothing to unlock."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import maker as K, media_rights as MR, models as M
from .db import get_db
from .feature_center import META
from .perms import perm
from .ratelimit import write_limit
from .security import audit

router = APIRouter(tags=["clean-saves"])
WRITE = perm("config")      # as the maker page (maker.WRITE)
META.setdefault("cleanSaves", ("glow", "vibeloop3", "normal", ["mediaDownloads"]))      # OFF: maker.KEYS


def offer(db: Session, u: M.User, pid: str, items: list[dict]) -> dict | None:
    """For the save menu: what one more clean save costs this person, or None when there is nothing to offer."""
    if not any(not i["clean"] for i in items) or not K.tool_on(db, u, "clean") or not MR.ref_ok(db, u, f"{pid}:{items[0]['item']}", MR.SKU["clean"]): return None
    s = K.status(db, u, "clean", M.now_ms())
    return s if s["unlimited"] or s["freeLeft"] or s["credits"] or s["nextPaise"] or s["pack"] else None

class SaveIn(BaseModel): item: int = Field(0, ge=0, le=20); payPaise: int | None = Field(None, ge=1, le=200_000); idem: str = Field(min_length=8, max_length=60)

@router.post("/posts/{pid}/clean-save")
def clean_save(pid: str, b: SaveIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    MR._on(db, u); p = db.get(M.Post, pid); ref = f"{pid}:{b.item}"
    if not p or MR._blocked(db, u, p) or not MR._may_save(db, u, False) or not MR.ref_ok(db, u, ref, MR.SKU["clean"]): raise HTTPException(404, "This can't be saved without the watermark")
    mid = MR.ident(db, ref)
    if not mid: raise HTTPException(409, "This media can't be downloaded")
    if MR.has(db, u, p, b.item, "clean"): return {"ok": True, "clean": None}      # unlocked before: nothing is counted or paid again
    MR.grant(db, u.id, mid, ref, "clean", "save:" + b.idem)      # saved together with the count below, or not at all
    return {"ok": True, "clean": K.use(K.UseIn(tool="clean", payPaise=b.payPaise, idem=b.idem), u, db)}


class PersonIn(BaseModel): rule: Literal["", "free", "closed"]

def _person(db: Session, uid: str) -> M.User:
    if not (t := db.get(M.User, uid[:40])): raise HTTPException(404, "No such person")
    return t

@router.get("/admin/clean-saves/person/{uid}")
def person(uid: str, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    t = _person(db, uid); return {"userId": t.id, "handle": t.handle, "rule": K.person_rule(db, t)}

@router.put("/admin/clean-saves/person/{uid}")
def set_person(uid: str, b: PersonIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    t = _person(db, uid); r = db.get(M.KV, ("clean_person", t.id))
    if b.rule: db.merge(M.KV(ns="clean_person", key=t.id, value={"rule": b.rule}))
    elif r: db.delete(r)
    audit(db, a.handle, "clean_saves.person", f"{t.id} {b.rule or 'as everyone'}"); db.commit(); return {"userId": t.id, "handle": t.handle, "rule": b.rule}
