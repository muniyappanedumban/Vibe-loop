"""VibeMarks (owner 5 Dec 2026, R166): ONE library of LoopVib's own marks (icons/emoji) with VL_* ids, used everywhere, run by the admin.

The library (data/vibemarks.json, mirrored in the app) names every place a mark appears: VL_<CATEGORY>_<NAME>, its category and the
built-in LoopVib icon it shows today (components/Icon.tsx, our own hand-drawn set; no outside icon library anywhere). A row with no
built-in icon shows its text label. Nothing is duplicated: art is uploaded once per id; many ids may share the same built-in icon.

Admin (Design System -> VibeMarks), each change kept as a version:
  GET  /admin/vibemarks                         every id + its draft, live version and history          (perm config read)
  PUT  /admin/vibemarks/{id}  {light, dark?, alt, active?, disabled?}  a DRAFT: images uploaded via /uploads, scanned clean  (config write)
  POST /admin/vibemarks/{id}/publish            makes the draft live; must be a DIFFERENT staff member than the one who drafted it
  POST /admin/vibemarks/{id}/rollback {version} puts an older, already-approved version live again (one person: it was checked before)
  POST /admin/vibemarks/{id}/off                takes the uploaded art off: the built-in icon shows again (one person; safe)
  GET  /vibemarks                               live art per id for the app (only while features.vibeMarks is on)
Every action is audited. features.vibeMarks is OFF: the app then shows exactly today's icons. Turning a mark off NEVER turns its feature off
(feature switches and marks are separate); a missing image falls back to the built-in icon, then to the text label."""
import json, os
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .feature_registry import META
from .db import get_db
from . import models as M
from .security import audit, current_user
from .perms import perm

BASE["features"].setdefault("vibeMarks", False)
META["vibeMarks"] = ("core", "vibeloop6", "normal", [])
router = APIRouter()
with open(os.path.join(os.path.dirname(__file__), "data", "vibemarks.json"), encoding="utf-8") as _f: LIB: list[dict] = json.load(_f)
IDS = {r["id"]: r for r in LIB}
NS, KEEP = "vibemark", 20


class MarkIn(BaseModel):
    light: str = Field(max_length=200); dark: str | None = Field(default=None, max_length=200)
    active: str | None = Field(default=None, max_length=200); disabled: str | None = Field(default=None, max_length=200)
    alt: str = Field(min_length=1, max_length=80)


def _row(db: Session, mid: str) -> M.KV:
    if mid not in IDS: raise HTTPException(404, "No such mark")
    r = db.get(M.KV, (NS, mid))
    if not r: r = M.KV(ns=NS, key=mid, value={"draft": None, "live": None, "history": []}); db.add(r)
    return r


@router.get("/vibemarks")
def live(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "vibeMarks"): return {}
    from sqlalchemy import select
    return {r.key: r.value["live"] for r in db.scalars(select(M.KV).where(M.KV.ns == NS)) if (r.value or {}).get("live")}


@router.get("/admin/vibemarks")
def admin_list(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    from sqlalchemy import select
    have = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS))}
    return {"categories": sorted({r["category"] for r in LIB}), "marks": [{**r, **(have.get(r["id"]) or {"draft": None, "live": None, "history": []})} for r in LIB]}


@router.put("/admin/vibemarks/{mid}")
def draft(mid: str, b: MarkIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    from .motion_cfg import clean_image
    for url in (b.light, b.dark, b.active, b.disabled):
        if url and clean_image(db, url).owner_id != a.id: raise HTTPException(400, "Use images you uploaded yourself")   # published as theirs later
    r = _row(db, mid)
    r.value = {**r.value, "draft": {"light": b.light, "dark": b.dark, "active": b.active, "disabled": b.disabled, "alt": b.alt.strip(), "by": a.id, "at": M.now_ms()}}
    audit(db, a.handle, "vibemark.draft", mid); db.commit(); return r.value


def _go_live(db: Session, r: M.KV, v: dict, a: M.User, what: str):
    from .motion_cfg import clean_image
    from .media_publish import publish
    for url in (v.get("light"), v.get("dark"), v.get("active"), v.get("disabled")):
        if url: mf = clean_image(db, url); publish(db, mf, mf.owner_id)      # the one door that makes a file public, as its uploader (the drafter)
    hist = ([r.value["live"]] if r.value.get("live") else []) + list(r.value.get("history") or [])
    ver = 1 + max([h.get("version", 0) for h in hist] + [0])
    r.value = {**r.value, "live": {**v, "version": ver, "publishedBy": a.id, "publishedAt": M.now_ms()}, "history": hist[:KEEP]}
    audit(db, a.handle, f"vibemark.{what}", f"{r.key} v{ver}"); db.commit(); return r.value


@router.post("/admin/vibemarks/{mid}/publish")
def publish_draft(mid: str, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    r = _row(db, mid); d = r.value.get("draft")
    if not d: raise HTTPException(400, "Nothing drafted")
    if d.get("by") == a.id: raise HTTPException(403, "Another staff member must publish what you drafted")
    _go_live(db, r, {k: v for k, v in d.items() if k not in ("by", "at")} | {"draftedBy": d["by"]}, a, "publish")
    r.value = {**r.value, "draft": None}; db.commit(); return r.value


class Back(BaseModel): version: int = Field(ge=1)


@router.post("/admin/vibemarks/{mid}/rollback")
def rollback(mid: str, b: Back, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    r = _row(db, mid); old = next((h for h in r.value.get("history") or [] if h.get("version") == b.version), None)
    if not old: raise HTTPException(404, "No such version")
    return _go_live(db, r, {k: v for k, v in old.items() if k not in ("version", "publishedBy", "publishedAt")}, a, "rollback")


@router.post("/admin/vibemarks/{mid}/off")
def art_off(mid: str, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    r = _row(db, mid)
    if r.value.get("live"): r.value = {**r.value, "live": None, "history": ([r.value["live"]] + list(r.value.get("history") or []))[:KEEP]}
    audit(db, a.handle, "vibemark.off", mid); db.commit(); return r.value
