"""Payments reconciliation + refunds (finance admin).

- Refunds: staff record a refund against a paid order, then mark it processed (with the provider's refund id) once the
  money has actually been returned in the Razorpay/Cashfree dashboard. Nothing here moves money by itself, so the
  ledger never claims a refund the provider has not made.
- Reconciliation: ledger self-checks, plus an optional comparison with a provider settlement export.
"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import models_recon as R
from .security import audit
from .perms import perm
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("refundSend", False); META.setdefault("refundSend", ("money", "vibeloop5", "high", []))      # a button for the payment company's own refund; without it staff send the money and write the number
router = APIRouter()
from . import refund_requests as _RR  # noqa: E402  EM-17-114/115 refund requests from the payer
router.include_router(_RR.router)
FIN = perm("finance")
STALE_MS = 24 * 3_600_000
LIVE = ("requested", "processing", "processed")  # refunds that hold back part of the order amount


def refund_json(r: R.Refund) -> dict:
    return {"id": r.id, "orderId": r.order_id, "amount": r.amount, "reason": r.reason, "status": r.status, "providerRef": r.provider_ref,
            "requestedBy": r.requested_by, "processedBy": r.processed_by, "at": r.at, "processedAt": r.processed_at}


def refunded_sum(db: Session, order_id: str, statuses=("processed",)) -> int:
    return db.scalar(select(func.coalesce(func.sum(R.Refund.amount), 0)).where(R.Refund.order_id == order_id, R.Refund.status.in_(statuses))) or 0


MISTAKE = "refund_mistake"      # KV, key = refund id: it was written down by mistake and never sent
AGAIN = "refund_again"      # KV, key = the new refund's id, value.of = the failed one that staff recorded again ("Record it again" on the Refunds page)

def over(db: Session, orders) -> dict[str, str]:
    """Failed refunds nobody waits for any more: {refund: the later one that took its place, or "mistake"}. Given back in parts: once the parts add up to it. The payer is told of what is still missing only,
    and staff are never led to give the same money back twice."""
    rows = db.scalars(select(R.Refund).where(R.Refund.order_id.in_({*orders} or {""}), R.Refund.status.in_((*LIVE, "failed"))).order_by(R.Refund.order_id, R.Refund.at, R.Refund.id)).all()
    out = dict.fromkeys(db.scalars(select(M.KV.key).where(M.KV.ns == MISTAKE, M.KV.key.in_([r.id for r in rows if r.status == "failed"] or [""]))), "mistake"); oid, waits, room = None, [], 0
    at = {r.id: r for r in rows}; told = {k.key: (k.value or {}).get("of") for k in db.scalars(select(M.KV).where(M.KV.ns == AGAIN, M.KV.key.in_([*at] or [""])))}
    told = {i: f for i, f in told.items() if out.get(i) != "mistake" and f in at and f not in out}; out |= {f: i for i, f in told.items()}      # staff said which one it is: no guess by amounts
    for r in rows:
        if r.order_id != oid: oid, waits, room = r.order_id, [], 0
        if r.id in told:
            if r.id not in out and r.status == "failed": waits.append(r)
            continue
        if r.id in out: continue
        if waits: room += r.amount
        while waits and room >= waits[0].amount: f = waits.pop(0); out[f.id] = r.id; room -= f.amount
        if not waits: room = 0
        if r.status == "failed": waits.append(r)
    return out


def locked_refund(db: Session, rid: str) -> tuple[R.Refund | None, M.Order | None]:
    """Order row first, then the refund row (the order every payment path uses), both re-read after the lock."""
    from .pay_orders import locked
    r = db.get(R.Refund, rid)
    if not r: return None, None
    o = locked(db, r.order_id)
    if o and o.kind == "part": locked(db, o.ref_id)      # its refund is written on the whole order too (pay_parts.on_back)
    from .locks import took
    took(db, "refund", rid); return db.get(R.Refund, rid, with_for_update=True, populate_existing=True), o

# ---------- refunds ----------
def rupees(p: int) -> str:
    from .raji_bills import rs
    return rs(p)

def came(db: Session, o: M.Order) -> int:
    """What came for this payment and may go back: all of a paid one; of a cancelled one what arrived all the same, which can be another amount (routes_money.owe_back)."""
    from .routes_money import AFTER
    if o.status == "voided": k = db.get(M.KV, (AFTER, o.id)); return int(k.value["amount"]) if k else 0
    return o.amount

def may_go_back(db: Session, o: M.Order) -> bool: return o.status == "paid" or o.status == "voided" and came(db, o) > 0

def ways(db: Session, orders: list[M.Order]) -> dict[str, str]:
    """How the money of each payment goes back. test: at once, through the test gateway. gateway: through the payment company, from the Refunds page (refundSend, OFF).
    hand: staff send it from the payment company's own page or from the bank, and write its number here."""
    from . import sandbox
    from .providers.adapters import ADAPTERS
    from .realtime import feature
    from .routes_integrations import get_config
    real = {o.id: o.provider for o in orders if o.provider_ref and not o.provider_ref.startswith("sbx_")}
    ready = {p for p in set(real.values()) if p in ADAPTERS and get_config(db, p)} if real and feature(db, None, "refundSend") is True else set()
    return {o.id: "test" if (o.provider_ref or "").startswith("sbx_") and sandbox.enabled() else "gateway" if real.get(o.id) in ready else "hand" for o in orders}

@router.get("/admin/money/orders/{oid}/back")
def order_back(oid: str, a: M.User = Depends(perm("refunds")), db: Session = Depends(get_db)):
    """What one payment was, what went back of it already and what can still go back: read before an amount is typed."""
    from .money_pauses import NAMES
    o = db.get(M.Order, oid)
    if not o: raise HTTPException(404, "There is no payment with this number")
    done, coming = refunded_sum(db, oid), refunded_sum(db, oid, ("requested", "processing"))
    return {"id": o.id, "name": NAMES.get(o.kind, "Test of our own UPI ID" if o.kind == "upi_test" else o.kind), "amount": o.amount, "status": o.status, "paidAt": o.paid_at, "provider": o.provider, "test": o.test_mode, "send": ways(db, [o])[o.id],
            "back": done, "coming": coming, "left": max(0, came(db, o) - done - coming) if may_go_back(db, o) else 0, **({"came": came(db, o)} if o.status == "voided" else {})}

class RefundIn(BaseModel):
    orderId: str = Field(max_length=40)
    amount: int | None = Field(default=None, gt=0)  # None = full remaining amount
    reason: str = Field(default="", max_length=200)
    line: str | None = Field(default=None, max_length=120)  # "<sku code> <postId>:<item>": which media unlock this pays back
    again: str | None = Field(default=None, max_length=40)  # the failed refund this one takes the place of
    ticket: str | None = Field(default=None, max_length=40)  # the person's refund request this answers; closed together with the refund

@router.get("/admin/money/orders/{oid}/media-lines")
def order_media_lines(oid: str, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """What a part refund of this order can name (empty: no media unlocks, nothing to choose)."""
    from . import price_book as PB
    o = db.get(M.Order, oid)
    if not o: raise HTTPException(404, "Order not found")
    return PB.named_lines(db, o)

@router.post("/admin/money/refunds")
def create_refund(b: RefundIn, a: M.User = Depends(perm("refunds")), db: Session = Depends(get_db)):
    from .pay_orders import locked
    from . import pay_parts
    if b.orderId.startswith("ordp_"): pay_parts.lock_all(db, b.orderId)      # lock order: its parts first
    o = locked(db, b.orderId)   # two requests at once: the second counts the first one's amount
    if not o: raise HTTPException(404, "Order not found")
    if not may_go_back(db, o): raise HTTPException(409, f"Only paid orders can be refunded (status: {o.status})")
    if o.provider == "play": raise HTTPException(409, "Google Play took this payment. Refund it in Play Console: it is written down here by itself within an hour.")
    case = _RR.case_for(db, o, b.ticket) if b.ticket else None   # under the order's lock: one request is answered once
    if o.kind == "part" and (m := db.get(M.Order, o.ref_id)) and m.status == "created": raise HTTPException(409, "This is a part of an order that isn't complete. End that order: then all its parts go back")
    in_parts = o.provider == pay_parts.PROVIDER
    whole = came(db, o); remaining = whole - (pay_parts.back_of(db, o.id) if in_parts else refunded_sum(db, o.id, LIVE))
    amount = b.amount or remaining
    if remaining <= 0: raise HTTPException(409, "Order is already fully refunded or has refunds pending")
    if amount > remaining: raise HTTPException(400, f"Only {rupees(remaining)} of this payment can still go back")
    was = db.get(R.Refund, b.again) if b.again else None
    if b.again and (not was or was.order_id != o.id or was.status != "failed"): raise HTTPException(409, "The refund to record again is not a failed one of this payment. Load the page again")
    from . import price_book as PB
    ids = [x["line"] for x in PB.named_lines(db, o)]
    if b.line and b.line != "other" and b.line not in ids: raise HTTPException(400, "That line isn't on this order")
    if ids and not b.line and amount < remaining:   # a part refund never guesses which unlock it pays back
        raise HTTPException(400, {"message": "Say which line this refund pays back", "lines": [*ids, "other"]})
    from . import service_credits as SC
    from . import makerchecker as MC  # threshold is on the order's total refunded incl. this one, so splitting a refund doesn't dodge it
    if (g := MC.gate(db, a, "refund", "refund.create", {**b.model_dump(), "amount": amount}, whole - remaining + amount, f"refund {amount} on order {o.id} — {b.reason}")): return g
    if in_parts: r = pay_parts.split_refund(db, o, amount, b.reason.strip(), a.handle)[0]
    else: r = R.Refund(order_id=o.id, amount=amount, reason=b.reason.strip(), requested_by=a.handle); db.add(r); db.flush()
    if was and was.amount == amount: db.add(M.KV(ns=AGAIN, key=r.id, value={"of": was.id}))      # another amount is a part, or something else: then the sums decide (over)
    packs = [x["line"] for x in PB.pack_lines(db, o)] if o.status == "paid" else []
    if packs and (not b.line or b.line in packs): SC.take_back(db, o.user_id, o.id, r.id, PB.credits_in(db, o, amount, b.line, remaining))      # a refused one leaves no refund either
    if b.line in ids: db.add(M.KV(ns="refundline", key=r.id, value={"line": b.line}))
    from .routes_advertisers import topup_refund; topup_refund(db, o, r, True, ask=True)
    from .shop_pay import wallet_refund; wallet_refund(db, o, r, True, ask=True)
    credited = SC.paid_back(db, o, r)
    case = case or (_RR.open_case(db, o) if amount == remaining else None)   # all of it paid back without opening the request: nothing is left to decide
    if case: _RR.close(db, case, r, a.handle)
    audit(db, a.handle, "refund.request", f"{r.id} order {o.id} amount {amount}"); from .pay_notices import tell; tell(db, o, "asked", key=f"{r.id}:asked"); db.commit()
    return {**refund_json(r), "remaining": remaining - amount,
            "message": "Paid back in service credits. No money is sent." if credited else "Recorded. Return the money in the provider dashboard, then mark this refund processed with the provider refund id."}

class RefundUpdate(BaseModel):
    status: Literal["processed", "failed"]
    providerRef: str = Field(default="", max_length=80)
    mistake: bool = False      # with "failed", for one that was not sent: it was written down by mistake (another payment, another amount). The payer isn't told that it is still coming

def finalize(db: Session, r: R.Refund, status: str, ref: str | None, by: str) -> M.Order | None:
    """requested/processing → processed (ledger reversal, order refunded when fully refunded, payer notified) or failed."""
    r, o = locked_refund(db, r.id)
    if r.status == "failed" and status == "processed" and by.startswith(("webhook:", "provider:", "sync:")):
        from .pay_orders import alert   # the money did go back: the books follow the gateway, and a person is told
        if o: alert(db, o, f"refund {r.id} was marked failed here, but the gateway says it was paid out; check that no second refund was sent")
        audit(db, by, "refund.failed_was_paid", f"{r.id} order {r.order_id} amount {r.amount}")
    elif r.status in ("processed", "failed"): return o   # someone else finished it while this caller waited for the lock
    r.status, r.processed_by, r.processed_at = status, by, M.now_ms()
    if ref: r.provider_ref = ref[:80]
    db.flush()
    if o and o.status == "voided":      # nothing was bought: only the money that came after the cancel goes, no wallet, sale, plan or tax with it
        if status == "processed":
            from .journal import post, till
            post(db, "late_back", [("to_give_back", None, r.amount), (till(o), None, -r.amount)], idem=f"refund:{r.id}", ref=r.id, memo=f"back of the cancelled payment {o.id}", currency=o.currency, test_mode=o.test_mode)
            db.add(M.Notice(user_id=o.user_id, kind="payment", title="Refund processed", body=f"₹{r.amount / 100:g} is on its way back to you.", route="Payments"))
            from .pay_notices import tell; tell(db, o, "refund", r.amount, f"{r.id}:refund")
        audit(db, by, f"refund.{status}", f"{r.id} order {r.order_id} ref {r.provider_ref or '-'}"); return o
    if o and o.kind == "service":
        from . import service_credits as SC; SC.refund_settled(db, o, r.id, status)
    if status == "failed":
        from .routes_advertisers import topup_refund; topup_refund(db, o, r, False)
        from .shop_pay import wallet_refund; wallet_refund(db, o, r, False)
    if status == "processed" and o:
        from . import ledger; ledger.record_refund(db, o, r.id, r.amount)  # reverse creator + platform shares proportionally
        if by != "parts":      # on an order paid in parts the person was told with the part
            db.add(M.Notice(user_id=o.user_id, kind="payment", title="Refund processed", body=f"₹{r.amount / 100:g} is on its way back to you.", route="Payments"))
            from .pay_notices import tell; tell(db, o, "refund", r.amount, f"{r.id}:refund")
        if o.status == "chargeback":
            from .pay_orders import alert
            alert(db, o, "a refund completed on an order that was already charged back; the money may have gone back twice")
        if refunded_sum(db, o.id) >= o.amount and o.status == "paid":   # a chargeback stays a chargeback
            o.status = "refunded"
            if (case := _RR.open_case(db, o)): _RR.close(db, case, r, by)   # refunds the server makes itself end here too
            if o.kind == "subscription":
                from .plan_now import money_back; money_back(db, o, by)
                for s in db.scalars(select(M.Subscription).where(M.Subscription.order_id == o.id, M.Subscription.status == "active")):
                    from .routes_subs import event
                    s.status = "cancelled"; event(db, s, "cancelled", "payment refunded", by)
        if o.kind == "myday" and o.status == "refunded":
            from .my_day import on_money_back as _myday_back; _myday_back(db, o)      # what the order bought in My Day ends with a full refund
        if o.kind in ("shop_fee", "lift_fee") and o.status == "refunded":
            from .shop_pay import fee_returned; fee_returned(db, o)
        if o.kind in ("join_fee", "join_second", "edition_fee") and o.status == "refunded":
            from .join_fee import money_gone; money_gone(db, o)
        if o.kind == "shop_banner" and o.status == "refunded":
            from .shop_banners import banner_money_back; banner_money_back(db, o)      # the banner stops
        if o.kind == "shop" and o.status == "refunded":
            from .biz_tools import shop_money_back; shop_money_back(db, o)      # the chat's pay request says refunded
        if o.kind == "ticket" and o.status == "refunded":
            from .live_tickets import on_ticket_back; on_ticket_back(db, o)
        if o.kind == "brief" and o.status == "refunded":
            from .marketplace import on_money_back as _brief_back; _brief_back(db, o)
        if o.kind == "rji" and o.status == "refunded":
            from .rji_plans import on_money_back; on_money_back(db, o)      # the RAJI plan this order bought ends with a full refund
        if o.kind == "part":
            from .pay_parts import on_back; on_back(db, o, r, by)
        if o.kind == "service":
            from . import price_book as PB; PB.on_refunded(db, o, r, o.status == "refunded")
        from .routes_earn import on_membership_back; on_membership_back(db, o)
    audit(db, by, f"refund.{status}", f"{r.id} order {r.order_id} ref {r.provider_ref or '-'}")
    return o

HELD = "refund_held_again"   # KV, key = refund id, written under the order's lock: the gateway contradicted itself about it
def _held_again(db: Session, rid: str) -> bool: return db.scalar(select(M.KV.key).where(M.KV.ns == HELD, M.KV.key == rid)) is not None

@router.put("/admin/money/refunds/{rid}")
def update_refund(rid: str, b: RefundUpdate, a: M.User = Depends(perm("refunds.approve")), db: Session = Depends(get_db)):
    """Manual settlement (refund done in the provider dashboard). Provider-sent refunds settle via webhook or sync."""
    r0 = db.get(R.Refund, rid, populate_existing=True)
    if r0 and b.status == "failed" and r0.status == "processing" and (not r0.provider_ref or _held_again(db, rid)):   # sent, answer lost: "failed" frees the amount for another refund
        _clearly_failed(db, rid)
        from . import makerchecker as MC   # owner decision 47; the second person's click asks the gateway again
        if (g := MC.gate(db, a, "refund", "refund.fail_unclear", {"rid": rid}, r0.amount, f"mark unclear refund {rid} failed ({r0.amount} on {r0.order_id})", always=True)): return g
    r, _ = locked_refund(db, rid)
    if not r: raise HTTPException(404, "Refund not found")
    if r.status not in ("requested", "processing"): raise HTTPException(409, f"Refund is already {r.status}")
    if b.mistake and (b.status != "failed" or r.status != "requested"): raise HTTPException(409, "Only a refund that was not sent yet can be taken back as a mistake")
    if b.status == "processed" and not (b.providerRef.strip() or r.provider_ref): raise HTTPException(400, "providerRef (the provider's refund id) is required")
    o = finalize(db, r, b.status, b.providerRef.strip() or None, a.handle)
    if b.mistake: db.add(M.KV(ns=MISTAKE, key=r.id, value={"by": a.handle, "at": M.now_ms()})); _RR.again(db, r, a.handle); audit(db, a.handle, "refund.mistake", f"{r.id} order {r.order_id} amount {r.amount}")
    db.commit(); return {**refund_json(r), "orderStatus": o.status if o else None}

from . import makerchecker as _MC

def _look_up(db: Session, r: R.Refund) -> dict | None:
    """Ask the gateway for the refund carrying our id. No transaction is open during the call. Raises ProviderError when it can't say."""
    from .providers.adapters import adapter
    from .providers.common import ProviderError
    from .routes_integrations import get_config
    from . import sandbox
    o = db.get(M.Order, r.order_id); cfg = get_config(db, o.provider) if o else None
    if not o or not o.provider_ref or (o.provider_ref.startswith("sbx_") and sandbox.enabled()) or not cfg: raise ProviderError("Nothing to ask the gateway about")
    prov, args, amount = o.provider, dict(link_id=o.provider_ref, refund_id=r.id), r.amount
    db.commit()
    try: x = adapter(prov).find_refund(cfg, **args)
    except (KeyError, TypeError, ValueError, AttributeError): raise ProviderError("The gateway sent an unreadable answer")
    if x and x["amount"] != amount: raise ProviderError(f"The gateway's refund is {x['amount']}, ours is {amount}")
    return x

def _clearly_failed(db: Session, rid: str):
    from .providers.common import ProviderError
    from .db import SessionLocal
    try:
        with SessionLocal() as s: x = _look_up(s, s.get(R.Refund, rid))   # own session: _look_up commits, and an approval in progress must keep its lock
    except ProviderError as e: raise HTTPException(409, f"Can't mark it failed: {e}")
    if not x: raise HTTPException(409, "Can't mark it failed: the gateway lists no refund with our id, which doesn't prove none was sent. Check its dashboard")
    if x["status"] != "failed": raise HTTPException(409, f"Can't mark it failed: the gateway says it is {x['status']}")

def _exec_fail_unclear(db, p, ap): return update_refund(p["rid"], RefundUpdate(status="failed"), ap, db)   # looks it up again at approval time
_MC.register("refund.fail_unclear")(_exec_fail_unclear)

@router.post("/admin/money/refunds/{rid}/send")
def send_refund(rid: str, a: M.User = Depends(perm("refunds.approve")), db: Session = Depends(get_db)):
    """Send a requested refund through the order's provider (Razorpay/Cashfree; test mode on staging). The refund
    becomes `processing` and settles from the provider's refund webhook (or the scheduled sync)."""
    from .routes_integrations import get_config
    from .providers.adapters import adapter
    from .providers.common import ProviderError
    from .providers.common import ProviderRefused
    r, o = locked_refund(db, rid)
    if not r: raise HTTPException(404, "Refund not found")
    if r.status != "requested": raise HTTPException(409, f"Refund is {r.status}")
    if o and not may_go_back(db, o): raise HTTPException(409, f"This order is {o.status}; check the gateway before sending money back")
    if o and refunded_sum(db, o.id, LIVE) > came(db, o): raise HTTPException(409, "Another refund of this order is held or paid, so this one would send back more than was paid. Mark it failed")
    if not o or not o.provider_ref: raise HTTPException(409, "Order has no provider payment reference — refund it manually")
    from . import sandbox
    if o.provider_ref.startswith("sbx_") and sandbox.enabled():  # sandbox payment → sandbox refund, settles at once
        r.status, r.provider_ref = "processing", sandbox.ref("RF", r.id)
        audit(db, a.handle, "refund.sent", f"{r.id} via sandbox ref {r.provider_ref}")
        finalize(db, r, "processed", r.provider_ref, "sandbox"); db.commit()
        return {**refund_json(r), "orderStatus": o.status}
    cfg = get_config(db, o.provider)
    if not cfg: raise HTTPException(409, f"{o.provider} isn't configured")
    # Claimed and committed before the call: a second click finds it "processing" and can't send the money twice.
    r.status, r.provider_ref, args = "processing", None, dict(link_id=o.provider_ref, amount=r.amount, refund_id=r.id)
    prov, by = o.provider, a.handle; audit(db, by, "refund.sending", f"{r.id} via {prov}"); db.commit()
    try: res = adapter(prov).refund(cfg, **args)
    except Exception as e:  # noqa: BLE001
        db.rollback(); r, o = locked_refund(db, rid); refused = isinstance(e, ProviderRefused)
        if refused and r.status == "processing" and not r.provider_ref: r.status = "requested"
        audit(db, by, "refund.refused" if refused else "refund.unclear", f"{rid} {str(e) if isinstance(e, ProviderError) else type(e).__name__}"[:200]); db.commit()
        if refused: raise HTTPException(502, str(e))
        raise HTTPException(503, "The gateway gave no clear answer, so this refund may have been sent. It can't be sent again from here; it is checked automatically, and the gateway's dashboard shows it")
    r, o = locked_refund(db, rid)
    if r.status != "processing":   # its webhook was faster. It stays, unless it said "failed" and the answer says the money went: two words of the gateway against each other, then the money counts
        if r.status == "failed" and res["status"] == "processed": finalize(db, r, "processed", res.get("ref"), f"provider:{o.provider}")
        elif r.status == "failed" and res["status"] == "processing": _unsettle(db, r, o, res.get("ref"), f"provider:{o.provider}")
        db.commit(); return {**refund_json(r), "orderStatus": o.status}
    r.provider_ref = (res.get("ref") or r.id)[:80]
    audit(db, a.handle, "refund.sent", f"{r.id} via {o.provider} ref {r.provider_ref}")
    if res["status"] != "processing": finalize(db, r, res["status"], res.get("ref"), f"provider:{o.provider}")
    db.commit()
    return {**refund_json(r), "orderStatus": o.status}

def _unsettle(db: Session, r: R.Refund, o: M.Order | None, ref: str | None, by: str):
    """Its webhook said "failed", the gateway's own answer says it is on its way. Which is newer nobody can know, so the amount is held again (no second refund) and the poll looks it up
    until the gateway says one of the two; a person may call it failed only with the second one, as any unclear refund. The caller holds both rows."""
    from .pay_orders import alert
    r.status, r.processed_by, r.processed_at = "processing", None, None
    from .routes_advertisers import topup_refund; topup_refund(db, o, r, True)
    if ref: r.provider_ref = str(ref)[:80]
    others = [i for i in db.scalars(select(R.Refund.id).where(R.Refund.order_id == r.order_id, R.Refund.id != r.id, R.Refund.status.in_(LIVE)).order_by(R.Refund.id))]
    if o: alert(db, o, f"refund {r.id}: the gateway said failed and then that it is on its way; it is held again and looked up" + (f"; there is also {', '.join(others)}" if others else ""))
    db.merge(M.KV(ns=HELD, key=r.id, value={"at": M.now_ms(), "by": by}))
    audit(db, by, "refund.held_again", f"{r.id} ref {r.provider_ref or '-'}"); db.flush()

def on_refund_event(db: Session, provider: str, ev: dict) -> R.Refund | None:
    """Verified provider refund webhook → settle our refund (idempotent)."""
    r, _ = locked_refund(db, ev["refundId"])   # order row, then refund row, as every money path: a manual settle at the same moment waits, then sees it settled (no deadlock)
    if not r or (r.status == "processed") or (r.status == "failed" and ev["status"] != "processed"): return r
    o = db.get(M.Order, r.order_id)
    if not o or o.provider != provider: return None
    if ev["status"] == "failed":   # the gateway contradicted itself about this one: an old "failed" that comes once more frees nothing; only the poll, or a second person, calls it failed
        if _held_again(db, r.id): return r
    finalize(db, r, ev["status"], ev.get("ref"), f"webhook:{provider}")
    return r

def sync_processing(db: Session) -> dict:
    """Poll the provider for refunds stuck in processing (missed webhooks, lost answers). One refund at a time, in id order: read, end the
    transaction, ask the gateway, then lock and write, commit. No lock or transaction is held while a gateway is called. Commits."""
    from .routes_integrations import get_config
    from .providers.adapters import adapter
    from .providers.common import ProviderError
    done = {"checked": 0, "settled": 0, "errors": 0}
    ids = list(db.scalars(select(R.Refund.id).where(R.Refund.status == "processing").order_by(R.Refund.id))); db.commit()
    for rid in ids:
        r = db.get(R.Refund, rid, populate_existing=True); o = db.get(M.Order, r.order_id, populate_existing=True) if r else None
        cfg = get_config(db, o.provider) if o else None
        if not r or r.status != "processing" or not cfg: db.commit(); continue
        done["checked"] += 1; prov, ref, link = o.provider, r.provider_ref, o.provider_ref
        try:
            if ref:
                mod = adapter(prov); db.commit()  # an unknown gateway is an error here, never another gateway
                st = mod.refund_status(cfg, ref) if prov == "razorpay" else mod.refund_status(cfg, link_id=link, refund_id=rid)
            else:
                x = _look_up(db, r); st = x["status"] if x else "processing"; ref = x["ref"] if x else None
        except ProviderError: db.rollback(); done["errors"] += 1; continue
        except Exception: log.exception("refund %s could not be checked", rid); db.rollback(); done["errors"] += 1; continue
        seen = st == "processing" and bool(ref)   # the gateway itself says "on its way" (None found says nothing)
        if st != "processing": finalize(db, r, st, ref, f"sync:{prov}"); done["settled"] += 1
        elif ref and not r.provider_ref:
            r, _ = locked_refund(db, rid)
            if r.status == "processing" and not r.provider_ref: r.provider_ref = str(ref)[:80]
        if seen:
            r, o = locked_refund(db, rid)
            if r.status == "failed": _unsettle(db, r, o, ref, f"sync:{prov}")
        db.commit()
    return done

@router.get("/admin/money/refunds")
def list_refunds(status: str | None = None, orderId: str | None = None, limit: int = 100, before: int | None = Query(None, ge=1), a: M.User = Depends(perm("refunds")), db: Session = Depends(get_db)):
    """Newest first, `limit` at a time; `before` (the `at` of the last one shown) gives the older page."""
    q = select(R.Refund).order_by(R.Refund.at.desc()).limit(max(1, min(limit, 500)))
    if before: q = q.where(R.Refund.at < before)
    if status: q = q.where(R.Refund.status == status)
    if orderId: q = q.where(R.Refund.order_id == orderId)
    from .money_pauses import NAMES
    rows = db.scalars(q).all(); of = {o.id: o for o in db.scalars(select(M.Order).where(M.Order.id.in_({r.order_id for r in rows})))} if rows else {}; how = ways(db, list(of.values())); done = over(db, {r.order_id for r in rows if r.status == "failed"})      # again: the refund that took a failed one's place, or "mistake"
    return [{**refund_json(r), **({"again": done[r.id]} if r.id in done else {}), **({"name": NAMES.get(o.kind, "Test of our own UPI ID" if o.kind == "upi_test" else o.kind), "orderAmount": o.amount, "orderStatus": o.status, "provider": o.provider, "test": o.test_mode, "send": how[o.id]} if (o := of.get(r.order_id)) else {})} for r in rows]


# ---------- reconciliation ----------
def _issue(kind: str, severity: str, order_id: str | None, detail: str) -> dict:
    return {"kind": kind, "severity": severity, "orderId": order_id, "detail": detail}

MOST = 2000      # issues kept per run

def ledger_check(db: Session) -> tuple[dict, list]:
    now = M.now_ms(); issues: list[dict] = []
    # Only orders with something to say are read, the serious ones first; the database adds up the rest (there can be millions).
    from .models_ads import AdWalletEntry as W
    O = M.Order; back = select(R.Refund.order_id, func.sum(R.Refund.amount).label("n")).where(R.Refund.status == "processed").group_by(R.Refund.order_id).subquery()
    rf = func.coalesce(back.c.n, 0); done = O.status.in_(("paid", "refunded")); no_sub = and_(O.kind == "subscription", ~exists().where(M.Subscription.order_id == O.id))
    in_wallet = and_(O.kind == "ad_topup", O.status != "voided", or_(rf > 0, O.status == "chargeback"), ~exists().where(W.order_id == O.id, W.kind == "topup_back"))
    stale = and_(O.status == "created", O.at < now - STALE_MS, O.provider != "parts"); serious = or_(
        and_(O.status.in_(("creating", "unknown")), O.at < now - 3_600_000), and_(done, or_(O.paid_at.is_(None), O.fee < 0, O.fee > O.amount, no_sub)), in_wallet,
        and_(rf > O.amount, O.status != "voided"), and_(O.status == "refunded", rf < O.amount), and_(O.status == "paid", O.amount > 0, rf >= O.amount))
    look = select(O, rf, no_sub, in_wallet).outerjoin(back, back.c.order_id == O.id).where(~O.note.startswith("demo"))
    rows = db.execute(look.where(serious).order_by(O.at.desc()).limit(MOST)).all()
    rows += db.execute(look.where(~serious, or_(stale, and_(done, O.test_mode.is_(True)))).order_by(O.at.desc()).limit(MOST - len(rows))).all() if len(rows) < MOST else []
    for o, ref, lost, kept in rows:
        if o.status in ("creating", "unknown") and o.at < now - 3_600_000:
            issues.append(_issue("payment_unknown", "error", o.id, "The gateway never gave a clear answer: check it and use Recheck. The customer may have paid"))
        if o.status == "created" and o.at < now - STALE_MS and o.provider != "parts":
            issues.append(_issue("stale_unpaid", "info", o.id, "Created over 24h ago and never confirmed paid — expire or check the provider"))
        if o.status in ("paid", "refunded"):
            if not o.paid_at: issues.append(_issue("paid_without_time", "warn", o.id, "Paid order has no paid_at"))
            if o.fee < 0 or o.fee > o.amount: issues.append(_issue("bad_fee", "error", o.id, f"Fee {o.fee} outside 0..{o.amount}"))
            if lost: issues.append(_issue("subscription_missing", "error", o.id, "Paid subscription order has no subscription row"))
            if o.test_mode: issues.append(_issue("test_mode_paid", "info", o.id, "Paid in provider test mode — no real money"))
        if kept: issues.append(_issue("topup_refund_in_wallet", "error", o.id, "The money went back, but it is still in the ad wallet (from before this was taken out by itself)"))
        if ref > (came(db, o) if o.status == "voided" else o.amount): issues.append(_issue("over_refunded", "error", o.id, f"Refunded {ref} > amount {o.amount}"))
        if o.status == "refunded" and ref < o.amount: issues.append(_issue("refund_status_mismatch", "error", o.id, f"Marked refunded but only {ref} of {o.amount} processed"))
        if o.status == "paid" and o.amount and ref >= o.amount: issues.append(_issue("refund_status_mismatch", "warn", o.id, "Fully refunded but still marked paid"))
    for r in db.scalars(select(R.Refund).where(R.Refund.status == "processing", R.Refund.provider_ref.is_(None))):
        issues.append(_issue("refund_unclear", "error", r.order_id, f"Refund {r.id}: no clear answer from the gateway. It may have been paid out. Check its dashboard"))
    from . import journal
    issues += journal.integrity_issues(db)  # double-entry book: unbalanced entries, creator_payable vs sub-ledger
    from . import money_sending; issues += money_sending.book_issues(db)      # what stores and delivery people are to get
    tb = journal.trial_balance(db, include_test=True)
    count = db.scalar(select(func.count()).select_from(O).where(~O.note.startswith("demo"))) or 0
    real, gross, fees, refunds = (int(x or 0) for x in db.execute(select(func.count(), func.sum(O.amount), func.sum(O.fee), func.sum(rf)).select_from(O).outerjoin(back, back.c.order_id == O.id)
                                                                  .where(~O.note.startswith("demo"), done, O.test_mode.is_(False), O.provider.not_in(("credits", "parts")))).one())
    summary = {"orders": count, "paidOrders": real, "gross": gross, "fees": fees, "refunded": refunds, "more": len(rows) >= MOST,
               "net": gross - refunds, "pendingRefunds": db.scalar(select(func.count()).select_from(R.Refund).join(O, O.id == R.Refund.order_id).where(R.Refund.status == "requested", O.test_mode.is_(False))) or 0,
               "issues": len(issues), "errors": sum(1 for i in issues if i["severity"] == "error"), "currency": "INR",
               "journalBalanced": tb["balanced"], "note": "Live-mode orders only in money totals; test-mode, labelled demo orders and orders paid with service credits are excluded." + (" There are more issues than these: the counts are minimums." if len(rows) >= MOST else "")}
    issues.sort(key=lambda i: ("error", "warn", "info").index(i["severity"]))      # a stored run keeps the first 2000
    return summary, issues

def _save(db: Session, a: M.User, kind: str, summary: dict, issues: list) -> dict:
    run = R.ReconRun(by=a.handle, kind=kind, summary=summary, issues=issues[:2000])
    db.add(run); audit(db, a.handle, f"recon.{kind}", f"{run.id} issues {len(issues)}"); db.commit()
    return {"id": run.id, "kind": kind, "at": run.at, "summary": summary, "issues": issues}

@router.post("/admin/money/reconcile")
def reconcile(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    summary, issues = ledger_check(db)
    return _save(db, a, "ledger", summary, issues)

class SettlementRow(BaseModel):
    orderId: str = Field(max_length=40)
    amount: int = Field(ge=0)  # minor units actually settled for this order (before provider fees)

class SettlementIn(BaseModel):
    provider: Literal["razorpay", "cashfree", "phonepe", "paytm", "payu"]
    rows: list[SettlementRow] = Field(max_length=20000)
    fromMs: int | None = None  # with toMs: our paid orders in this window must appear in the file
    toMs: int | None = None

@router.post("/admin/money/reconcile/settlement")
def reconcile_settlement(b: SettlementIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    issues: list[dict] = []; seen: set[str] = set(); matched = 0
    for row in b.rows:
        if row.orderId in seen: issues.append(_issue("duplicate_in_settlement", "warn", row.orderId, "Order appears more than once in the file")); continue
        seen.add(row.orderId)
        o = db.get(M.Order, row.orderId)
        if not o or o.provider != b.provider: issues.append(_issue("missing_in_ledger", "error", row.orderId, f"Settled by {b.provider} but not in our ledger")); continue
        if o.status not in ("paid", "refunded"): issues.append(_issue("unpaid_in_ledger", "error", o.id, f"Settled but our status is {o.status} — a webhook may have been missed")); continue
        expected = o.amount - refunded_sum(db, o.id)
        if row.amount not in (o.amount, expected): issues.append(_issue("amount_mismatch", "error", o.id, f"Settled {row.amount}, ledger {o.amount} (after refunds {expected})"))
        else: matched += 1
    if b.fromMs is not None and b.toMs is not None:
        q = select(M.Order).where(M.Order.provider == b.provider, M.Order.status == "paid", M.Order.test_mode.is_(False),
                                  M.Order.paid_at >= b.fromMs, M.Order.paid_at <= b.toMs, ~M.Order.note.startswith("demo"))
        for o in db.scalars(q):
            if o.id not in seen: issues.append(_issue("missing_in_settlement", "warn", o.id, "Paid in our ledger but not in the settlement file"))
    summary = {"provider": b.provider, "rows": len(b.rows), "matched": matched, "issues": len(issues), "errors": sum(1 for i in issues if i["severity"] == "error")}
    return _save(db, a, "settlement", summary, issues)

@router.get("/admin/money/reconcile/runs")
def runs(limit: int = 20, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    q = select(R.ReconRun).order_by(R.ReconRun.at.desc()).limit(max(1, min(limit, 100)))
    return [{"id": r.id, "kind": r.kind, "by": r.by, "at": r.at, "summary": r.summary, "issueCount": len(r.issues or [])} for r in db.scalars(q)]

@router.get("/admin/money/reconcile/runs/{run_id}")
def run_detail(run_id: str, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    r = db.get(R.ReconRun, run_id)
    if not r: raise HTTPException(404, "Run not found")
    return {"id": r.id, "kind": r.kind, "by": r.by, "at": r.at, "summary": r.summary, "issues": r.issues}


# ---------- scheduled reconciliation ----------
import logging, threading
from sqlalchemy import text
from .db import SessionLocal
log = logging.getLogger("vibeloop.recon")
RECON_LOCK = 0x5B5C0051
RECON_DEFAULTS = {"enabled": True, "hourUtc": 21, "syncRefunds": True}  # 21:00 UTC = 02:30 IST

def recon_settings(db: Session) -> dict:
    row = db.get(M.KV, ("money", "recon")); return {**RECON_DEFAULTS, **((row.value if row else None) or {})}

def scheduled_run(db: Session, force: bool = False) -> dict | None:
    """Once a day at hourUtc: sync refunds stuck in processing, then a ledger reconciliation saved as a run.
    One worker at a time (advisory lock); skipped if today's run already happened."""
    cfg = recon_settings(db)
    import datetime as dt
    def due() -> bool:
        t, last = dt.datetime.now(dt.timezone.utc), db.scalar(select(func.max(R.ReconRun.at)).where(R.ReconRun.kind == "scheduled")) or 0
        return force or (cfg["enabled"] and t.hour == cfg["hourUtc"] and M.now_ms() - last >= 20 * 3_600_000)
    if not due(): return None
    sync = sync_processing(db) if cfg["syncRefunds"] else None   # before the run's lock: it asks gateways, and it commits
    if not db.scalar(text("SELECT pg_try_advisory_xact_lock(:k)"), {"k": RECON_LOCK}): return None
    if not due(): db.rollback(); return None   # another worker finished today's run meanwhile
    summary, issues = ledger_check(db)
    summary["refundSync"] = sync
    run = R.ReconRun(by="scheduler", kind="scheduled", summary=summary, issues=issues[:2000]); db.add(run)
    if summary.get("errors"):
        for u in db.scalars(select(M.User).where(M.User.role == "owner")):
            db.add(M.Notice(user_id=u.id, kind="system", title=f"Nightly reconciliation: {summary['errors']} errors", body="See Admin → Money → Reconciliation.", route="Admin"))
    db.commit()
    return {"id": run.id, "summary": summary, "issues": len(issues)}

def _settle_due(db: Session) -> bool:
    """Once a day per worker group: KV money/settleSync remembers the last UTC day synced."""
    import datetime as dt
    today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    if not db.scalar(text("SELECT pg_try_advisory_xact_lock(:k)"), {"k": RECON_LOCK + 7}): return False
    r = db.get(M.KV, ("money", "settleSync"))
    if r and (r.value or {}).get("day") == today: return False
    db.merge(M.KV(ns="money", key="settleSync", value={"day": today})); return True

def recon_loop(stop: threading.Event, every_sec: int = 600):
    while not stop.wait(every_sec):
        db = SessionLocal()
        try:
            from . import deferral
            deferral.release_due(db); db.commit()  # LS-5: earn subscription revenue day by day
        except Exception: log.exception("deferred revenue release failed"); db.rollback()
        try:
            from . import affiliate_payout
            affiliate_payout.settle_job(db)  # vl5: affiliate commissions, only while features.affiliatePayout is on
        except Exception: log.exception("affiliate settle failed"); db.rollback()
        try:
            from . import settlements
            if _settle_due(db): settlements.sync(db); db.commit()  # LS-7: gateway settlements, once a day
        except Exception: log.exception("gateway settlements failed"); db.rollback()
        try:
            from . import money_match
            money_match.daily(db)      # payMatch: each payment and refund against the payment company
        except Exception: log.exception("comparing with the payment companies failed"); db.rollback()
        try: scheduled_run(db)
        except Exception: log.exception("scheduled reconciliation failed"); db.rollback()
        finally: db.close()

@router.get("/admin/money/recon/settings")
def get_recon_settings(a: M.User = Depends(FIN), db: Session = Depends(get_db)): return recon_settings(db)

@router.put("/admin/money/recon/settings")
def put_recon_settings(b: dict, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    s = recon_settings(db)
    for k, v in b.items():
        if k in ("enabled", "syncRefunds"):
            if not isinstance(v, bool): raise HTTPException(400, f"{k} must be true/false")
        elif k == "hourUtc":
            if not isinstance(v, int) or not 0 <= v <= 23: raise HTTPException(400, "hourUtc must be 0–23")
        else: raise HTTPException(400, f"Unknown setting: {k}")
        s[k] = v
    db.merge(M.KV(ns="money", key="recon", value=s)); audit(db, a.handle, "recon.settings", str(s)); db.commit(); return s

@router.post("/admin/money/recon/run-now")
def run_now(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    r = scheduled_run(db, force=True)
    if r is None: raise HTTPException(409, "A reconciliation is already running")
    audit(db, a.handle, "recon.run_now", r["id"]); db.commit(); return r

@router.post("/admin/money/refunds/sync")
def sync_now(a: M.User = Depends(perm("refunds")), db: Session = Depends(get_db)):
    r = sync_processing(db); audit(db, a.handle, "refund.sync", str(r)); db.commit(); return r


_MC.register("refund.create")(lambda db, p, ap: create_refund(RefundIn(**p), ap, db))
