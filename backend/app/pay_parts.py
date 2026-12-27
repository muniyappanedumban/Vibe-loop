"""Pay in parts (owner's list of 27 Dec). features.payParts, OFF, and closed for each kind until staff typed its numbers. No credit and no interest: what is bought opens only when the last part is paid.
Nothing is taken by itself: each part is an ordinary payment of our one checkout (kind "part", a payment company or our own UPI ID) that the person begins. The total is fixed on the first day.

  GET  /money/parts?kind=&amount=         the parts as they would be, or null
  any purchase with the header X-Pay-Parts: 1 makes the order with provider "parts" (id ordp_…) and begins the first part
  POST /me/orders/{oid}/parts/pay         begins the next part (also earlier than its day)
  POST /me/orders/{oid}/parts/stop        ends it: all that was paid goes to the Refunds page to be sent back in full, no fee
  GET  /admin/money/parts · PUT /admin/money/parts/{kind} (second person) · POST /admin/money/parts/{oid}/stop

Books: a part is money held (journal parts_held) until the last one is there; then the order itself is booked as paid out of parts_held, with its own sale, tax and creator's share.
Refunds follow the parts: money goes back on the part payments, the last first; each refund that was sent is written on the order too, so what it opened ends as after any refund.
Late: staff's days to wait after a missed day; then it ends and everything goes back. KV payparts <order> {uid, kind, total, parts: [{n, amount, due, order, paidAt}], wait, state, told}. Rules KV money/parts {kind: {least, count, first, days, wait}}."""
import contextvars
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["money"]); SWITCH, PROVIDER, KIND, NS, HELD, DAY = "payParts", "parts", "part", "payparts", "parts_held", 86_400_000
BASE["features"].setdefault(SWITCH, False); META.setdefault(SWITCH, ("money", "vibeloop5", "money", []))
# Only what can wait until all is paid. Tips and gifts, wallets, renewals, tickets and bookings with a day, credit packs, shop orders and fees are not here.
KINDS = ("subscription", "membership", "product", "rji", "myday")
wanted: contextvars.ContextVar[bool] = contextvars.ContextVar("pay_in_parts", default=False)      # the header, set for each request beside the Idempotency-Key

def rules(db: Session) -> dict: r = db.get(M.KV, ("money", "parts")); return dict(r.value or {}) if r and isinstance(r.value, dict) else {}

def plan(db: Session, u: M.User | None, kind: str, amount: int, note: str = "") -> list[dict] | None:
    """The parts for this amount, from staff's numbers only. None: this can't be paid in parts."""
    from .realtime import feature
    r = rules(db).get(kind)
    if kind not in KINDS or not r or note.startswith(("renewal:", "change:")) or amount < r["least"] or feature(db, u, "payParts") is not True: return None
    n = r["count"]; first = -(-amount * r["first"] // 100); rest = amount - first; each = rest // (n - 1); now = M.now_ms()
    if first < 100 or each < 100: return None
    return [{"n": i + 1, "amount": first if i == 0 else each if i < n - 1 else rest - each * (n - 2), "due": now + i * r["days"] * DAY} for i in range(n)]

def under(db: Session, kind: str, ref: str) -> str:
    """What a part belongs to: switches, pauses, ways to pay and limits are those of the thing itself."""
    m = db.get(M.Order, ref) if kind == KIND else None; return m.kind if m else kind

def start(db: Session, u: M.User, *, kind: str, ref_id: str, creator_id: str | None, amount: int, currency: str, provider: str | None, description: str, note: str, on_created=None) -> dict:
    """From routes_money.create_order, after its checks and before any way to pay is chosen."""
    from sqlalchemy import text
    from .money_pauses import check_shown
    from .money_settled import may_begin
    from .routes_money import fee_quote
    if not (ps := plan(db, u, kind, amount, note)): raise HTTPException(409, "This can't be paid in parts. Nothing was charged")
    check_shown(db, u, kind); may_begin(db, u.id, creator_id); db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"payorder:{u.id}"})
    o = db.scalar(select(M.Order).where(M.Order.user_id == u.id, M.Order.kind == kind, M.Order.ref_id == ref_id, M.Order.provider == PROVIDER, M.Order.status == "created").limit(1))
    if not o:      # one running order for the same thing
        o = M.Order(id="ordp_" + M.nid("x")[2:], user_id=u.id, kind=kind, ref_id=ref_id, creator_id=creator_id, amount=amount, currency=currency, provider=PROVIDER, test_mode=False, note=note[:200], status="created")
        o.fee = fee_quote(db, kind, amount, creator_id)["platformFee"]; db.add(o); db.flush(); db.add(M.KV(ns=NS, key=o.id, value={"uid": u.id, "kind": kind, "total": amount, "parts": ps, "wait": rules(db)[kind]["wait"], "state": "open", "told": {}, "what": description[:120]}))
        if on_created: on_created(o)
        audit(db, u.handle, "order.create", f"{o.id} {kind} {amount} {currency} in {len(ps)} parts"); db.flush()
    return begin(db, u, o, provider)

def begin(db: Session, u: M.User, o: M.Order, provider: str | None = None) -> dict:
    """The next part's own payment, or the one that is open already."""
    from .routes_money import create_order
    v = _v(db, o.id); p = next((x for x in v["parts"] if not x.get("paidAt")), None)
    if o.status != "created" or v["state"] != "open" or not p: raise HTTPException(409, "Nothing is open here")
    def mine(x: M.Order):
        r = db.get(M.KV, (NS, o.id), populate_existing=True); ps = [dict(q) for q in r.value["parts"]]; ps[p["n"] - 1]["order"] = x.id; r.value = {**r.value, "parts": ps}
    tok = wanted.set(False)
    try: got = create_order(db, u, kind=KIND, ref_id=o.id, creator_id=None, amount=p["amount"], currency=o.currency, provider=provider, description=f"{v['what']}, part {p['n']} of {len(v['parts'])}", note=f"part:{p['n']}", on_created=mine)
    finally: wanted.reset(tok)
    return {**got, "parts": view(db, db.get(M.Order, o.id, populate_existing=True))}

def _v(db: Session, oid: str) -> dict:
    r = db.get(M.KV, (NS, oid), populate_existing=True)
    if not r: raise HTTPException(404, "Payment not found")
    return r.value

def view(db: Session, o: M.Order) -> dict | None:
    r = db.get(M.KV, (NS, o.id)) if o.provider == PROVIDER else None
    if not r: return None
    v = r.value; nxt = next((x for x in v["parts"] if not x.get("paidAt")), None); live = o.status == "created" and v["state"] == "open"; paid = sum(x["amount"] for x in v["parts"] if x.get("paidAt"))
    return {"id": o.id, "state": "done" if o.status in ("paid", "refunded", "chargeback") else "open" if live else "ended", "total": v["total"], "paid": paid, "left": v["total"] - paid if live else 0,
            "parts": [{"n": x["n"], "amount": x["amount"], "due": x["due"], "paidAt": x.get("paidAt"), "late": live and not x.get("paidAt") and x["due"] < M.now_ms() - DAY} for x in v["parts"]],
            "next": {"n": nxt["n"], "amount": nxt["amount"], "due": nxt["due"], "endsAt": nxt["due"] + v["wait"] * DAY} if live and nxt else None, "canStop": live}

# ---------------------------------------------------------------- money came
def main_of(db: Session, o: M.Order) -> M.Order | None: return db.get(M.Order, o.ref_id) if o.kind == KIND else None

def lock_all(db: Session, oid: str) -> M.Order | None:
    """Lock order: the parts by their ids, then the order itself (ordp_ stands after every ord_)."""
    from .pay_orders import locked
    r = db.get(M.KV, (NS, oid), populate_existing=True)
    for i in sorted(x["order"] for x in (r.value["parts"] if r else []) if x.get("order")): locked(db, i)
    return locked(db, oid)

def on_paid(db: Session, p: M.Order) -> bool:
    """From mark_paid, which holds the part. The last part pays the order itself."""
    from .journal import post, till
    from .pay_orders import alert, locked
    from .routes_money import mark_paid
    if p.kind != KIND: return False
    o = locked(db, p.ref_id); r = kv_lock(db, NS, p.ref_id); post(db, "part", [(till(p), None, p.amount), (HELD, None, -p.amount)], idem=f"part:{p.id}", ref=p.id, memo=f"part of {p.ref_id}", currency=p.currency, test_mode=p.test_mode)
    n = int((p.note or "part:0").split(":")[1]); ps = [dict(x) for x in r.value["parts"]]; x = ps[n - 1]
    if o.status != "created" or r.value["state"] != "open" or x.get("paidAt"):      # it had ended, or this part was paid twice: it goes back
        _send_back(db, p, "This part was paid after the order had ended or was paid already"); alert(db, p, "a part came that isn't needed any more: it is on the Refunds page to go back"); return True
    x.update(paidAt=p.paid_at, order=p.id); r.value = {**r.value, "parts": ps}
    if n == 1: o.test_mode = p.test_mode
    db.flush()
    if all(q.get("paidAt") for q in ps):
        r.value = {**r.value, "state": "done"}; db.flush(); mark_paid(db, o.id, PROVIDER)
    return True

# ---------------------------------------------------------------- money goes back
def _send_back(db: Session, p: M.Order, why: str) -> None:
    from .models_recon import Refund
    from .pay_notices import tell
    from .routes_recon import LIVE, refunded_sum
    left = p.amount - refunded_sum(db, p.id, LIVE)
    if left > 0 and p.status == "paid": r = Refund(order_id=p.id, amount=left, reason=why[:200], requested_by="system"); db.add(r); db.flush(); tell(db, p, "asked", key=f"{r.id}:asked")

def close(db: Session, oid: str, by: str, why: str) -> M.Order:
    from .pay_orders import UNRESOLVED
    o = lock_all(db, oid); r = kv_lock(db, NS, oid)
    if not o or not r.value or o.status != "created" or r.value["state"] != "open": raise HTTPException(409, "This isn't open any more")
    ids = [x["order"] for x in r.value["parts"] if x.get("order")]; ps = list(db.scalars(select(M.Order).where(M.Order.id.in_(ids or [""]))))
    if any(p.status in UNRESOLVED for p in ps): raise HTTPException(409, "We are still waiting to hear about one part. Try again in a minute")
    for p in ps:
        if p.status == "created": p.status = "voided"      # paid all the same: routes_money.late writes it down as owed
        else: _send_back(db, p, why)
    o.status = "voided"; r.value = {**r.value, "state": "ended", "endedAt": M.now_ms(), "why": why[:200]}; paid = sum(x["amount"] for x in r.value["parts"] if x.get("paidAt"))
    db.add(M.Notice(user_id=o.user_id, kind="payment", title="Your payment in parts has ended", body=f"₹{paid / 100:g} goes back to you in full. We tell you when it is sent." if paid else "Nothing was paid, so nothing has to go back.", route="PaymentResult", params={"orderId": o.id}))
    audit(db, by, "parts.end", f"{oid} {why}"[:300]); db.commit(); return o

def back_of(db: Session, oid: str) -> int:
    """What went back or is on its way back, on all parts."""
    from .models_recon import Refund
    from .routes_recon import LIVE
    return int(db.scalar(select(func.coalesce(func.sum(Refund.amount), 0)).join(M.Order, M.Order.id == Refund.order_id).where(M.Order.kind == KIND, M.Order.ref_id == oid, M.Order.status != "voided", Refund.status.in_(LIVE))) or 0)

def split_refund(db: Session, o: M.Order, amount: int, reason: str, by: str):
    """routes_recon.create_refund on an order paid in parts: the refunds are made on its part payments, the last one first."""
    from .models_recon import Refund
    from .routes_recon import LIVE, refunded_sum
    out = []; left = amount
    for p in sorted(db.scalars(select(M.Order).where(M.Order.kind == KIND, M.Order.ref_id == o.id, M.Order.status == "paid")), key=lambda p: p.paid_at or 0, reverse=True):
        n = min(left, p.amount - refunded_sum(db, p.id, LIVE))
        if n > 0: r = Refund(order_id=p.id, amount=n, reason=reason, requested_by=by); db.add(r); db.flush(); out.append(r); left -= n
    if left: raise HTTPException(409, "The parts don't cover this amount. Look at each part on the Refunds page")
    return out

def on_back(db: Session, p: M.Order, r, by: str) -> None:
    """A refund of a part was sent (routes_recon.finalize, which holds both orders): written on the order too, so its sale is taken back and what it opened ends."""
    from .models_recon import Refund
    from .routes_recon import finalize
    o = main_of(db, p)
    if not o or o.status not in ("paid", "refunded"): return
    m = Refund(id=r.id + "m", order_id=o.id, amount=r.amount, reason=(r.reason or "")[:200], requested_by=r.requested_by); db.add(m); db.flush(); finalize(db, m, "processed", r.provider_ref, "parts")

def returned(db: Session, p: M.Order, refund_id: str, amount: int):
    from .journal import post, till
    post(db, "refund", [(HELD, None, amount), (till(p), None, -amount)], idem=f"refund:{refund_id}", ref=refund_id, memo=f"back of part {p.id}", currency=p.currency, test_mode=p.test_mode)

# ---------------------------------------------------------------- the days
def tick(db: Session, now: int | None = None) -> int:
    """From the plans job. Told 3 days before and on the day; after staff's days to wait it ends. Runs also while the switch is off: what was begun is kept."""
    import datetime as dt
    now = now or M.now_ms(); n = 0
    for oid in db.scalars(select(M.KV.key).where(M.KV.ns == NS, M.KV.value["state"].as_string() == "open").order_by(M.KV.key)).all():
        r = db.get(M.KV, (NS, oid), populate_existing=True); v = r.value; p = next((x for x in v["parts"] if not x.get("paidAt")), None)
        if not p: continue
        if now > p["due"] + (v["wait"] if p["n"] > 1 else min(1, v["wait"])) * DAY:
            try: close(db, oid, "system", "A part wasn't paid in time"); n += 1
            except HTTPException: db.rollback()
            continue
        step = "day" if now >= p["due"] else "soon" if now >= p["due"] - 3 * DAY else None
        if p["n"] == 1 or not step or v["told"].get(str(p["n"])) in (step, "day"): continue
        ends = dt.datetime.fromtimestamp((p["due"] + v["wait"] * DAY) / 1000, dt.timezone(dt.timedelta(minutes=330))).strftime("%d %b %Y"); r.value = {**v, "told": {**v["told"], str(p["n"]): step}}
        db.add(M.Notice(user_id=v["uid"], kind="payment", title=f"Part {p['n']} of {len(v['parts'])}: ₹{p['amount'] / 100:g}", body=("It is due today. " if step == "day" else "It is due in 3 days. ") + f"Nothing is taken by itself. Not paid by {ends}: the order ends and all you paid goes back.", route="PaymentResult", params={"orderId": oid})); db.commit(); n += 1
    return n

# ---------------------------------------------------------------- the person
@router.get("/money/parts")
def offer(kind: str = Query(max_length=20), amount: int = Query(ge=100, le=100_000_000), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .money_pauses import shown
    ps = plan(db, u, kind, amount) if kind in KINDS and shown(db, u, kind) else None
    return {"parts": ps, "total": amount, "wait": rules(db)[kind]["wait"]} if ps else None

@router.post("/me/orders/{oid}/parts/pay")
def pay_next(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_my_orders import own
    return begin(db, u, own(db, u, oid))

@router.post("/me/orders/{oid}/parts/stop")
def stop(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_my_orders import own
    return view(db, close(db, own(db, u, oid).id, u.handle, "Stopped by the person"))

# ---------------------------------------------------------------- staff
FIN, READ = perm("finance"), perm("finance.read")
class RuleIn(BaseModel):
    on: bool; least: int = Field(ge=300, le=100_000_000); count: int = Field(ge=2, le=6); first: int = Field(ge=10, le=90); days: int = Field(ge=7, le=60); wait: int = Field(ge=1, le=30); reason: str = Field(min_length=5, max_length=300)

@router.get("/admin/money/parts")
def desk(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    from .money_pauses import NAMES
    from .realtime import feature
    v = rules(db); rs = db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["state"].as_string() == "open").order_by(M.KV.key).limit(200)).all(); os = {o.id: o for o in db.scalars(select(M.Order).where(M.Order.id.in_([r.key for r in rs] or [""])))}
    who = {x.id: x.handle for x in db.scalars(select(M.User).where(M.User.id.in_([r.value["uid"] for r in rs] or [""])))}
    return {"on": feature(db, None, "payParts") is True, "kinds": [{"kind": k, "name": NAMES[k], "rule": v.get(k)} for k in KINDS], "open": [{**view(db, os[r.key]), "handle": who.get(r.value["uid"]), "what": r.value["what"]} for r in rs if r.key in os]}

@router.put("/admin/money/parts/{kind}")
def put_rule(kind: str, b: RuleIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """on: false closes the kind at once, by one person; what was begun goes on. Opening or changing it: a second person."""
    from . import makerchecker as MC
    from .money_pauses import NAMES
    if kind not in KINDS: raise HTTPException(404, "This kind can't be paid in parts")
    if b.on and (g := MC.gate(db, a, "policy", "pay.parts", {"kind": kind, "b": b.model_dump()}, 0, f"{NAMES[kind]} in {b.count} parts from ₹{b.least / 100:g}: {b.first}% first, then every {b.days} days, {b.wait} days to wait. {b.reason}"[:300], always=True)): return g
    r = kv_lock(db, "money", "parts", {}); v = dict(r.value or {}); v.pop(kind, None)
    if b.on: v[kind] = b.model_dump(exclude={"on", "reason"})
    r.value = v; audit(db, a.handle, "pay.parts", f"{kind} {v.get(kind) or 'closed'} {b.reason}"[:300]); db.commit(); return desk(a, db)

class StopIn(BaseModel): reason: str = Field(min_length=5, max_length=200)

@router.post("/admin/money/parts/{oid}/stop")
def staff_stop(oid: str, b: StopIn, a: M.User = Depends(perm("refunds")), db: Session = Depends(get_db)):
    if not db.get(M.KV, (NS, oid)): raise HTTPException(404, "Not found")
    close(db, oid, a.handle, b.reason); return {"ok": True}

def _register():
    from . import makerchecker as MC
    def do(db, p, ap):
        from .price_book import may_approve_prices
        may_approve_prices(db, ap); return {"kinds": put_rule(p["kind"], RuleIn(**p["b"]), ap, db)["kinds"]}
    MC.register("pay.parts")(do); MC.LOOK.setdefault("pay.parts", "Payments, in parts: are the numbers of this kind the ones asked for?")
_register()
