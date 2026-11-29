"""Chargebacks / payment disputes (Vibe Reach spec A15; payments spec §4). KV only (ns "disputes"), no migration. Sandbox.

Flow: provider dispute webhook (or finance staff entering one) → OPEN: the creator's payouts are held (payout_holds) →
WON: hold released, nothing reversed · LOST: the disputed amount is reversed in the ledger exactly like a refund
(creator + platform shares, journal, GST credit note) and the order is marked chargeback; hold released.
A dispute we can't match to an order stays "unmatched" for finance to link — it is never guessed.

  Webhooks: Razorpay payment.dispute.created|won|lost|closed · Cashfree DISPUTE_CREATED|DISPUTE_UPDATED|DISPUTE_CLOSED
  GET  /admin/money/disputes?status=        finance
  POST /admin/money/disputes                {orderId, amount, providerRef, reason}  enter one from the provider dashboard
  POST /admin/money/disputes/{id}/link      {orderId}
  POST /admin/money/disputes/{id}/resolve   {outcome: won|lost, note}
"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .perms import perm
from .security import audit

router = APIRouter(tags=["money"])
FIN = perm("finance")
NS = "disputes"


def _get(db: Session, did: str):
    return db.get(M.KV, (NS, did))


def _json(d: dict) -> dict: return {k: d.get(k) for k in ("id", "provider", "providerRef", "orderId", "amount", "status", "reason", "at", "history")}


def _hold(db: Session, d: dict, by: str):
    from .ledger import PayoutHold
    o = db.get(M.Order, d["orderId"]) if d.get("orderId") else None
    if o and o.creator_id and not db.get(PayoutHold, o.creator_id):
        db.add(PayoutHold(creator_id=o.creator_id, reason=f"chargeback {d['id']}"[:200], by=by)); d["heldCreator"] = o.creator_id


def _release(db: Session, d: dict):
    from .ledger import PayoutHold
    if (cid := d.get("heldCreator")) and (h := db.get(PayoutHold, cid)) and h.reason == f"chargeback {d['id']}"[:200]: db.delete(h)


def _log(d: dict, by: str, what: str): d["history"] = [*(d.get("history") or []), {"at": M.now_ms(), "by": by, "what": what}][-50:]


def open_dispute(db: Session, provider: str, ref: str, order_id: str | None, amount: int, reason: str, by: str) -> dict:
    did = f"{provider}:{ref}"[:80]; r = _get(db, did)
    if r: return r.value
    o = db.get(M.Order, order_id) if order_id else None
    d = {"id": did, "provider": provider, "providerRef": ref, "orderId": o.id if o else None, "amount": min(amount, o.amount) if o else amount,
         "status": "open" if o else "unmatched", "reason": reason[:200], "at": M.now_ms(), "history": []}
    _log(d, by, "opened" if o else "opened — no matching order")
    if o: _hold(db, d, by)
    db.add(M.KV(ns=NS, key=did, value=d)); db.flush(); audit(db, by, "dispute.open", f"{did} order {d['orderId']} {d['amount']}"); return d


def resolve(db: Session, d: dict, outcome: str, by: str, note: str = "") -> dict:
    if d["status"] in ("won", "lost"): return d
    if d["status"] == "unmatched": raise HTTPException(409, "Link the dispute to an order first")
    from .pay_orders import locked
    o = locked(db, d["orderId"]); r = db.get(M.KV, (NS, d["id"]), with_for_update=True, populate_existing=True)
    if r and r.value["status"] in ("won", "lost"): return dict(r.value)   # another caller closed it while this one waited for the order
    if outcome == "lost" and o:
        from . import ledger
        ledger.record_refund(db, o, f"cb_{d['id']}"[:60], d["amount"])  # reverse creator + platform shares like a refund
        o.status = "chargeback"
        db.add(M.Notice(user_id=o.user_id, kind="payment", title="Payment dispute closed", body="Your bank's chargeback was accepted.", route="Payments"))
    _release(db, d); d["status"] = outcome; _log(d, by, f"{outcome}{' — ' + note if note else ''}")
    audit(db, by, f"dispute.{outcome}", f"{d['id']} order {d['orderId']} {d['amount']}"); return d


def _save(db: Session, d: dict):
    r = _get(db, d["id"])
    if r: r.value = dict(d)
    else: db.add(M.KV(ns=NS, key=d["id"], value=d))


def from_webhook(db: Session, provider: str, ev: dict) -> dict | None:
    """Returns the dispute if this verified webhook is a dispute event (handled), else None (not a dispute)."""
    if provider == "razorpay" and str(ev.get("event", "")).startswith("payment.dispute."):
        p = ev.get("payload") or {}; e = ((p.get("dispute") or {}).get("entity") or {}); pay = ((p.get("payment") or {}).get("entity") or {})
        ref = e.get("id"); amount = int(e.get("amount") or 0); phase = ev["event"].rsplit(".", 1)[-1]
        order_id = (pay.get("notes") or {}).get("orderId") or (pay.get("notes") or {}).get("reference_id")
    elif provider == "cashfree" and str(ev.get("type", "")).startswith("DISPUTE"):
        dd = ev.get("data") or {}; e = dd.get("dispute") or {}
        ref = e.get("dispute_id"); amount = round(float(e.get("dispute_amount") or 0) * 100)
        st = str(e.get("dispute_status") or "").upper(); phase = "won" if "WON" in st else "lost" if "LOST" in st or "ACCEPTED" in st else "created"
        order_id = ((dd.get("order_details") or {}).get("order_tags") or {}).get("orderId")
    else: return None
    if not ref: return {"ignored": True}
    r = _get(db, f"{provider}:{ref}"[:80])
    d = dict(r.value) if r else open_dispute(db, provider, str(ref), order_id, amount, "provider webhook", f"webhook:{provider}")
    if phase in ("won", "lost") and d["status"] == "open": d = resolve(db, d, phase, f"webhook:{provider}")
    _save(db, d); return d


@router.get("/admin/money/disputes")
def list_disputes(status: Literal["open", "unmatched", "won", "lost", "all"] = "all", a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    rows = [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS))]
    return sorted((_json(x) for x in rows if status == "all" or x["status"] == status), key=lambda x: -x["at"])[:500]


class OpenIn(BaseModel):
    orderId: str = Field(max_length=40); amount: int = Field(ge=1); providerRef: str = Field(min_length=3, max_length=60); reason: str = Field(min_length=3, max_length=200)


@router.post("/admin/money/disputes")
def open_manual(b: OpenIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    o = db.get(M.Order, b.orderId)
    if not o or o.status not in ("paid", "refunded"): raise HTTPException(404, "Paid order not found")
    d = open_dispute(db, o.provider, b.providerRef, o.id, b.amount, b.reason, a.handle); db.commit(); return _json(d)


class LinkIn(BaseModel):
    orderId: str = Field(max_length=40)


@router.post("/admin/money/disputes/{did}/link")
def link(did: str, b: LinkIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    r = _get(db, did)
    if not r: raise HTTPException(404, "Dispute not found")
    d = dict(r.value); o = db.get(M.Order, b.orderId)
    if d["status"] != "unmatched": raise HTTPException(409, "Only unmatched disputes can be linked")
    if not o or o.provider != d["provider"]: raise HTTPException(400, "Order not found for this provider")
    d.update(orderId=o.id, amount=min(d["amount"] or o.amount, o.amount), status="open"); _log(d, a.handle, f"linked to {o.id}"); _hold(db, d, a.handle)
    r.value = d; audit(db, a.handle, "dispute.link", f"{did} → {o.id}"); db.commit(); return _json(d)


class ResolveIn(BaseModel):
    outcome: Literal["won", "lost"]; note: str = Field(default="", max_length=200)


@router.post("/admin/money/disputes/{did}/resolve")
def resolve_manual(did: str, b: ResolveIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    r = _get(db, did)
    if not r: raise HTTPException(404, "Dispute not found")
    d = resolve(db, dict(r.value), b.outcome, a.handle, b.note); r.value = d; db.commit(); return _json(d)
