"""Finding a Hood: topics, language and words; a welcome for new members; Hoods kept for later (R114 port of 767477828; features.hoodFind, OFF). Regions are routes_town_region's, the activity summary isn't ported.
KV town_meta/<hood> = {tags, language, welcome}; hood_saved/<person> = {ids}. Who may see a Hood is as in GET /towns: an open one, or a member; also never one whose owner is blocked either way, or that removed this person."""
import re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .leaving import blocked_sql
from .realtime import feature
from .security import audit, current_user

router = APIRouter(tags=["hoods"])
BASE["features"].setdefault("hoodFind", False); META["hoodFind"] = ("hush", "vibeloop2", "normal", [])
NS, SAVED, KEEP, TAG = "town_meta", "hood_saved", 200, re.compile(r"[^|,#@<>/\\\"\n]{2,24}")      # words of every script (vowel signs aren't \w)
LANG = Literal["en", "as", "bn", "brx", "doi", "gu", "hi", "kn", "ks", "kok", "mai", "ml", "mni", "mr", "ne", "or", "pa", "sa", "sat", "sd", "ta", "te", "ur"]

def on(u: M.User = Depends(current_user), db: Session = Depends(get_db)) -> M.User:
    if not feature(db, u, "hoodFind"): raise HTTPException(404, "Not available")
    return u

def seen_by(u: M.User):
    mine = select(M.TownMember.town_id).where(M.TownMember.user_id == u.id)
    return and_(M.Town.suspended.is_(False), or_(M.Town.id.in_(mine), and_(M.Town.open.is_(True), blocked_sql(M.Town.owner_id, u.id), M.Town.id.not_in(select(M.TownBan.town_id).where(M.TownBan.user_id == u.id)))))

def saved_ids(db: Session, uid: str) -> list[str]:
    r = db.get(M.KV, (SAVED, uid)); return list((r.value or {}).get("ids") or []) if r else []

def cards(db: Session, u: M.User, ts: list[M.Town]) -> list[dict]:
    ids = [t.id for t in ts]; kept = set(saved_ids(db, u.id))
    n = dict(db.execute(select(M.TownMember.town_id, func.count()).where(M.TownMember.town_id.in_(ids)).group_by(M.TownMember.town_id)).all())
    meta = dict(db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == NS, M.KV.key.in_(ids))).all())
    joined = set(db.scalars(select(M.TownMember.town_id).where(M.TownMember.user_id == u.id, M.TownMember.town_id.in_(ids))))
    return [{"id": t.id, "name": t.name, "about": t.about, "hue": t.hue, "open": t.open, "members": n.get(t.id, 0), "joined": t.id in joined, "saved": t.id in kept,
             "tags": (meta.get(t.id) or {}).get("tags") or [], "language": (meta.get(t.id) or {}).get("language")} for t in ts]

@router.get("/towns/find")
def find(q: str = Query("", max_length=60), tag: str = Query("", max_length=24), lang: LANG | None = None, offset: int = Query(0, ge=0, le=5000), limit: int = Query(30, ge=1, le=50),
         u: M.User = Depends(on), db: Session = Depends(get_db)):
    w = [seen_by(u)]
    if q := q.strip(): w.append(or_(M.Town.name.icontains(q, autoescape=True), M.Town.about.icontains(q, autoescape=True)))
    of = lambda cond: M.Town.id.in_(select(M.KV.key).where(M.KV.ns == NS, cond))      # noqa: E731
    if lang: w.append(of(M.KV.value["language"].as_string() == lang))
    if tag := " ".join(tag.lower().split()): w.append(of(M.KV.value["find"].as_string().contains(f"|{tag}|", autoescape=True)))
    ts = db.scalars(select(M.Town).where(*w).order_by(M.Town.at.desc(), M.Town.id).offset(offset).limit(limit + 1)).all()
    return {"items": cards(db, u, ts[:limit]), "next": offset + limit if len(ts) > limit else None}

class MetaIn(BaseModel):
    tags: list[str] | None = Field(default=None, max_length=8); language: LANG | Literal[""] | None = None; welcome: str | None = Field(default=None, max_length=2000)

@router.put("/towns/{tid}/meta")
def put_meta(tid: str, b: MetaIn, u: M.User = Depends(on), db: Session = Depends(get_db)):
    t = db.get(M.Town, tid); m = db.get(M.TownMember, (tid, u.id))
    if not t or t.suspended or not m: raise HTTPException(404, "Hood not found")
    if m.role not in ("owner", "admin"): raise HTTPException(403, "Only the Hood's owner or admins can change this")
    tags = sorted({" ".join(x.lower().split()) for x in b.tags if x.strip()}) if b.tags is not None else None
    if any(not TAG.fullmatch(x) for x in tags or []): raise HTTPException(400, "A topic has 2 to 24 letters, digits or spaces")
    from .job_board import _clean
    _clean("\n".join([*(tags or []), b.welcome or ""]))
    r = kv_lock(db, NS, tid); v = dict(r.value or {})
    if tags is not None: v["tags"], v["find"] = tags, "|" + "|".join(tags) + "|"
    if b.language is not None: v["language"] = b.language or None
    if b.welcome is not None: v["welcome"] = b.welcome.strip()
    r.value = v; audit(db, u.handle, "town.meta", tid); db.commit(); return {"tags": v.get("tags") or [], "language": v.get("language"), "welcome": v.get("welcome") or ""}

@router.get("/towns/{tid}/welcome")
def welcome(tid: str, u: M.User = Depends(on), db: Session = Depends(get_db)):
    t = db.get(M.Town, tid)
    if not t or t.suspended or not db.get(M.TownMember, (tid, u.id)): raise HTTPException(404, "Hood not found")
    r = db.get(M.KV, (NS, tid)); return {"id": tid, "name": t.name, "welcome": ((r.value if r else None) or {}).get("welcome") or "", "rules": t.rules}

@router.get("/me/saved-hoods")
def saved(u: M.User = Depends(on), db: Session = Depends(get_db)):
    ids = saved_ids(db, u.id); ts = {t.id: t for t in db.scalars(select(M.Town).where(M.Town.id.in_(ids), seen_by(u)))}
    return {"items": cards(db, u, [ts[i] for i in ids if i in ts])}

@router.post("/me/saved-hoods/{tid}")
def save(tid: str, u: M.User = Depends(on), db: Session = Depends(get_db)):
    if not db.scalar(select(M.Town.id).where(M.Town.id == tid, seen_by(u))): raise HTTPException(404, "Hood not found")
    r = kv_lock(db, SAVED, u.id); ids = [x for x in (r.value or {}).get("ids") or [] if x != tid]
    if len(ids) >= KEEP: raise HTTPException(409, f"Up to {KEEP} saved Hoods")
    r.value = {"ids": [tid, *ids]}; db.commit(); return {"saved": True}

@router.delete("/me/saved-hoods/{tid}")
def unsave(tid: str, u: M.User = Depends(on), db: Session = Depends(get_db)):
    r = kv_lock(db, SAVED, u.id); r.value = {"ids": [x for x in (r.value or {}).get("ids") or [] if x != tid]}; db.commit(); return {"saved": False}


# ---- Town identity (gap L1250 "Town Identity - community logo and theme"; tab vibeloop6). features.townIdentity, OFF. ----
# A Hood's owner or admins give it a logo, a cover picture and an accent colour, kept in the same Hood meta (NS). The pictures must be
# the editor's own uploads that passed the safety scan; they are made public through the one door (media_publish.publish), as the
# Hood shows them to everyone who can see the Hood. With the switch OFF, nothing new can be set and GET answers {} (today's look).
from .config_resolver import BASE as _BASE
from .feature_registry import META as _META
_BASE["features"].setdefault("townIdentity", False)
_META["townIdentity"] = ("glow", "vibeloop6", "normal", [])

class IdentityIn(BaseModel):
    logo: str | None = Field(default=None, max_length=120, pattern=r"^/media/[\w.-]+$")
    cover: str | None = Field(default=None, max_length=120, pattern=r"^/media/[\w.-]+$")
    accent: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")

def _identity_on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return bool(feature(db, u, "townIdentity"))

@router.get("/towns/{tid}/identity")
def get_identity(tid: str, u: M.User = Depends(on), db: Session = Depends(get_db)):
    t = db.get(M.Town, tid)
    if not t or t.suspended: raise HTTPException(404, "Hood not found")
    if not t.open and not db.get(M.TownMember, (tid, u.id)): raise HTTPException(404, "Hood not found")
    if not _identity_on(db, u): return {}
    r = db.get(M.KV, (NS, tid)); v = (r.value if r else None) or {}
    return {k: v.get(k) for k in ("logo", "cover", "accent") if v.get(k)}

@router.put("/towns/{tid}/identity")
def put_identity(tid: str, b: IdentityIn, u: M.User = Depends(on), db: Session = Depends(get_db)):
    if not _identity_on(db, u): raise HTTPException(404, "Not available")
    t = db.get(M.Town, tid); m = db.get(M.TownMember, (tid, u.id))
    if not t or t.suspended or not m: raise HTTPException(404, "Hood not found")
    if m.role not in ("owner", "admin"): raise HTTPException(403, "Only the Hood's owner or admins can change this")
    from .motion_cfg import clean_image
    from .media_publish import publish
    for url in (b.logo, b.cover):
        if url:
            mf = clean_image(db, url)
            if mf.owner_id != u.id: raise HTTPException(400, "Use a picture you uploaded yourself")
            publish(db, mf, u.id)
    r = kv_lock(db, NS, tid); v = dict(r.value or {})
    for k in ("logo", "cover", "accent"):
        if k in b.model_fields_set: v[k] = getattr(b, k) or None     # null takes it away: today's look again
    r.value = v; audit(db, u.handle, "town.identity", tid); db.commit()
    return {k: v.get(k) for k in ("logo", "cover", "accent") if v.get(k)}
