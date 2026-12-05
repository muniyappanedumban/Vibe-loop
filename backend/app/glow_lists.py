"""Glow lists (tab vibeloop7, Glow gaps batch 1). Each has its own switch, all OFF. Reads only: no new table or KV, so nothing to erase or export.

  GET /glow/festival?state=      L1326 Festival Flow: Drops of the festival live now in the state the person PICKS (the festival theme
                                 campaigns staff schedule, config_resolver.active_campaign). Tag = the campaign key. features.festivalFlow
  GET /glow/foodie?state=        L996 Foodie Streets: food Drops most viewed by people of the picked state (regional_trends.compute). features.foodieStreets
  GET /glow/desi?state=&lang=    L991 Desi Vibes: Drops most viewed by people of the picked state, in the picked language (text_lang, from the words). features.desiVibes
  GET /glow/most?by=saved|discussed&days=   L1591 Most Saved / Most Discussed: counted in different people, at least MIN_VIEWERS. features.mostLists
  GET /glow/look?emoji=          L1571 search by emoji. features.lookSearch (colour and mood: colour_search.py G16, not repeated here)

The state is the one the person picks (query) or the home state they set by hand (/me/region); never a position. Every Drop shown passes
routes_feed.viewable_posts for the viewer (blocks, private accounts, circles, hidden, scheduled), then content preferences."""
import re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user
from .config_resolver import BASE
from .feature_registry import META

router = APIRouter(tags=["glow-lists"])
SWITCHES = ("festivalFlow", "foodieStreets", "mostLists", "lookSearch", "desiVibes")
for _k in SWITCHES:
    BASE["features"].setdefault(_k, False); META[_k] = ("glow", "vibeloop7", "normal", [])
FOOD = {"food", "foodie", "streetfood", "recipe", "recipes", "cooking", "biryani", "dosa", "chai", "homekitchen"}
PAGE, SCAN = 20, 400

def _on(db: Session, u: M.User, k: str):
    from .realtime import feature
    if feature(db, u, k) is not True: raise HTTPException(404, "Not found")

def _state(db: Session, u: M.User, state: str | None) -> str | None:
    from .geo_india import STATES
    st = (state or u.state or "").strip().upper() or None
    if st and st not in {s[0] for s in STATES}: raise HTTPException(400, "Unknown state")
    return st

def _show(db: Session, u: M.User, ids: list[str], n: int = PAGE) -> list[dict]:
    """In the given order, only what this viewer may see and has not hidden."""
    from .routes_feed import viewable_posts
    from .content_prefs import active, post_blocked
    from .serial import posts_json
    ok = viewable_posts(db, ids, u); prefs = active(db, u, "glow")
    by = {p.id: p for p in db.scalars(select(M.Post).where(M.Post.id.in_(ok)))} if ok else {}
    keep = [by[i] for i in dict.fromkeys(ids) if i in by and not post_blocked(prefs, by[i])][:n]
    return posts_json(db, keep, u)

def _tags(p: M.Post) -> set[str]: return {str(t).strip().lstrip("#").lower() for t in (p.tags or []) if isinstance(t, str)}

def festival_now(db: Session, state: str, now: int | None = None) -> dict | None:
    from . import config_resolver as R
    camps = (R.kv(db, "appcfg", "themeCampaigns") or {}).get("items", [])
    return R.active_campaign(camps, R.zone_for("IN", R.zones(db), state), now)

def festival_tag(c: dict) -> str: return re.sub(r"[^a-z0-9]", "", str(c.get("key", "")).lower())

@router.get("/glow/festival")
def festival(state: str | None = Query(None, max_length=4), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "festivalFlow"); st = _state(db, u, state)
    if not st: return {"state": None, "festival": None, "items": [], "note": "Pick a state"}
    c = festival_now(db, st)
    if not c: return {"state": st, "festival": None, "items": []}
    from .regional_trends import compute
    from .routes_search2 import tag_posts
    tag = festival_tag(c); local = [x["postId"] for x in compute(db, 72, st, None, 50)["posts"]]
    rows = {p.id: p for p in db.scalars(select(M.Post).where(M.Post.id.in_(local)))} if local else {}
    ids = [i for i in local if i in rows and tag in _tags(rows[i])] + [p.id for p in tag_posts(db, u, tag, PAGE)]
    return {"state": st, "festival": {"key": c["key"], "name": c.get("name") or c["key"], "tag": tag, "endAt": c["endAt"]}, "items": _show(db, u, ids)}

@router.get("/glow/foodie")
def foodie(state: str | None = Query(None, max_length=4), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "foodieStreets"); st = _state(db, u, state)
    if not st: return {"state": None, "items": [], "note": "Pick a state"}
    from .regional_trends import compute
    top = [x["postId"] for x in compute(db, 168, st, None, 100)["posts"]]
    rows = {p.id: p for p in db.scalars(select(M.Post).where(M.Post.id.in_(top)))} if top else {}
    ids = [i for i in top if i in rows and (rows[i].interest == "Food" or _tags(rows[i]) & FOOD)]
    return {"state": st, "items": _show(db, u, ids)}

@router.get("/glow/desi")
def desi(state: str | None = Query(None, max_length=4), lang: str | None = Query(None, max_length=3), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "desiVibes"); st = _state(db, u, state)
    from .text_lang import LANGS, language
    if lang and lang not in LANGS: raise HTTPException(400, "Unknown language")
    if not st: return {"state": None, "lang": lang, "items": [], "note": "Pick a state"}
    from .regional_trends import compute
    top = [x["postId"] for x in compute(db, 168, st, None, 100)["posts"]]
    rows = {p.id: p for p in db.scalars(select(M.Post).where(M.Post.id.in_(top)))} if top else {}
    ids = [i for i in top if i in rows and (not lang or language(rows[i].text) == lang)]
    return {"state": st, "lang": lang, "langs": LANGS, "items": _show(db, u, ids)}

@router.get("/glow/most")
def most(by: Literal["saved", "discussed"] = "saved", days: int = Query(7, ge=1, le=30), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "mostLists")
    from .regional_trends import MIN_VIEWERS
    from .private_account import private_rows
    from .leaving import LIST
    since = M.now_ms() - days * 86_400_000
    if by == "saved": who, pid, q = M.Edge.user_id, M.Edge.target, select(M.Edge.target, func.count(func.distinct(M.Edge.user_id))).where(M.Edge.kind == "save", M.Edge.at >= since)
    else: who, pid, q = M.Comment.by, M.Comment.post_id, select(M.Comment.post_id, func.count(func.distinct(M.Comment.by))).where(M.Comment.held == False, M.Comment.at >= since)  # noqa: E712
    n = func.count(func.distinct(who))
    pub = select(M.Post.id).join(M.User, M.User.id == M.Post.author_id).where(M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.audience == "public",  # noqa: E712
                                                                             ~func.coalesce(private_rows(), False), M.Post.author_id.not_in(select(M.KV.key).where(M.KV.ns == LIST)))
    rows = db.execute(q.where(pid.in_(pub)).group_by(pid).having(n >= MIN_VIEWERS).order_by(n.desc(), pid).limit(60)).all()
    count = {i: c for i, c in rows}; items = _show(db, u, [i for i, _ in rows])
    return {"by": by, "days": days, "items": [{**p, "people": count.get(p["id"])} for p in items]}

@router.get("/glow/look")
def look(emoji: str = Query(..., min_length=1, max_length=8), cursor: int = Query(0, ge=0), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "lookSearch")
    emoji = emoji.strip()
    if not emoji or any(c.isalnum() or c.isspace() for c in emoji): raise HTTPException(400, "Only an emoji")
    from .routes_search2 import open_to
    from .leaving import away_sql
    q = select(M.Post).where(M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.audience == "public", M.Post.author_id.in_(open_to(u)), away_sql(M.Post.author_id, u.id),  # noqa: E712
                             M.Post.text.contains(emoji, autoescape=True))
    if cursor: q = q.where(M.Post.at < cursor)
    rows = list(db.scalars(q.order_by(M.Post.at.desc()).limit(SCAN)))
    items = _show(db, u, [p.id for p in rows]); at = {p.id: p.at for p in rows}
    return {"items": items, "next": at[items[-1]["id"]] if len(items) == PAGE else None}
