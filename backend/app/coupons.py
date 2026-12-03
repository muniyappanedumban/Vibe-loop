"""Coupon codes for plans (R67, enterprise list "Coupon and promotional codes"). features.coupons, OFF.

  POST   /money/coupon {code, planId}            what the plan costs with it, before anything is paid
  POST   /money/subscribe {…, coupon}            the first period at that price; a renewal costs the plan's own price
  GET    /admin/money/coupons                    every code and how often it was used
  POST   /admin/money/coupons                    a new code: a second person approves it, always
  DELETE /admin/money/coupons/{code}?reason=     ends it at once, one person

A code never changes: end it and make another. The order's note names the code, so each use is in the books. One use per person."""
import re
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .perms import perm
from .security import audit, current_user

BASE["features"].setdefault("coupons", False)
router = APIRouter(tags=["coupons"])
NS = "coupon"; OVER = ("failed", "expired", "cancelled", "voided"); CODE = re.compile(r"[A-Z0-9]{4,20}"); NO = "This code can't be used here"
DAY = 86_400_000


def note(code: str) -> str: return f"coupon:{code}"

def on(db: Session, u: M.User) -> None:
    from .realtime import feature
    if not feature(db, u, "coupons"): raise HTTPException(404, "Not available")

def spent(db: Session, v: dict) -> dict:
    """Uses: paid ones are counted for good; an opened checkout holds its place until it is paid or over."""
    st = dict(db.execute(select(M.Order.id, M.Order.status).where(M.Order.id.in_(v["open"]))).all()) if v["open"] else {}
    still = [i for i in v["open"] if st.get(i) in ("created", "creating", "unknown")]
    return {**v, "open": still, "paid": v["paid"] + sum(1 for i in v["open"] if i in st and i not in still and st[i] not in OVER)}

def price(db: Session, u: M.User, code: str, plan_id: str, amount: int, hold: bool = False) -> tuple[int, M.KV]:
    """The amount with this code, or 409. hold: the code's row stays locked until the order is saved, so the last place is sold once."""
    code = code.strip().upper(); r = None
    if CODE.fullmatch(code): r = db.get(M.KV, (NS, code), with_for_update=True if hold else None, populate_existing=True)
    now = M.now_ms(); v = r.value if r else None
    if not v or v["endedAt"] or not v["startAt"] <= now < v["endAt"] or (v["plans"] and plan_id not in v["plans"]): raise HTTPException(409, NO)
    if db.scalar(select(M.Order.id).where(M.Order.user_id == u.id, M.Order.kind == "subscription", M.Order.note == note(code), M.Order.status.not_in(OVER)).limit(1)): raise HTTPException(409, "You've already used this code")
    n = spent(db, v)
    if v["max"] and n["paid"] + len(n["open"]) >= v["max"]: raise HTTPException(409, "This code has been used up")
    if hold: r.value = n
    off = amount * v["percent"] // 100 if v["percent"] else v["amount"]
    return max(100, amount - off), r


def begun(db: Session, u: M.User, code: str, plan_id: str) -> M.Order | None:
    """The payment they opened with this code and haven't finished: a second tap gets the same link."""
    from .pay_orders import LINK_TTL_MS
    o = db.scalar(select(M.Order).where(M.Order.user_id == u.id, M.Order.kind == "subscription", M.Order.note == note(code.strip().upper()), M.Order.ref_id == plan_id, M.Order.status == "created", M.Order.pay_url.is_not(None)).limit(1))
    if o and M.now_ms() - o.at > LINK_TTL_MS: raise HTTPException(409, "The payment page you opened with this code has closed. Please try the code again later.")      # the sweep asks the gateway first: it may have been paid
    return o


class AskIn(BaseModel): code: str = Field(min_length=1, max_length=40); planId: str = Field(max_length=40)

@router.post("/money/coupon")
def ask(b: AskIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .plan_extras import area_price
    from .ratelimit import client_ip, enforce_write
    from .routes_money import country_of, gate, price_for
    on(db, u); gate(db, u, "subscriptions"); enforce_write("coupon", u.id, client_ip(req))      # codes can't be guessed in bulk
    p = db.get(M.Plan, b.planId); pr = price_for(db, p.prices or {}, country_of(u)) if p and p.active else None
    if not pr: raise HTTPException(404, "Plan not found")
    pr = area_price(db, u, p.id, pr); o = begun(db, u, b.code, p.id)      # left the payment page and came back: their own code still counts
    now = o.amount if o else price(db, u, b.code, p.id, pr["amount"])[0]
    return {"amount": now, "was": pr["amount"], "currency": pr["currency"], "note": "For the first period. After that the plan costs its own price."}


# ---------- staff ----------
class CouponIn(BaseModel):
    code: str = Field(min_length=4, max_length=20); percent: int = Field(default=0, ge=0, le=90); amount: int = Field(default=0, ge=0, le=10_000_000)      # one of them; paise
    plans: list[str] = Field(default_factory=list, max_length=50); max: int = Field(default=0, ge=0, le=1_000_000)      # 0 = no limit
    startAt: int = Field(ge=0); endAt: int = Field(ge=0); reason: str = Field(min_length=5, max_length=300)
    @field_validator("code")
    @classmethod
    def _c(cls, v):
        if not CODE.fullmatch(v := v.strip().upper()): raise ValueError("A code has 4 to 20 letters and digits")
        return v
    @model_validator(mode="after")
    def _one(self):
        if bool(self.percent) == bool(self.amount): raise ValueError("Give a percentage or an amount, not both")
        if not self.startAt < self.endAt <= self.startAt + 366 * DAY: raise ValueError("A code runs for at most a year and ends after it starts")
        return self

@router.get("/admin/money/coupons")
def every(a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    out = [{"code": r.key, **spent(db, r.value)} for r in db.scalars(select(M.KV).where(M.KV.ns == NS))]
    return sorted(({**{k: v for k, v in x.items() if k != "open"}, "opened": len(x["open"])} for x in out), key=lambda x: -x["at"])

@router.post("/admin/money/coupons")
def add(b: CouponIn, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    from . import makerchecker as MC
    if db.get(M.KV, (NS, b.code)): raise HTTPException(409, "This code exists already. A code is never changed: end it and make another")
    if bad := [i for i in b.plans if not db.get(M.Plan, i)]: raise HTTPException(422, f"Unknown plan: {', '.join(bad[:5])}")
    if b.endAt <= M.now_ms(): raise HTTPException(422, "The end is in the past")
    if (g := MC.gate(db, a, "policy", "coupons.add", b.model_dump(), 0, f"{b.code}: " + (f"{b.percent}% off" if b.percent else f"₹{b.amount / 100:g} off") + f", {b.max or 'no limit of'} uses", always=True)): return g
    db.add(M.KV(ns=NS, key=b.code, value={**b.model_dump(exclude={"code"}), "by": a.handle, "at": M.now_ms(), "endedAt": None, "paid": 0, "open": []}))
    audit(db, a.handle, "coupon.add", f"{b.code} {b.model_dump(exclude={'code'})}"[:900]); db.commit(); return {"code": b.code}

@router.delete("/admin/money/coupons/{code}")
def end(code: str, reason: str = Query(min_length=5, max_length=300), a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, code.upper()[:20]), with_for_update=True, populate_existing=True)
    if not r: raise HTTPException(404, "No such code")
    if not r.value["endedAt"]: r.value = {**r.value, "endedAt": M.now_ms()}; audit(db, a.handle, "coupon.end", f"{r.key} ({reason})"); db.commit()
    return {"code": r.key, "endedAt": r.value["endedAt"]}


def _register():
    from . import makerchecker as MC
    def do(db, p, ap):
        from .price_book import may_approve_prices
        may_approve_prices(db, ap); return add(CouponIn(**p), ap, db)
    MC.register("coupons.add")(do)
_register()
