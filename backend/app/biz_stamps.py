"""Stamp card (LoopVib Business row 15; owner 14 Dec: the "after launch" list is before launch). features.bizStampCard, OFF.

A shop sets one card: how many stamps fill it and what the customer then gets, in the shop's own words. A customer JOINS a shop's card
themselves: a shop can give a stamp only to somebody who joined, so no shop can keep a list of people who never asked. The shop gives a
stamp by the customer's handle (said at the counter), at most STAMPS_A_DAY to one customer in a day, and marks a full card as used.
No money, no points with a value, no payment: a stamp is a count the two of them see, and the reward is the shop's own promise.
Stored in KV "bizstamp": key card:{shop} = {on, need, reward, at}; key {shop}:{customer} = {n, used, day, today, at}. Both go when either
account is erased (erase_extra.BY_PERSON, by key part); a customer's own cards are in their export (export_kv.GIVEN).
  GET/PUT /me/stamp-card                         the shop's card and how many joined
  POST /me/stamp-card/stamp {handle}             one stamp for a customer who joined      POST /me/stamp-card/used {handle}
  GET /stamp-cards/{shop}   POST /stamp-cards/{shop}/join   DELETE /stamp-cards/{shop}/join   GET /me/stamps"""
import datetime as dt
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import audit, current_user

BASE["features"].setdefault("bizStampCard", False); META["bizStampCard"] = ("business", "vibeloop10", "normal", ["loopvibBusiness"])
router = APIRouter(tags=["business"])
NS = "bizstamp"; STAMPS_A_DAY = 3; IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
NOTE = "A stamp card is the shop's own promise. LoopVib takes no money for it and gives no reward itself."

class CardIn(BaseModel): on: bool = False; need: int = Field(default=8, ge=3, le=20); reward: str = Field(default="", max_length=80)
class WhoIn(BaseModel): handle: str = Field(min_length=2, max_length=40)

def _need(db: Session, u: M.User) -> None:
    from .realtime import feature
    if not feature(db, u, "bizStampCard"): raise HTTPException(404, "Not available")

def _shop(db: Session, u: M.User) -> None:
    from .biz_tools import is_business
    _need(db, u)
    if not is_business(db, u.id): raise HTTPException(403, "A stamp card is for business accounts")

def card(db: Session, shop: str) -> dict:
    r = db.get(M.KV, (NS, f"card:{shop}")); v = (r.value if r else None) or {}
    return {"on": v.get("on") is True and bool(v.get("reward")), "need": int(v.get("need") or 8), "reward": str(v.get("reward") or "")}

def _customer(db: Session, shop: M.User, handle: str) -> tuple[M.User, M.KV]:
    """The joined customer of this handle, row locked. One answer for "no such person", "never joined" and "blocked": a shop learns nothing by guessing handles."""
    from .v2common import blocked_between
    c = db.scalar(select(M.User).where(M.User.handle == ("@" + handle.strip().lstrip("@")).lower()))
    row = db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key == f"{shop.id}:{c.id}").with_for_update()).first() if c else None
    if not c or not row or c.suspended or blocked_between(db, shop.id, c.id): raise HTTPException(404, "This person hasn't joined your stamp card")
    return c, row

def _day() -> str: return dt.datetime.now(IST).strftime("%Y-%m-%d")
def _mine(v: dict, c: dict) -> dict: return {"stamps": int(v.get("n") or 0), "need": c["need"], "reward": c["reward"], "full": int(v.get("n") or 0) >= c["need"], "used": int(v.get("used") or 0)}

# ---------- the shop ----------
@router.get("/me/stamp-card")
def my_card(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _shop(db, u); n = len(list(db.scalars(select(M.KV.key).where(M.KV.ns == NS, M.KV.key.like(f"{u.id}:%")))))
    return {**card(db, u.id), "joined": n, "perDay": STAMPS_A_DAY, "note": NOTE}

@router.put("/me/stamp-card")
def put_card(b: CardIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _shop(db, u); reward = " ".join(b.reward.split())
    if b.on and len(reward) < 3: raise HTTPException(422, "Say what the customer gets for a full card")
    r = kv_lock(db, NS, f"card:{u.id}"); r.value = {"on": b.on, "need": b.need, "reward": reward, "at": M.now_ms()}
    audit(db, u.handle, "biz.stampcard.save", f"{b.on} {b.need}"); db.commit(); return {**card(db, u.id), "note": NOTE}

@router.post("/me/stamp-card/stamp")
def stamp(b: WhoIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    _shop(db, u); c = card(db, u.id)
    if not c["on"]: raise HTTPException(409, "Switch your stamp card on first")
    who, row = _customer(db, u, b.handle); v = dict(row.value or {}); today = _day()
    given = int(v.get("today") or 0) if v.get("day") == today else 0
    if int(v.get("n") or 0) >= c["need"]: raise HTTPException(409, "This card is full. Give the reward, then mark it used.")
    if given >= STAMPS_A_DAY: raise HTTPException(429, f"At most {STAMPS_A_DAY} stamps for one customer in a day")
    row.value = {**v, "n": int(v.get("n") or 0) + 1, "day": today, "today": given + 1, "at": M.now_ms()}; db.commit()
    return {"handle": who.handle, **_mine(row.value, c)}

@router.post("/me/stamp-card/used")
def used(b: WhoIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    _shop(db, u); c = card(db, u.id); who, row = _customer(db, u, b.handle); v = dict(row.value or {})
    if int(v.get("n") or 0) < c["need"]: raise HTTPException(409, "This card isn't full yet")
    row.value = {**v, "n": int(v.get("n") or 0) - c["need"], "used": int(v.get("used") or 0) + 1, "at": M.now_ms()}; db.commit()
    return {"handle": who.handle, **_mine(row.value, c)}

# ---------- the customer ----------
def owner_of(db: Session, shop: str) -> str:
    """The shop's page gives its company id; the card belongs to the owner's account. Either one is accepted."""
    if db.get(M.User, shop): return shop
    from . import models_ads as A
    adv = db.get(A.Advertiser, shop)
    return adv.owner_id if adv and adv.status not in ("suspended", "rejected") else shop

def _open_shop(db: Session, u: M.User, shop: str) -> tuple[M.User, dict]:
    from .biz_tools import is_business
    from .leaving import gone_for
    from .v2common import blocked_between
    _need(db, u); shop = owner_of(db, shop); s = db.get(M.User, shop); c = card(db, shop) if s else None
    if not s or s.id == u.id or s.suspended or gone_for(u, s) or blocked_between(db, u.id, s.id) or not is_business(db, s.id) or not c["on"]: raise HTTPException(404, "This shop has no stamp card")
    return s, c

@router.get("/stamp-cards/{shop}")
def see(shop: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s, c = _open_shop(db, u, shop); r = db.get(M.KV, (NS, f"{s.id}:{u.id}"))
    return {"shop": {"id": s.id, "name": s.name, "handle": s.handle}, "joined": bool(r), **_mine((r.value if r else None) or {}, c), "note": NOTE}

@router.post("/stamp-cards/{shop}/join")
def join(shop: str, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    s, c = _open_shop(db, u, shop); r = kv_lock(db, NS, f"{s.id}:{u.id}", {"n": 0, "used": 0, "at": M.now_ms()}); db.commit()
    return {"joined": True, **_mine(r.value or {}, c), "tell": f"Say your name {u.handle} at the counter to get a stamp."}

@router.delete("/stamp-cards/{shop}/join")
def leave(shop: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Leaving is always allowed, also when the switch or the card is off: the stamps go with it."""
    r = db.get(M.KV, (NS, f"{owner_of(db, shop)}:{u.id}"))
    if r: db.delete(r); db.commit()
    return {"joined": False}

@router.get("/me/stamps")
def my_stamps(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .leaving import gone_for
    _need(db, u); out = []
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like(f"%:{u.id}")).limit(100)):
        sid = r.key.split(":")[0]; s = db.get(M.User, sid)
        if sid == "card" or gone_for(u, s): continue
        c = card(db, sid); out.append({"shop": {"id": s.id, "name": s.name, "handle": s.handle}, "cardOn": c["on"], **_mine(r.value or {}, c)})
    return {"items": out, "note": NOTE}
