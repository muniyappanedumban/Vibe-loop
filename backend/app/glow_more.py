"""Glow ideas (owner 21 Dec "all ok", preview DKUGhKpF), each behind its own switch, all OFF, admin main + per-person:
  streetOfDay  GET /glow/street-of-day?lat&lng     the most-seen public post of the last day within about 5 km
  thenNow      GET /me/then-now?lat&lng            MY oldest and newest post at this spot (about 1 km), side by side
  photoWalk    GET /glow/photo-walk?lat&lng        public photo posts within about 2 km, put in walking order (nearest next)
  draftSync    GET/PUT/DELETE /me/glow-drafts       my unfinished posts kept on the server, so a second phone can carry on (at most 10)
  localHero    POST /users/{uid}/local-hero {note}  thank a person who helps the neighbourhood; once a month per pair; GET counts
Only posts the asker may see are returned (viewable_posts). No outside service."""
import math, time
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user
from .config_resolver import BASE as _BASE
from .feature_registry import META as _META

router = APIRouter(tags=["glow-more"])
for _k in ("streetOfDay", "thenNow", "photoWalk", "draftSync", "localHero"):
    _BASE["features"].setdefault(_k, False); _META[_k] = ("glow", "vibeloop3", "normal", [])
DAY = 86_400_000


def _on(db, u, k):
    from .realtime import feature
    if feature(db, u, k) is not True: raise HTTPException(404, "Not available")


def _near(db, lat, lng, deg, *extra):
    return select(M.Post).where(M.Post.lat.between(lat - deg, lat + deg), M.Post.lng.between(lng - deg, lng + deg), M.Post.hidden == False, *extra)  # noqa: E712


def _cards(db, u, rows):
    from .routes_feed import viewable_posts
    from .serial import post_json
    ok = viewable_posts(db, [p.id for p in rows], u) if rows else set()
    return [post_json(db, p, u) for p in rows if p.id in ok]


@router.get("/glow/street-of-day")
def street_of_day(lat: float = Query(ge=-90, le=90), lng: float = Query(ge=-180, le=180), db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u, "streetOfDay")
    rows = db.scalars(_near(db, lat, lng, 0.05, M.Post.audience == "public", M.Post.at >= int(time.time() * 1000) - DAY).order_by(M.Post.views.desc(), M.Post.at.desc()).limit(10)).all()
    return {"post": (_cards(db, u, rows) or [None])[0]}


@router.get("/me/then-now")
def then_now(lat: float = Query(ge=-90, le=90), lng: float = Query(ge=-180, le=180), db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u, "thenNow")
    q = _near(db, lat, lng, 0.01, M.Post.author_id == u.id)
    a = db.scalars(q.order_by(M.Post.at).limit(1)).first(); b = db.scalars(q.order_by(M.Post.at.desc()).limit(1)).first()
    if not a or a.id == b.id: return {"then": None, "now": None}
    from .serial import post_json
    return {"then": post_json(db, a, u), "now": post_json(db, b, u), "days": (b.at - a.at) // DAY}


@router.get("/glow/photo-walk")
def photo_walk(lat: float = Query(ge=-90, le=90), lng: float = Query(ge=-180, le=180), db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u, "photoWalk")
    rows = db.scalars(_near(db, lat, lng, 0.02, M.Post.audience == "public", M.Post.media_url.is_not(None)).order_by(M.Post.at.desc()).limit(40)).all()
    left, here, out = list(rows), (lat, lng), []
    while left and len(out) < 12:
        p = min(left, key=lambda p: math.hypot(p.lat - here[0], (p.lng - here[1]) * math.cos(math.radians(lat))))
        left.remove(p); out.append(p); here = (p.lat, p.lng)
    cards = _cards(db, u, out)
    return {"stops": [{"lat": c.get("lat"), "lng": c.get("lng"), "post": c} for c in cards]}


class DraftIn(BaseModel):
    id: str = Field(min_length=1, max_length=40); text: str = Field(default="", max_length=5000); canvas: dict = Field(default_factory=dict)


def _drafts(db, u):
    return db.get(M.KV, ("glow_drafts", u.id))


@router.get("/me/glow-drafts")
def drafts(db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u, "draftSync"); r = _drafts(db, u); return {"items": r.value.get("items", []) if r else []}


@router.put("/me/glow-drafts")
def save_draft(b: DraftIn, db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u, "draftSync")
    import json
    if len(json.dumps(b.canvas)) > 20_000: raise HTTPException(413, "Draft too large")
    r = _drafts(db, u); items = [d for d in (r.value.get("items", []) if r else []) if d["id"] != b.id]
    items = ([{"id": b.id, "text": b.text, "canvas": b.canvas, "at": int(time.time() * 1000)}] + items)[:10]
    if r: r.value = {"items": items}
    else: db.add(M.KV(ns="glow_drafts", key=u.id, value={"items": items}))
    db.commit(); return {"items": items}


@router.delete("/me/glow-drafts/{did}")
def drop_draft(did: str, db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u, "draftSync"); r = _drafts(db, u)
    if r: r.value = {"items": [d for d in r.value.get("items", []) if d["id"] != did]}; db.commit()
    return {"ok": True}


class HeroIn(BaseModel):
    note: str = Field(default="", max_length=140)


@router.post("/users/{uid}/local-hero")
def local_hero(uid: str, b: HeroIn, db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u, "localHero")
    if uid == u.id or not db.get(M.User, uid): raise HTTPException(400, "Choose another person")
    blocked = db.scalar(select(M.Edge).where(M.Edge.kind == "block", ((M.Edge.user_id == u.id) & (M.Edge.target == uid)) | ((M.Edge.user_id == uid) & (M.Edge.target == u.id))).limit(1))
    if blocked: raise HTTPException(404, "Not found")
    month = time.strftime("%Y-%m"); r = db.get(M.KV, ("local_hero", uid)); v = dict(r.value) if r else {}
    by = v.get(month, [])
    if u.id in [x["by"] for x in by]: raise HTTPException(409, "Already thanked this month")
    v[month] = by + [{"by": u.id, "note": b.note, "at": int(time.time() * 1000)}]
    if r: r.value = v
    else: db.add(M.KV(ns="local_hero", key=uid, value=v))
    db.commit(); return {"month": len(v[month])}


@router.get("/users/{uid}/local-hero")
def hero_count(uid: str, db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u, "localHero"); r = db.get(M.KV, ("local_hero", uid)); v = r.value if r else {}
    return {"month": len(v.get(time.strftime("%Y-%m"), [])), "total": sum(len(x) for x in v.values())}
