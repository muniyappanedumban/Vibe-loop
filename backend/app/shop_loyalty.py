"""Loyalty points in the shop (owner 19 Dec). Extends the shop's existing points (ShopPointLine, GET /shop/points, switch shopRewards);
no second points system. New switch shopLoyalty OFF (needs shopRewards). Admin sets the rules; each store opts in.
  GET/PUT /admin/shop/loyalty            {on, per100, cap, days, worth}: points per Rs 100 delivered, most points per order, days they last, paise per point
  GET/PUT /shop/stores/{sid}/loyalty {on}  the store's owner or manager opts the store in or out
  POST /shop/points/spend {storeId, points}  makes a one-use code worth points*worth at that store, only for this person (an offer the store
                                          gives, so the existing offer money rules settle it); the points leave at once
Earn: when a part of an order from an opted-in store is delivered, its buyer gets points once (key earn:<part>), never for a test or a refused one."""
import secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import current_user
from .ratelimit import write_limit
from .perms import perm
from . import models as M, models_shop as S, shop_base as B, shop_orders as OR

BASE["features"].setdefault("shopLoyalty", False); META["shopLoyalty"] = ("shop", "vibeloop10", "normal", ["shopRewards"])
router = APIRouter(tags=["shop"]); NS = "shopLoyalty"; DAY = 86_400_000
RULES = {"on": False, "per100": 1, "cap": 100, "days": 180, "worth": 100}


def rules(db: Session) -> dict:
    kv = db.get(M.KV, (NS, "rules")); return {**RULES, **((kv.value if kv else {}) or {})}


def _on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return B.on(db, u, "shopRewards") and feature(db, u, "shopLoyalty") is True and rules(db)["on"] is True


def opted(s: S.ShopStore | None) -> bool: return bool(s and (s.settings or {}).get("loyalty"))


def balance(db: Session, uid: str) -> int:
    T = S.ShopPointLine; now = M.now_ms()
    return max(0, db.scalar(select(func.coalesce(func.sum(T.points), 0)).where(T.user_id == uid, or_(T.ends_at.is_(None), T.ends_at > now))) or 0)


def take(db: Session, uid: str, name: str, n: int, key: str) -> None:
    """Points that are used leave with the day they would have ended, the soonest first: a used point that never ends would go on eating new points. The caller holds the person's row."""
    T = S.ShopPointLine; now = M.now_ms(); left = n; k = 0
    rows = db.execute(select(T.ends_at, func.sum(T.points)).where(T.user_id == uid, or_(T.ends_at.is_(None), T.ends_at > now)).group_by(T.ends_at).order_by(T.ends_at.asc().nulls_last())).all()
    debt = -sum(min(0, int(p)) for _, p in rows)      # lines from before this rule: their minus is paid from the soonest points first
    for end, have in rows:
        have = int(have); pay = min(debt, max(0, have)); debt -= pay; use = min(left, max(0, have - pay))
        if use: db.add(T(user_id=uid, name=name, points=-use, key=key + (f":{k}" if k else ""), ends_at=end, at=now)); left -= use; k += 1
    if left: raise HTTPException(409, "You don't have that many points")


def on_move(db: Session, o, p, frm: str, to: str) -> None:
    if to != "delivered": return
    u = db.get(M.User, o.buyer_id); s = db.get(S.ShopStore, p.store_id)
    if not u or not opted(s) or not _on(db, u): return
    r = rules(db); n = min(int(r["cap"]), (p.total or 0) // 10_000 * int(r["per100"]))
    from .shop_rewards import boosted
    n = boosted(db, u, "order", s.state_code, s.district, n)      # a plan, a campaign, the chosen places (moreRewards, OFF: as it is)
    if n <= 0: return
    from .kvutil import insert_once
    insert_once(db, S.ShopPointLine, user_id=u.id, name=s.name[:80], points=n, key=f"earn:{p.id}", ends_at=M.now_ms() + int(r["days"]) * DAY, at=M.now_ms())
OR.ON_MOVE.append(on_move)


class RulesIn(BaseModel):
    on: bool; per100: int = Field(ge=0, le=1000); cap: int = Field(ge=0, le=100_000); days: int = Field(ge=1, le=3650); worth: int = Field(ge=1, le=10_000)


@router.get("/admin/shop/loyalty")
def get_rules(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)): return rules(db)


@router.put("/admin/shop/loyalty")
def put_rules(b: RulesIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    db.merge(M.KV(ns=NS, key="rules", value=b.model_dump()))
    from .security import audit; audit(db, a.id, "shop.loyalty.rules", str(b.model_dump())); db.commit(); return rules(db)


class OptIn(BaseModel): on: bool


@router.get("/shop/stores/{sid}/loyalty")
def opt_state(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(404, "Not available")
    r = rules(db); return {"loyalty": opted(B.store_of(db, u, sid, "manager")), "per100": r["per100"], "days": r["days"]}

@router.put("/shop/stores/{sid}/loyalty")
def opt_in(sid: str, b: OptIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(404, "Not available")
    s = B.store_of(db, u, sid, "manager", lock=True); s.settings = {**(s.settings or {}), "loyalty": b.on}; db.commit(); return {"loyalty": opted(s)}


class SpendIn(BaseModel): storeId: str = Field(max_length=40); points: int = Field(ge=1, le=1_000_000)


@router.post("/shop/points/spend")
def spend(b: SpendIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(404, "Not available")
    s = db.get(S.ShopStore, b.storeId)
    if not opted(s) or s.state != "open": raise HTTPException(404, "This store doesn't take points")
    db.get(M.User, u.id, with_for_update=True)      # one spend at a time for this person
    if balance(db, u.id) < b.points: raise HTTPException(409, "You don't have that many points")
    from .shop_rewards import may_use; may_use(db, u, b.points)
    r = rules(db); now = M.now_ms(); code = "PT" + "".join(secrets.choice("23456789ABCDEFGHJKLMNPQRSTUVWXYZ") for _ in range(10))
    off = S.ShopOffer(store_id=s.id, code=code, name="Your points", text=f"{b.points} points", rule={"amount": b.points * int(r["worth"]), "perPerson": 1, "onlyFor": u.id},
                      from_at=now, until_at=now + int(r["days"]) * DAY, most_uses=1, state="live")
    db.add(off); db.flush()
    take(db, u.id, s.name[:80], b.points, f"spend:{off.id}"); db.commit()
    return {"code": code, "amount": b.points * int(r["worth"]), "until": off.until_at, "points": balance(db, u.id)}


@router.get("/shop/points/stores")
def spend_where(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Stores that take points and that this person has had a delivered order from: where the app offers "Use my points"."""
    if not _on(db, u): raise HTTPException(404, "Not available")
    P, O = S.ShopOrderPart, S.ShopOrder
    ids = db.scalars(select(P.store_id).join(O, O.id == P.order_id).where(O.buyer_id == u.id, P.state == "delivered").distinct().limit(50)).all()
    return {"points": balance(db, u.id), "worth": rules(db)["worth"], "stores": [{"id": s.id, "name": s.name} for s in (db.get(S.ShopStore, i) for i in ids) if opted(s) and s.state == "open"]}
