"""Memberships for longer and as a present (owner 16 Dec, RAJI_PLATFORM_GAPS M3 and M4), each with its own switch, OFF. No table: KV and the order's own note.
  memberTerms  a membership tier also for 3 months and a year, at a price the creator types (empty: not offered)
  memberGifts  a membership as a present, to somebody who follows the giver and takes presents
  PUT /me/earn/tiers/{id}/terms {m3, y1} · POST /earn/memberships/gift · GET|PUT /me/memberships/gifts {take}
KV: tierterms/{tier} {"90", "365"}; nogift/{person}. The other ways to earn: income.py."""
import json
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_earn as E
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .security import audit, current_user

router = APIRouter(tags=["earn"])
for _k, _needs in (("memberTerms", ["money"]), ("memberGifts", ["money"])):
    BASE["features"].setdefault(_k, False); META.setdefault(_k, ("money", "vibeloop5", "money", _needs))
LENGTHS = {90: 3, 365: 12}      # days: months of the tier's own price it may cost at most

def _on(db: Session, u: M.User | None, name: str) -> bool:
    from .realtime import feature
    return feature(db, u, name) is True
def _need(db: Session, u: M.User, name: str) -> None:
    if not _on(db, u, name): raise HTTPException(404, "Not available")
def _kv(db: Session, ns: str, key: str) -> dict:
    r = db.get(M.KV, (ns, key)); return dict(r.value) if r and isinstance(r.value, dict) else {}


# ---------------------------------------------------------------- the length and the receiver of a membership order, in its note
def of(note: str | None) -> dict:
    """{days, to?, msg?} of a membership order. An order without a note is today's: 30 days, for the buyer."""
    try: v = json.loads(note or "{}")
    except ValueError: v = {}
    v = v if isinstance(v, dict) else {}; return {**v, "days": v["days"] if v.get("days") in LENGTHS else 30}
def note(days: int, to: str | None = None, msg: str = "") -> str:
    v = {**({"days": days} if days != 30 else {}), **({"to": to, "msg": msg} if to else {})}; return json.dumps(v, separators=(",", ":"), ensure_ascii=False) if v else ""
def member_of(o) -> str: return of(o.note).get("to") or o.user_id
def given_to(uid: str): return M.Order.note.contains(f'"to":"{uid}"', autoescape=True)

def terms(db: Session, u: M.User | None, t: E.MembershipTier) -> list[dict]:
    """Only what may be bought now: a longer time never costs more than paying each month."""
    if not _on(db, u, "memberTerms"): return []
    v = _kv(db, "tierterms", t.id); return [{"days": d, "price": v[str(d)]} for d, n in LENGTHS.items() if isinstance(v.get(str(d)), int) and v[str(d)] <= t.price * n]
def price_of(db: Session, u: M.User, t: E.MembershipTier, days: int, shown: int | None) -> int:
    p = t.price if days == 30 else next((x["price"] for x in terms(db, u, t) if x["days"] == days), None)
    if p is None: raise HTTPException(409, "This length isn't offered any more. Look at the membership again")
    if shown is not None and shown != p: raise HTTPException(409, "The price has changed since you saw it. Nothing was ordered. Look at the new price and confirm it")
    return p

class TermsIn(BaseModel): m3: int | None = Field(None, ge=1000, le=100_000_000); y1: int | None = Field(None, ge=1000, le=100_000_000)
@router.put("/me/earn/tiers/{tid}/terms")
def put_terms(tid: str, b: TermsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import routes_earn as R
    _need(db, u, "memberTerms"); t = db.get(E.MembershipTier, tid)
    if not t or t.creator_id != u.id: raise HTTPException(404, "Tier not found")
    if (b.m3 or b.y1) and (not R.earn_settings(db)["memberships"] or not R.can_earn(db, u, "memberships")): raise HTTPException(403, "Memberships are turned off")
    for n, p, w in ((3, b.m3, "3 months"), (12, b.y1, "a year")):
        if p is not None and p > t.price * n: raise HTTPException(400, f"For {w} it can cost at most ₹{t.price * n / 100:g}, as much as paying each month")
    r = kv_lock(db, "tierterms", t.id); was = r.value; r.value = {k: p for k, p in (("90", b.m3), ("365", b.y1)) if p is not None}
    audit(db, u.handle, "tier.terms", f"{t.id}: {was} -> {r.value}"); db.commit(); return {"id": t.id, "terms": terms(db, u, t)}


# ---------------------------------------------------------------- a membership as a present
class Take(BaseModel): take: bool
@router.get("/me/memberships/gifts")
def takes(u: M.User = Depends(current_user), db: Session = Depends(get_db)): _need(db, u, "memberGifts"); return {"take": not _kv(db, "nogift", u.id)}
@router.put("/me/memberships/gifts")
def set_takes(b: Take, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "memberGifts"); r = kv_lock(db, "nogift", u.id); r.value = {} if b.take else {"at": M.now_ms()}; db.commit(); return {"take": b.take}

class GiftIn(BaseModel):
    tierId: str = Field(max_length=40); to: str = Field(min_length=2, max_length=60); days: Literal[30, 90, 365] = 30; message: str = Field("", max_length=80)      # to: their username
    amount: int | None = Field(None, ge=0); provider: Literal["razorpay", "cashfree"] | None = None
@router.post("/earn/memberships/gift")
def give(b: GiftIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The giver pays, the other person gets it when the payment is confirmed. Only for somebody who follows the giver, so nobody unknown can write to them this way."""
    from . import routes_earn as R
    from .adult import need_adult
    from .leaving import gone_for
    from .pay_orders import replay
    from .routes_money import create_order
    _need(db, u, "memberGifts"); R._earn_on(db, u); R.money_on(db, u); need_adult(u, "Gifts are for adults")
    h = "@" + b.to.strip().lstrip("@").lower(); to = db.scalar(select(M.User).where(func.lower(M.User.handle).in_((h, h[1:]))).limit(1))
    if to and to.id == u.id: raise HTTPException(400, "Join it yourself instead")
    if gone_for(u, to) or not db.scalar(select(M.Edge.target).where(M.Edge.kind == "follow", M.Edge.user_id == to.id, M.Edge.target == u.id).limit(1)): raise HTTPException(404, "You can give it to somebody who follows you")
    R.not_blocked(db, u.id, to.id); t, c = R.open_tier(db, u, b.tierId, to)
    if to.id == c.id: raise HTTPException(400, "They can't join their own membership")
    if _kv(db, "nogift", to.id): raise HTTPException(409, "They don't take presents")
    R.not_blocked(db, to.id, c.id); p = price_of(db, u, t, b.days, b.amount); n = note(b.days, to.id, " ".join(b.message.split())[:80])
    if (same := replay(db, u, "membership", t.id, c.id, p, "INR", n)): return same
    return create_order(db, u, kind="membership", ref_id=t.id, creator_id=c.id, amount=p, currency="INR", provider=b.provider, description=f"{t.name} membership · {c.handle}, for {to.handle}", note=n)
