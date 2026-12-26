"""Paying for a booked service (features.servicePay, OFF). The booking stays what it was, a meeting request (routes_services, routes_meetings); this adds only the payment.

Order of things: the person asks, the professional says yes to the time, only then can the person pay. So nobody pays for a request that is refused.
The price is the one of the moment of asking, kept with the booking; the phone never sends an amount. The payment is the checkout every other order uses
(routes_money.create_order) and only a confirmed payment makes it paid (mark_paid -> on_paid). Cancelled, refused or paid too late: the refund is asked for
the person (refund_requests.open_for) and finance decides; nothing is paid back by itself, and RAJI never pays.

  GET  /me/booking-pay              {open, items: {meetingId: {amount, state, canPay, mine}}}     state: wait | due | begun | paid | back | off
  POST /meetings/{mid}/pay          the order and its payment page. The same one again after a double tap

KV servicepay, key = "<who asked>:<professional>:<meeting>": the price and the title. Switched off, or payments closed: nothing can be booked for a price and nobody sees a button."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_hiring as H
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit
from .security import audit, current_user

BASE["features"].setdefault("servicePay", False)
META["servicePay"] = ("core", "vibeloop4", "high", ["officialMeetings", "money"])
router = APIRouter(tags=["services"])
NS, KIND = "servicepay", "booking"
OPEN = ("creating", "created", "unknown")


def ready(db: Session, u: M.User | None) -> bool:
    """May a professional's service be paid now: its switch, and all that pays() asks."""
    from .realtime import feature
    return feature(db, u, "servicePay") is True and pays(db, u)

def pays(db: Session, u: M.User | None) -> bool:
    """The admin's money switch, this kind not paused, and a checkout that answers. Also for a store's booking fee (shop_book_more)."""
    from . import connect, money_pauses, sandbox
    from .billing_rules import route_for
    from .first_release import no_payments
    from .routes_money import checkout_provider, feature_on, usable
    if no_payments() or not feature_on(db, u, "money"): return False
    if not money_pauses.shown(db, u, KIND): return False
    off = money_pauses.paused(db)
    if "purchases" in off or f"buy.{KIND}" in off or route_for(db, KIND) == "store" or connect.global_state(db).get("emergencyOff"): return False
    from .pay_direct import can
    return can(db, u, KIND) or sandbox.enabled() or usable(db, checkout_provider(db))

def key(payer: str, host: str, mid: str) -> str: return f"{payer}:{host}:{mid}"

def keep(db: Session, payer: M.User, host: M.User, m: H.Meeting, svc: dict) -> None:
    db.add(M.KV(ns=NS, key=key(payer.id, host.id, m.id), value={"amount": svc["pricePaise"], "title": svc["title"][:120], "sid": svc["id"], "at": M.now_ms()}))

def _row(db: Session, m: H.Meeting) -> tuple[M.KV | None, str | None]:
    """The booking's price and who asked. None for a meeting that costs nothing."""
    if m.kind != "business": return None, None
    for uid in db.scalars(select(H.MeetingParticipant.user_id).where(H.MeetingParticipant.meeting_id == m.id, H.MeetingParticipant.role != "host").limit(2)):
        if r := db.get(M.KV, (NS, key(uid, m.host_id, m.id))): return r, uid
    return None, None

def _orders(db: Session, mids) -> dict[str, list[M.Order]]:
    out: dict = {}
    for o in db.scalars(select(M.Order).where(M.Order.kind == KIND, M.Order.ref_id.in_(list(mids))).order_by(M.Order.at)) if mids else (): out.setdefault(o.ref_id, []).append(o)
    return out

def _state(m: H.Meeting, orders: list[M.Order], now: int) -> str:
    said = {o.status for o in orders}
    if "paid" in said: return "back" if m.status == "cancelled" else "paid"
    if "refunded" in said: return "back"
    if m.status in ("cancelled", "completed") or m.starts_at <= now: return "off"
    if said & set(OPEN): return "begun"
    return "due" if m.status == "confirmed" else "wait"


@router.get("/me/booking-pay")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Both sides: what I pay, and whether the person who booked me has paid. Cancelled ones for a month."""
    now = M.now_ms(); P = H.MeetingParticipant
    ms = {m.id: m for m in db.scalars(select(H.Meeting).join(P, P.meeting_id == H.Meeting.id).where(P.user_id == u.id, H.Meeting.kind == "business", H.Meeting.starts_at > now - 30 * 86_400_000)
                                      .order_by(H.Meeting.starts_at.desc()).limit(200))}
    keys = {key(p.user_id, ms[p.meeting_id].host_id, p.meeting_id): (p.meeting_id, p.user_id) for p in db.scalars(select(P).where(P.meeting_id.in_(list(ms)), P.role != "host"))} if ms else {}
    rows = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_(list(keys))))} if keys else {}
    if not rows: return {"open": False, "items": {}}
    may, orders, out = ready(db, u), _orders(db, [keys[k][0] for k in rows]), {}
    for k, v in rows.items():
        mid, payer = keys[k]; st = _state(ms[mid], orders.get(mid, []), now); me = payer == u.id
        if me or ms[mid].host_id == u.id: out[mid] = {"amount": v["amount"], "state": st, "mine": me, "canPay": me and may and st in ("due", "begun")}
    return {"open": may, "items": out}


@router.post("/meetings/{mid}/pay")
def pay(mid: str, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .adult import is_known_adult
    from .routes_meetings import _mine
    from .routes_money import create_order
    from .routes_trust import assert_not_restricted
    if not ready(db, u): raise HTTPException(403, "Paying for a booking isn't open yet. Nothing was charged.")
    m, p = _mine(db, u, mid, lock=True); r, payer = _row(db, m)
    if not r or payer != u.id: raise HTTPException(404, "Nothing to pay for this meeting")
    assert_not_restricted(u)
    if not is_known_adult(u): raise HTTPException(403, "Bookings are for adults (18+)")
    st = _state(m, _orders(db, [mid]).get(mid, []), M.now_ms())
    if st == "paid": raise HTTPException(409, "This booking is already paid")
    if st in ("off", "back"): raise HTTPException(409, "This booking is over. Nothing was charged.")
    if m.status != "confirmed": raise HTTPException(409, "You can pay once the time is agreed. Nothing was charged.")
    from .first_release import open_link
    from .routes_my_orders import pending_ttl_ms
    for o in reversed(_orders(db, [mid]).get(mid, [])):      # opened before and still good: the same page, never a second order for one booking
        if o.user_id == u.id and o.status == "created" and o.amount == r.value["amount"] and (link := open_link(o.pay_url)) and M.now_ms() - o.at <= pending_ttl_ms(db):
            return {"orderId": o.id, "status": o.status, "payUrl": link, "amount": o.amount, "currency": o.currency, "testMode": o.test_mode, "reused": True, "message": "Continue the payment you already started."}
    return create_order(db, u, kind=KIND, ref_id=mid, creator_id=m.host_id, amount=r.value["amount"], currency="INR", provider=None, description="Booking on LoopVib", note=r.value["title"])


def accepted(db: Session, m: H.Meeting) -> None:
    """The time is agreed and nothing is paid yet: who asked hears that they can pay now."""
    from .routes_meetings import _tell
    r, payer = _row(db, m)
    if r and m.status == "confirmed" and ready(db, db.get(M.User, payer)) and _state(m, _orders(db, [m.id]).get(m.id, []), M.now_ms()) == "due":
        _tell(db, m, payer, f"You can pay now: {m.title}", f"₹{r.value['amount'] / 100:g} · Meeting {m.code}")

def paid(db: Session, m: H.Meeting) -> bool:
    r, _ = _row(db, m); return bool(r) and any(o.status == "paid" for o in _orders(db, [m.id]).get(m.id, []))

def ended(db: Session, m: H.Meeting, why: str) -> None:
    """The booking won't happen: what was paid for it is asked back for the person. The caller commits."""
    from .refund_requests import open_for
    if m.kind != "business": return
    for o in _orders(db, [m.id]).get(m.id, []):
        if o.status == "paid": open_for(db, o, why)

def on_paid(db: Session, o: M.Order) -> None:
    """From mark_paid, once per order. Paid after the booking was cancelled, or after its time: asked back, finance decides."""
    if (o.ref_id or "").startswith("sbk_"):
        from .shop_book_more import on_paid as store_booking
        return store_booking(db, o)
    from .pay_orders import alert
    from .refund_requests import open_for
    from .routes_loop_extras import people_first
    from .routes_meetings import _tell
    people_first(db, o.user_id, o.creator_id); db.flush()
    m = db.get(H.Meeting, o.ref_id, with_for_update=True, populate_existing=True)
    if not m or m.status == "cancelled" or m.starts_at + m.duration_min * 60_000 <= M.now_ms():
        open_for(db, o, "Paid after the booking was cancelled or over"); alert(db, o, "paid, but the booking was cancelled or over: refund it")
        db.add(M.Notice(user_id=o.user_id, kind="payment", title="This booking is over", body="Your payment arrived after it ended. Your money was asked back for you.", route="Payments")); return
    _tell(db, m, m.host_id, f"Paid: {m.title}", f"₹{o.amount / 100:g} · Meeting {m.code}")
    _tell(db, m, o.user_id, f"Payment received: {m.title}", f"₹{o.amount / 100:g} · Meeting {m.code}")
    audit(db, "system", "services.paid", f"{m.code} {o.id}")
