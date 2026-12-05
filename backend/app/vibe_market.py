"""R167-18 VibeMarket: one place to find paid experiences people offer, built only from what exists (no new kind of sale, no new payment):
  session   a creator's open 1:1 session slots (routes_creator_money, features.creatorSales)
  service   a verified professional's services (routes_services; booked through the normal request, not paid here)
  item      a creator store item (routes_store, features.store)
Each card opens its own screen, which books or pays through its own checkout: payments stay where they are, and OFF while money is OFF.
features.vibeMarket (OFF, per user/place/plan through the config layers) AND the person's own settings.modules.vibeMarket (false = off for them,
always allowed). Every source keeps its own rules: blocks either way, people who are leaving, suspended, adults-only for services and sessions.
A job or a business service belongs in VibeBridge (bg vibeloop3), not here.
  GET /market?kind=session|service|item&q=&minPrice=&maxPrice=&limit=   GET /me/modules/vibeMarket  PUT /me/modules/vibeMarket {on}"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import current_user

router = APIRouter(tags=["vibe-market"])
BASE["features"].setdefault("vibeMarket", False); META["vibeMarket"] = ("reach", "vibeloop3", "normal", [])
SCAN = 300      # rows read per source at most, in a fixed order (sessions and services by seller, items newest first): a sample while it is OFF; before ON, page it in SQL


def mine_off(u: M.User) -> bool: return ((u.settings or {}).get("modules") or {}).get("vibeMarket") is False

def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "vibeMarket") or mine_off(u): raise HTTPException(404, "Not available")

class OwnIn(BaseModel): on: bool

@router.get("/me/modules/vibeMarket")
def own(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    return {"available": bool(feature(db, u, "vibeMarket")), "on": not mine_off(u)}

@router.put("/me/modules/vibeMarket")
def set_own(b: OwnIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A person turns it off (or back on) for themselves. Always allowed, also while the admin has it off."""
    from .private_account import fresh_settings
    me = fresh_settings(db, u); s = dict(me.settings or {})      # the shared lock-and-read-anew, as every settings writer
    s["modules"] = {**(s.get("modules") or {}), "vibeMarket": bool(b.on)}; me.settings = s; db.commit(); return own(me, db)


def _people(db: Session, u: M.User, ids: set) -> dict:
    """The sellers this person may see: not suspended, not leaving, no block either way."""
    from .leaving import gone_for
    from .v2common import blocked_between
    out = {}
    for x in db.scalars(select(M.User).where(M.User.id.in_(ids or {""}))):
        if x.suspended or gone_for(u, x) or (x.id != u.id and blocked_between(db, u.id, x.id)): continue
        out[x.id] = x
    return out

def _sessions(db: Session, u: M.User) -> list[dict]:
    from .realtime import feature
    if not feature(db, u, "creatorSales"): return []
    from . import routes_creator_money as C
    from .adult import is_known_adult
    from . import monetize_eligibility as ME
    rows = db.scalars(select(M.KV).where(M.KV.ns == C.NS, M.KV.key.like("slots:%")).order_by(M.KV.key).limit(SCAN)).all(); now = M.now_ms()
    who = _people(db, u, {r.key.split(":", 1)[1] for r in rows}); out = []
    for r in rows:
        cid = r.key.split(":", 1)[1]; c = who.get(cid)
        if not c or not is_known_adult(c) or C.paused(db, cid) or not ME.eligible(db, c): continue
        for s in r.value or []:
            if s.get("startAt", 0) > now + 3_600_000 and C._slot_state(db, s) == "open":
                out.append({"kind": "session", "id": s["id"], "title": s["title"], "price": int(s["price"]), "minutes": s["minutes"], "at": s["startAt"],
                            "by": {"id": c.id, "handle": c.handle, "name": c.name}, "open": {"screen": "CreatorProfile", "params": {"id": c.id}}})
    return out

def _services(db: Session, u: M.User) -> list[dict]:
    from . import routes_services as SV
    from .adult import is_known_adult
    rows = db.scalars(select(M.KV).where(M.KV.ns == SV.NS).order_by(M.KV.key).limit(SCAN)).all()
    who = _people(db, u, {r.key for r in rows}); out = []
    for r in rows:
        p = who.get(r.key)
        if not p or not is_known_adult(p) or not SV._verified_provider(db, p): continue
        for i in (r.value or {}).get("items", []):
            if i.get("active"): out.append({"kind": "service", "id": i["id"], "title": i["title"], "price": int(i.get("pricePaise") or 0), "minutes": i.get("durationMin"), "mode": i.get("mode"),
                                            "by": {"id": p.id, "handle": p.handle, "name": p.name}, "open": {"screen": "BookService", "params": {"handle": p.handle}}})
    return out

def _items(db: Session, u: M.User, q: str = "") -> list[dict]:
    from .realtime import feature
    from .adult import is_minor
    if not feature(db, u, "store"): return []
    s = select(M.Product).where(M.Product.active.is_(True), M.Product.demo.is_(False))      # demo items never (as the store search)
    if q: s = s.where(M.Product.title.ilike(f"%{q.replace('%', '').replace('_', '')}%"))      # the words asked in SQL: a match beyond the newest 300 is found
    rows = db.scalars(s.order_by(M.Product.at.desc()).limit(SCAN)).all()
    who = {k: x for k, x in _people(db, u, {p.creator_id for p in rows}).items() if not is_minor(x)}      # an under-18 seller's items aren't shown to strangers here
    return [{"kind": "item", "id": p.id, "title": p.title, "price": int(p.price), "picture": p.preview_url, "by": {"id": c.id, "handle": c.handle, "name": c.name},
             "open": {"screen": "ProductView", "params": {"id": p.id}}} for p in rows if (c := who.get(p.creator_id))]

@router.get("/market")
def market(kind: Literal["session", "service", "item"] | None = None, q: str = Query("", max_length=60), minPrice: int = Query(0, ge=0), maxPrice: int | None = Query(None, ge=0),
           limit: int = Query(50, ge=1, le=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    rows = [*(_sessions(db, u) if kind in (None, "session") else []), *(_services(db, u) if kind in (None, "service") else []), *(_items(db, u, q.strip()) if kind in (None, "item") else [])]
    from .leaving import Leaving
    away = Leaving(db, but=u.id).load({x["by"]["id"] for x in rows})      # the leaving rule, asked here where sellers are named (also in _people, per source)
    rows = [x for x in rows if x["by"]["id"] not in away]
    words = q.strip().lower()
    rows = [x for x in rows if x["by"]["id"] != u.id and x["price"] >= minPrice and (maxPrice is None or x["price"] <= maxPrice) and (not words or words in x["title"].lower() or words in (x["by"]["name"] or "").lower())]
    rows.sort(key=lambda x: (x.get("at") or 9e15, x["price"]))      # what has a time comes first, soonest first
    return {"items": rows[:limit], "currency": "INR", "note": "Each one is booked or bought on its own page. Prices are in paise."}
