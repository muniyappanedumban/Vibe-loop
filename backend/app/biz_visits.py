"""QR to shop visits (owner's yes 16 Dec; beside routes_ad_qr.py, which opens an ad's website, and biz_stamps.py). features.bizQrVisits, OFF.

A code on the counter. The customer scans it, their phone ASKS, and only a yes counts. They say themselves which ad or post brought them, or "no ad":
nothing is looked up about where they were or what they tapped. The shop sees numbers per ad, never a person. One count per person, shop and day: to
hold that, a keyed hash of (person, shop, day) is kept until the day is over; it can't be read back to a person from the table.
KV "shopvisit": code:{shop}:{code} = {name, at}; n:{shop}:{day} = {by: {adId|none: n}}; admin = {codes, oncePerDay}. KV "shopvisit_d": {day}:{hash}.
  GET /me/shop-visits   POST /me/shop-visits/codes {name}   DELETE /me/shop-visits/codes/{code}
  GET /shop-visits/{code}   POST /shop-visits/{code} {from}      GET/PUT /admin/shop-visits"""
import datetime as dt, secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from . import models as M
from .biz_tools import IST, _on, is_business
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .hmac_keys import mac
from .kvutil import kv_lock
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

BASE["features"].setdefault("bizQrVisits", False); META["bizQrVisits"] = ("business", "vibeloop8", "normal", ["loopvibBusiness"])
BASE["features"].setdefault("bizSetupReview", False); META["bizSetupReview"] = ("business", "vibeloop8", "normal", ["loopvibBusiness"])  # UX: Edit links on the last setup page
router = APIRouter(tags=["business"])
NS = "shopvisit"; SEEN = "shopvisit_d"; ADMIN = {"codes": 5, "oncePerDay": True}


def cfg(db: Session) -> dict:
    r = db.get(M.KV, (NS, "admin")); return {**ADMIN, **((r.value if r else None) or {})}

def _need(db: Session, u: M.User, shop: bool = True) -> None:
    if not _on(db, u, "bizQrVisits"): raise HTTPException(404, "Not available")
    if shop and not is_business(db, u.id): raise HTTPException(403, "Shop visits are for business accounts")

def _day(back: int = 0) -> str: return (dt.datetime.now(IST) - dt.timedelta(days=back)).strftime("%Y%m%d")

def sources(db: Session, shop: str) -> list[dict]:
    """What the customer can pick: the shop's newest running ads and its newest public posts."""
    from . import models_ads as A
    adv = db.scalar(select(A.Advertiser.id).where(A.Advertiser.owner_id == shop).limit(1))
    ads = db.scalars(select(A.Campaign).where(A.Campaign.advertiser_id == adv, A.Campaign.status.in_(("approved", "active"))).order_by(A.Campaign.id.desc()).limit(5)) if adv else []
    posts = db.scalars(select(M.Post).where(M.Post.author_id == shop, M.Post.audience == "public", M.Post.hidden.is_(False), M.Post.text != "").order_by(M.Post.at.desc()).limit(3))
    return [{"id": c.id, "name": c.name} for c in ads] + [{"id": p.id, "name": " ".join(p.text.split())[:40]} for p in posts]

def _codes(db: Session, shop: str) -> list[dict]:
    return sorted(({"code": r.key.split(":")[2], "name": (r.value or {}).get("name") or "", "at": (r.value or {}).get("at") or 0} for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"code:{shop}:", autoescape=True)))), key=lambda x: x["at"])

@router.get("/me/shop-visits")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); by: dict = {}
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_([f"n:{u.id}:{_day(i)}" for i in range(7)]))):
        for k, x in ((r.value or {}).get("by") or {}).items(): by[k] = [by.get(k, [0])[0] + int(x["n"]), x["name"]]
    return {"codes": [{**c, "link": f"loopvib://open/ShopVisit?code={c['code']}"} for c in _codes(db, u.id)], "most": cfg(db)["codes"],
            "week": sorted(({"id": k, "name": v[1], "visits": v[0]} for k, v in by.items()), key=lambda x: (x["id"] == "none", -x["visits"])), "note": "Only counts. No names."}

class NameIn(BaseModel): name: str = Field(default="Counter", min_length=1, max_length=30)

@router.post("/me/shop-visits/codes")
def make(b: NameIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    _need(db, u); kv_lock(db, NS, f"lock:{u.id}"); most = cfg(db)["codes"]
    if len(_codes(db, u.id)) >= most: raise HTTPException(409, f"At most {most} codes for one shop")
    db.add(M.KV(ns=NS, key=f"code:{u.id}:{secrets.token_hex(6)}", value={"name": " ".join(b.name.split()) or "Counter", "at": M.now_ms()})); audit(db, u.handle, "shopvisit.code", b.name); db.commit(); return mine(u, db)

@router.delete("/me/shop-visits/codes/{code}")
def drop(code: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, f"code:{u.id}:{code[:12]}"))
    if r: db.delete(r); db.commit()
    return mine(u, db)

# ---------- the customer ----------
def _shop(db: Session, u: M.User, code: str) -> M.User:
    from .leaving import gone_for
    from .v2common import blocked_between
    _need(db, u, shop=False)
    r = db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like(f"code:%:{code}")).limit(1)).first() if code.isalnum() and len(code) == 12 else None
    s = db.get(M.User, r.key.split(":")[1]) if r else None
    if not s or s.suspended or s.id == u.id or gone_for(u, s) or blocked_between(db, u.id, s.id) or not _on(db, s, "bizQrVisits") or not is_business(db, s.id): raise HTTPException(404, "This code doesn't work any more")
    return s

def _mark(u: str, shop: str) -> str: return f"{_day()}:" + mac("shopvisit", f"{_day()}:{shop}:{u}".encode(), 40)

@router.get("/shop-visits/{code}")
def see(code: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Looking counts nothing."""
    s = _shop(db, u, code); return {"shop": {"id": s.id, "name": s.name or s.handle}, "from": sources(db, s.id), "counted": cfg(db)["oncePerDay"] and db.get(M.KV, (SEEN, _mark(u.id, s.id))) is not None}

class YesIn(BaseModel): from_: str = Field(default="none", alias="from", max_length=40)

@router.post("/shop-visits/{code}")
def count(code: str, b: YesIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    s = _shop(db, u, code); src = next((x for x in sources(db, s.id) if x["id"] == b.from_), {"id": "none", "name": "No ad"})
    if cfg(db)["oncePerDay"]:
        new = db.execute(insert(M.KV).values(ns=SEEN, key=_mark(u.id, s.id), value={}).on_conflict_do_nothing(index_elements=[M.KV.ns, M.KV.key]).returning(M.KV.key)).first()
        if not new: db.rollback(); raise HTTPException(409, "Your visit today is already counted")
    db.execute(delete(M.KV).where(M.KV.ns == SEEN, ~M.KV.key.startswith(f"{_day()}:")))      # the days before today
    r = kv_lock(db, NS, f"n:{s.id}:{_day()}", {"by": {}}); by = dict((r.value or {}).get("by") or {}); by[src["id"]] = {"n": int((by.get(src["id"]) or {}).get("n") or 0) + 1, "name": src["name"]}; r.value = {"by": by}
    db.commit(); return {"ok": True}

# ---------- admin ----------
class AdminIn(BaseModel): codes: int | None = Field(default=None, ge=1, le=20); oncePerDay: bool | None = None

@router.get("/admin/shop-visits")
def admin_get(db: Session = Depends(get_db), _=Depends(perm("config"))): return cfg(db)

@router.put("/admin/shop-visits")
def admin_put(b: AdminIn, db: Session = Depends(get_db), staff=Depends(perm("config"))):
    r = kv_lock(db, NS, "admin"); r.value = {**ADMIN, **(r.value or {}), **b.model_dump(exclude_none=True)}; audit(db, staff.handle, "shopvisit.config", str(r.value)); db.commit(); return cfg(db)
