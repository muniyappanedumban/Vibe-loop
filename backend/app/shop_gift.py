"""Gift cards: buy shop credit for yourself or send it to someone (owner 19 Dec, item 7). Switch shopGifts, OFF; test mode until payments are live.
The money is store credit held for the person who has it (journal: shop_wallet liability, the receiver's id), kept as shop_wallet_lines side "gift".
A gift is paid through the usual payment page (an order of kind shop_wallet, note "gift:<to>:<key>"); it counts only from the verified payment path.
It pays shop orders (pay way "gift") when it covers the whole total; money back for such an order returns to the gift balance. Admin limits are
shop times (group Gifts): smallest and largest card, days it lasts, cards one person may send a day.
  GET  /shop/gifts                    {left, lines, endsAt}
  POST /shop/gifts  {amount, to?, note?, key}   -> {payUrl, orderId, testMode}      to: @handle; none = for yourself"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_base as B
from .db import get_db
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["shop-gifts"])
W, SIDE, DAY = S.ShopWalletLine, "gift", 86_400_000

def _rule(db: Session, k: str) -> int: return B.rule(db, k) or 0
def lines(db: Session, uid: str) -> list[W]: return list(db.scalars(select(W).where(W.owner_id == uid, W.side == SIDE).order_by(W.at, W.id)))
def left(db: Session, uid: str) -> int:
    """What can still be spent: what came in during the last giftDays days, less what was spent (spending uses the oldest first)."""
    ls = lines(db, uid); days = _rule(db, "giftDays"); now = M.now_ms()
    came = sum(x.amount for x in ls if x.amount > 0 and (not days or x.at + days * DAY > now)); out = -sum(x.amount for x in ls if x.amount < 0)
    return max(0, came - out)

def _put(db: Session, uid: str, kind: str, amount: int, key: str, why: str, ref: str | None = None) -> bool:
    from .shop_pay import lock
    lock(db, f"{SIDE}:{uid}")
    if db.scalar(select(W.id).where(W.owner_id == uid, W.key == f"{SIDE}:{key}")): return False
    db.add(W(owner_id=uid, side=SIDE, kind=kind, amount=amount, key=f"{SIDE}:{key}", why=why[:300], by="system", ref=ref, at=M.now_ms())); db.flush(); return True

def on_paid(db: Session, o: M.Order, rest: str) -> None:
    """From shop_pay.on_paid only (the verified payment). The card goes to the receiver; the buyer sees the order."""
    from .journal import till
    from .shop_pay import post
    to, _, key = rest.partition(":"); to = to if db.get(M.User, to) else o.user_id
    post(db, "shop_wallet", [(till(o), None, o.amount), ("shop_wallet", to, -o.amount)], f"shopgift:{o.id}", o.id, "a gift card", o.test_mode)
    new = _put(db, to, "gift_in", o.amount, f"order:{o.id}", "Gift card" + (" (test payment)" if o.test_mode else "") + ("" if to == o.user_id else " from a friend"), o.id)
    by = db.get(M.User, o.user_id)
    if new and to != o.user_id and by:      # the person it was sent to hears of it once, and the notice opens their gift balance
        B.tell(db, to, "A gift card for you", f"@{by.handle} sent you ₹{o.amount // 100:,}{' (test payment)' if o.test_mode else ''}. It pays a whole shop order.", "ShopGifts", o.id)

def spend(db: Session, u: M.User, order: S.ShopOrder) -> dict:
    """shop_orders.PAY["gift"]: pays the whole order from the gift balance, at once."""
    from . import shop_orders as SO
    from .shop_pay import lock, post
    lock(db, f"{SIDE}:{u.id}")
    if left(db, u.id) < order.total: raise HTTPException(409, "The gift balance doesn't cover this order")
    if _put(db, u.id, "gift_out", -order.total, f"pay:{order.id}", f"Order {order.number}", order.id):
        post(db, "shop_order", [("shop_wallet", u.id, order.total), ("shop_held", None, -order.total)], f"shopgiftpay:{order.id}", order.id, "a shop order paid with a gift card", False)
        SO.paid(db, order.id, f"gift:{order.id}")
    return {"payUrl": None, "orderId": None, "testMode": False, "paid": True}

def back(db: Session, pay_id: str, amount: int, why: str) -> str:
    """Money back for an order paid with a gift card: into the gift balance at once, never to a bank."""
    from .shop_pay import post
    oid = pay_id.split(":", 1)[1]; o = db.get(S.ShopOrder, oid)
    if not o: raise HTTPException(404, "Not found")
    n = db.scalar(select(func.count()).select_from(W).where(W.owner_id == o.buyer_id, W.side == SIDE, W.ref == oid, W.kind == "gift_back")) or 0
    k = f"back:{oid}:{n}"; _put(db, o.buyer_id, "gift_back", amount, k, why, oid)
    post(db, "shop_order", [("shop_held", None, amount), ("shop_wallet", o.buyer_id, -amount)], f"shopgiftback:{oid}:{n}", oid, "money back to a gift card", False)
    return k

@router.get("/shop/gifts")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    ls = lines(db, u.id)
    if not ls: B.need(db, u, "shopGifts")
    return {"left": left(db, u.id), "days": _rule(db, "giftDays"), "lines": [{"id": x.id, "kind": x.kind, "amount": x.amount, "why": x.why, "at": x.at} for x in reversed(ls[-100:])]}

class GiftIn(BaseModel):
    amount: int = Field(ge=100, le=10_000_000); to: str | None = Field(None, max_length=40); note: str = Field("", max_length=140); key: str = Field(min_length=8, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")

@router.post("/shop/gifts")
def buy(b: GiftIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    B.need(db, u, "shopGifts"); from .adult import need_adult; need_adult(u, "Gift cards are for people aged 18 or over")
    lo, hi = _rule(db, "giftMin") * 100, _rule(db, "giftMax") * 100
    if not lo <= b.amount <= hi: raise HTTPException(422, f"A gift card is ₹{lo // 100} to ₹{hi // 100}")
    to = u
    if b.to:
        to = db.scalar(select(M.User).where(func.lower(M.User.handle) == b.to.lstrip("@").lower()))
        from .leaving import gone_for
        if not to or to.id == u.id or gone_for(u, to): raise HTTPException(404, "Nobody with that @ID")      # a person who left or is hidden from u: the same 404
        from .kvutil import kv_lock
        r = kv_lock(db, "shop_gift_sent", u.id); day = M.now_ms() // DAY; v = r.value or {}; n = v.get("n", 0) if v.get("day") == day else 0
        if n >= _rule(db, "giftPerDay"): raise HTTPException(429, "That's the most gift cards for today")
        r.value = {"day": day, "n": n + 1}
    from .routes_money import create_order
    x = create_order(db, u, kind="shop_wallet", ref_id=u.id, creator_id=None, amount=b.amount, currency="INR", provider=None, description="LoopVib gift card", note=f"gift:{to.id}:{b.key}")
    audit(db, u.handle, "shop.gift.buy", f"{b.amount} to {to.id}"); db.commit()
    return {"payUrl": x["payUrl"], "orderId": x["orderId"], "testMode": x["testMode"]}

def ready() -> None:
    from . import shop_orders as SO
    SO.PAY["gift"] = spend
