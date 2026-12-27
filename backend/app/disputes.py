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
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .perms import perm
from .security import audit

router = APIRouter(tags=["money"])
FIN = perm("finance")
NS = "disputes"
SOLD = ("paid", "refunded", "chargeback")   # orders that had money


def _get(db: Session, did: str):
    return db.get(M.KV, (NS, did))


def _json(d: dict) -> dict: return {k: d.get(k) for k in ("id", "provider", "providerRef", "orderId", "amount", "status", "outcome", "reason", "at", "history", "takenBack", "dueAt", "proof")}


def _reason(d: dict) -> str: return f"chargeback {d['id']}"[:200]

def _locked(db: Session, did: str):
    """The dispute's row, locked and read again. After the order, before the creator (locks.py)."""
    from .locks import took
    took(db, "dispute", did); return db.get(M.KV, (NS, did), with_for_update=True, populate_existing=True)

def _begin(db: Session, did: str, order_id: str | None):
    """For a dispute that may not exist yet: its order, then its own lock before its row is there (both before the creator: a first event can already be
    the outcome, and resolve() takes them in that order). → (order, None), both held to the end; or (None, what the dispute holds) when another delivery
    made it meanwhile: then BOTH are let go, because staff may have linked it to another order, and whatever follows locks that one first."""
    from sqlalchemy import text
    from .locks import forget, nothing_held, took
    from .pay_orders import locked
    nothing_held(db); db.flush(); sp = db.begin_nested()   # what was taken before the savepoint couldn't be let go
    o = locked(db, order_id) if order_id else None
    took(db, "dispute", did); db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": f"dispute:{did}"})
    if not (r := db.get(M.KV, (NS, did), populate_existing=True)): sp.commit(); return o, None
    v = dict(r.value); sp.rollback(); forget(db, "dispute", did)
    if order_id: forget(db, "order", order_id)
    db.expire_all(); return None, v

def _creator(db: Session, d: dict) -> str | None:
    o = db.get(M.Order, d["orderId"]) if d.get("orderId") else None
    return o.creator_id if o else None

def _hold(db: Session, d: dict, by: str):
    from . import ledger as L
    if not (cid := _creator(db, d)): return
    L.creator_lock(db, cid); free = not L.held(db, cid)
    L.set_hold(db, cid, True, _reason(d), by)
    if free: d["heldCreator"] = cid

ENDED = "disputeHoldEnded"   # KV per dispute: a person and a second one ended its hold. Written and read under the creator's lock.

def _open(db: Session, but: str | None = None) -> list[dict]:
    """The disputes still open, read fresh. The database picks them out: a payout run asks this for every creator, and the closed ones only grow."""
    return [v for v in db.scalars(select(M.KV.value).where(M.KV.ns == NS, M.KV.value["status"].as_string() == "open")) if v["id"] != but]

def holding(db: Session, cid: str, but: str | None = None) -> list[dict]:
    """The open disputes about this creator's sales whose hold was not ended by hand, oldest first."""
    rows = _open(db, but); ended = set(db.scalars(select(M.KV.key).where(M.KV.ns == ENDED, M.KV.key.in_([d["id"] for d in rows])))) if rows else set(); rows = [d for d in rows if d["id"] not in ended]
    return sorted((d for d in rows if _creator(db, d) == cid), key=lambda d: (d["at"], d["id"]))

def open_for(db: Session, cid: str, but: str | None = None) -> dict | None:
    """The oldest dispute still open about this creator's sales, whether or not its hold was ended. For showing; what holds is holding()."""
    return min((d for d in _open(db, but) if _creator(db, d) == cid), key=lambda d: d["at"], default=None)

def open_orders(db: Session) -> list[str]:
    """Payments with a dispute still open: their shop money waits (shop_pay.ready_rows)."""
    db.flush(); return [d["orderId"] for d in _open(db) if d.get("orderId")]

def _release(db: Session, d: dict):
    """Ends the hold a dispute put on, unless another dispute about the same creator is open (then it goes on under that one's name)."""
    from . import ledger as L
    if not (cid := d.get("heldCreator") or _creator(db, d)): return
    L.creator_lock(db, cid); h = db.get(L.PayoutHold, cid, populate_existing=True)
    if not h or not h.reason.startswith("chargeback "): return   # a person's or the risk engine's hold stays
    if (other := next(iter(holding(db, cid, d["id"])), None)): h.reason = _reason(other); db.flush()
    else: L.set_hold(db, cid, False, "", "disputes")


def _log(d: dict, by: str, what: str): d["history"] = [*(d.get("history") or []), {"at": M.now_ms(), "by": by, "what": what}][-50:]


def open_dispute(db: Session, provider: str, ref: str, order_id: str | None, amount: int, reason: str, by: str) -> dict:
    did = f"{provider}:{ref}"[:80]; r = _get(db, did)
    if r: return r.value
    o, made = _begin(db, did, order_id)
    if made: return made
    d = {"id": did, "provider": provider, "providerRef": ref, "orderId": o.id if o else None, "amount": min(amount, o.amount) if o else amount,
         "status": "open" if o else "unmatched", "reason": reason[:200], "at": M.now_ms(), "history": []}
    _log(d, by, "opened" if o else "opened — no matching order")
    if o: _hold(db, d, by); _unlocks(db, d); _tell(db, d)   # R114 port: that order's media unlocks pause while it is disputed
    if o and o.status not in SOLD:
        from .pay_orders import alert
        alert(db, o, f"a dispute ({did}) was opened on an order that is {o.status} here: check whether it was paid. Nothing is booked for it")
    db.add(M.KV(ns=NS, key=did, value=dict(d))); db.flush(); audit(db, by, "dispute.open", f"{did} order {d['orderId']} {d['amount']}"); return d


def resolve(db: Session, d: dict, outcome: str, by: str, note: str = "", lines: list[str] | None = None) -> dict:
    if d["status"] in ("won", "lost"): return d
    if d["status"] == "unmatched": raise HTTPException(409, "Link the dispute to an order first")
    if outcome == "lost" and not d["amount"]: raise HTTPException(409, "The gateway gave no amount: enter what the bank took")
    from .pay_orders import locked
    o = locked(db, d["orderId"]); whole = locked(db, o.ref_id) if o and o.kind == "part" else None; r = _locked(db, d["id"])
    if r and r.value["status"] in ("won", "lost"): return dict(r.value)   # another caller closed it while this one waited for the order
    if outcome == "lost" and o and o.status not in SOLD: raise HTTPException(409, f"This order is {o.status} here, so there is nothing to take back. Recheck the payment first")
    if outcome == "lost" and o:
        from . import ledger
        from .pay_orders import alert
        if whole and whole.status in SOLD:      # a part (pay_parts.py): taken off what is held, then off the order it paid, like any lost dispute
            ledger.record_refund(db, o, f"cbp_{d['id']}"[:60], min(d["amount"], o.amount)); o.status = "chargeback"; o = whole
        elif o.kind == "part": alert(db, o, f"dispute {d['id']} was lost on a part of {o.ref_id}, which isn't complete: end that order")
        back = -(db.scalar(select(func.coalesce(func.sum(ledger.LedgerEntry.gross), 0)).where(ledger.LedgerEntry.order_id == o.id, ledger.LedgerEntry.account == "platform", ledger.LedgerEntry.kind == "refund")) or 0)
        if back and back + d["amount"] > o.amount: alert(db, o, f"dispute {d['id']} was lost for {d['amount']} paise after {back} had gone back; together more than the order ({o.amount}). Taken back from the sale: {max(0, o.amount - back)}; the rest is not in the books")
        elif o.status == "refunded": alert(db, o, f"dispute {d['id']} was lost on an order that was already refunded")
        from .routes_advertisers import topup_gone
        d["takenBack"] = max(0, min(d["amount"], o.amount - (topup_gone(db, o) if o.kind == "ad_topup" else back))); ledger.record_refund(db, o, f"cb_{d['id']}"[:60], d["amount"])  # reverse creator + platform shares like a refund
        o.status = "chargeback"
        from .routes_earn import on_membership_back; on_membership_back(db, o)
        if o.kind == "myday" and back + d["amount"] >= o.amount:
            from .my_day import on_money_back as _myday_back; _myday_back(db, o)
        if o.kind == "shop_order":
            from .shop_pay import chargeback_lost; d["bornBy"] = chargeback_lost(db, o, d["amount"], d["id"])
        if o.kind in ("shop_fee", "lift_fee") and back + d["amount"] >= o.amount:
            from .shop_pay import fee_returned; fee_returned(db, o)
        if o.kind in ("join_fee", "join_second", "edition_fee") and back + d["amount"] >= o.amount:
            from .join_fee import money_gone; money_gone(db, o)
        if o.kind == "ticket" and back + d["amount"] >= o.amount:
            from .live_tickets import on_ticket_back; on_ticket_back(db, o)
        if o.kind == "brief" and back + d["amount"] >= o.amount:
            from .marketplace import on_money_back as _brief_back; _brief_back(db, o)
        if o.kind == "rji" and back + d["amount"] >= o.amount:
            from .rji_plans import on_money_back; on_money_back(db, o)
        if o.kind == "subscription" and back + d["amount"] >= o.amount:   # all of it went back: the plan ends, as after a refund
            from .plan_now import money_back; money_back(db, o, "dispute")
            for s in db.scalars(select(M.Subscription).where(M.Subscription.order_id == o.id, M.Subscription.status == "active")): s.status = "cancelled"
        db.add(M.Notice(user_id=o.user_id, kind="payment", title="Payment dispute closed", body="Your bank's chargeback was accepted." + (" Other purchases in this order are under review, not refused." if d["amount"] < o.amount and lines is None else ""), route="Payments"))
    d.pop("outcome", None); _release(db, d); d["status"] = outcome; _unlocks(db, d, lines if outcome == "lost" else None); _log(d, by, f"{outcome}{' — ' + note if note else ''}")
    audit(db, by, f"dispute.{outcome}", f"{d['id']} order {d['orderId']} {d['amount']}"); return d


def _unlocks(db: Session, d: dict, lines: list[str] | None = None):
    from . import price_book as PB; PB.on_dispute(db, d, lines)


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
    amount = max(amount, 0)   # 0 = the gateway gave none
    r = _get(db, f"{provider}:{ref}"[:80])
    d = dict(r.value) if r else open_dispute(db, provider, str(ref), order_id, amount, "provider webhook", f"webhook:{provider}")
    if phase in ("won", "lost") and d["status"] == "unmatched":
        sp = db.begin_nested(); r = _locked(db, d["id"]); d = dict(r.value)
        if d["status"] != "unmatched":
            from .locks import forget
            sp.rollback(); forget(db, "dispute", d["id"])   # linked meanwhile: decided below, without this row's lock (lock order: order first)
        else: _keep(db, r, d, phase, amount, provider); sp.commit(); return d
    if d["status"] == "open" and (phase in ("won", "lost") or (amount and not d["amount"])):
        from .pay_orders import locked
        o = locked(db, d["orderId"]); d = dict(db.get(M.KV, (NS, d["id"]), populate_existing=True).value)   # order first, then what is stored now
        if d["status"] != "open": return d
        if phase == "won": d = resolve(db, d, "won", f"webhook:{provider}")
        else:
            if amount and (phase == "lost" or not d["amount"]): _booked(db, d, amount, f"webhook:{provider}")
            if phase == "lost" or d.get("outcome") == "lost":
                if o and o.status not in SOLD: _unpaid(db, d, o)
                elif d["amount"]: d = resolve(db, d, "lost", f"webhook:{provider}")
                else: _ask_amount(db, d, o)
        _save(db, d)
    return d   # nothing decided: nothing written, or this read would undo what somebody else decided meanwhile


def _ask_amount(db: Session, d: dict, o: M.Order | None):
    """Lost, but nobody told us how much: nothing is booked, the hold stays, owners are told. A later event or a person gives the amount."""
    from .pay_orders import alert
    if d.get("outcome") != "lost": _log(d, "disputes", "lost, amount unknown")
    d["outcome"] = "lost"
    if o: alert(db, o, f"dispute {d['id']} was lost, but the gateway gave no amount: nothing is booked until a person enters it (Admin, Disputes)")

def _unpaid(db: Session, d: dict, o: M.Order):
    """Lost, for an order that isn't paid here: nothing to take back. The outcome waits; owners are told."""
    from .pay_orders import alert
    if d.get("outcome") != "lost": _log(d, "disputes", f"lost, but the order is {o.status}")
    d["outcome"] = "lost"; alert(db, o, f"dispute {d['id']} was lost, but the order is {o.status} here: nothing was booked. Recheck the payment, then close it")

def _keep(db: Session, r: M.KV, d: dict, outcome: str, amount: int, provider: str) -> dict:
    """The bank has decided, but we don't know the order yet: the outcome waits on the dispute and link() carries it out."""
    if d.get("outcome") != outcome or (amount and amount != d["amount"]):
        _log(d, f"webhook:{provider}", f"{outcome} (waits for its order)"); d.update(outcome=outcome, amount=amount or d["amount"]); r.value = d
        audit(db, f"webhook:{provider}", "dispute.outcome_waits", f"{d['id']} {outcome} {d['amount']}")
        for u in db.scalars(select(M.User).where(M.User.role == "owner")):
            db.add(M.Notice(user_id=u.id, kind="system", title="A payment dispute needs its order", body=f"{d['id']} was {outcome}. Admin, Disputes: link it to its order so the books follow."[:200], route="Admin"))
    db.flush(); return d

def _booked(db: Session, d: dict, amount: int, by: str):
    """A lost dispute is booked with the amount the gateway gives with the outcome; another amount than at the opening is reported."""
    o = db.get(M.Order, d["orderId"])
    if not o or not amount or amount == d["amount"]: return
    from .pay_orders import alert
    was, d["amount"] = d["amount"], min(amount, o.amount)
    if not was and amount <= o.amount: _log(d, by, f"amount {amount}"); return   # the first one we hear
    if amount > o.amount or was != d["amount"]: alert(db, o, f"dispute lost for {amount} paise, opened for {was}, order {o.amount}; booked {d['amount']}")
    _log(d, by, f"amount {was} → {d['amount']}")


def _review(db: Session, d: dict) -> dict:
    """Finance queue: unlocks still paused, since when and how long; "needsLines" rows come first until finance names them."""
    from . import price_book as PB
    p = PB.paused_lines(db, d); since = next((h["at"] for h in reversed(d.get("history") or []) if h["what"].startswith("lost")), d["at"])
    return {"pausedLines": p, "pausedSince": since if p else None, "pausedHours": (M.now_ms() - since) // 3_600_000 if p else None,
            "needsLines": bool(p) and d["status"] == "lost"}


def _tell(db: Session, d: dict):
    from . import price_book as PB
    o = db.get(M.Order, d["orderId"]) if d.get("orderId") else None
    if o and PB.paused_lines(db, d):
        db.add(M.Notice(user_id=o.user_id, kind="payment", title="Payment under review", body="A payment dispute is being looked at. Your media unlocks from this order are paused, not refused. We'll tell you when it's decided.", route="Payments"))


@router.get("/admin/money/disputes")
def list_disputes(status: Literal["open", "unmatched", "won", "lost", "all"] = "all", a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    rows = [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS))]
    return sorted(({**_json(x), **_review(db, x)} for x in rows if status == "all" or x["status"] == status), key=lambda x: (not x["needsLines"], -x["at"]))[:500]


@router.get("/admin/money/disputes/{did}")
def one(did: str, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """One dispute with its order and the creator it holds."""
    from .routes_txmon import row
    from . import ledger as L
    r = _get(db, did)
    if not r: raise HTTPException(404, "Dispute not found")
    o = db.get(M.Order, r.value["orderId"]) if r.value.get("orderId") else None
    c = db.get(M.User, o.creator_id) if o and o.creator_id else None; h = db.get(L.PayoutHold, c.id) if c else None
    return {**_json(r.value), "order": row(o) if o else None, "creator": {"id": c.id, "handle": c.handle} if c else None, "hold": {"reason": h.reason, "by": h.by, "at": h.at} if h else None,
            "holdsToo": [x["id"] for x in holding(db, c.id)] if c else [], "holdEnded": db.get(M.KV, (ENDED, did)).value if db.get(M.KV, (ENDED, did)) else None}

class OpenIn(BaseModel):
    orderId: str = Field(max_length=40); amount: int = Field(ge=1); providerRef: str = Field(min_length=3, max_length=60, pattern=r"^[A-Za-z0-9_.:-]+$"); reason: str = Field(min_length=3, max_length=200)


@router.post("/admin/money/disputes")
def open_manual(b: OpenIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    o = db.get(M.Order, b.orderId)
    if not o or o.status not in ("paid", "refunded"): raise HTTPException(404, "Paid order not found")
    if b.amount > o.amount: raise HTTPException(400, f"More than the order ({o.amount} paise)")      # R114 port (69deda1d1): never made smaller without a word
    d = open_dispute(db, o.provider, b.providerRef, o.id, b.amount, b.reason, a.handle)
    dj = _json(d) if not isinstance(d, dict) else d
    if dj.get("orderId") != o.id:      # this provider number is another order's dispute, or one not linked yet: nothing is changed
        db.rollback(); raise HTTPException(409, f"This number already belongs to a dispute {'of another order' if dj.get('orderId') else 'that has no order yet: link it there'} ({dj.get('id')}). Nothing was changed")
    db.commit(); return _json(d)


def _entered(d: dict, amount: int | None, o: M.Order | None, by: str):
    """A person's amount counts only where the gateway gave none."""
    if amount is None: return
    if d["amount"] and amount != d["amount"]: raise HTTPException(409, f"The gateway gave {d['amount']} paise for this dispute")
    if o and amount > o.amount: raise HTTPException(400, f"More than the order ({o.amount} paise)")
    if not d["amount"]: d["amount"] = amount; _log(d, by, f"amount {amount} entered")

class LinkIn(BaseModel):
    seenOutcome: Literal["won", "lost"] | None = None   # what the person saw when they confirmed
    orderId: str = Field(max_length=40); amount: int | None = Field(default=None, ge=1)


@router.post("/admin/money/disputes/{did}/link")
def link(did: str, b: LinkIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    from . import pay_orders as PO
    o = PO.locked(db, b.orderId)   # order, then the dispute's row, then the creator: as resolve does
    r = _locked(db, did)
    if not r: raise HTTPException(404, "Dispute not found")
    d = dict(r.value)
    if d["status"] != "unmatched": raise HTTPException(409, "Only unmatched disputes can be linked")
    if not o or o.provider != d["provider"]: raise HTTPException(400, "Order not found for this provider")
    if o.status not in ("paid", "refunded"): raise HTTPException(409, f"This order is {o.status}: only a paid or refunded one can be disputed")
    if "seenOutcome" in b.model_fields_set and b.seenOutcome != d.get("outcome"): raise HTTPException(409, "The bank decided meanwhile. Look at the dispute again")
    over = (d["amount"] or 0) > o.amount
    _entered(d, b.amount, o, a.handle)
    d.update(orderId=o.id, amount=min(d["amount"], o.amount), status="open"); _log(d, a.handle, f"linked to {o.id}"); _hold(db, d, a.handle); _unlocks(db, d); _tell(db, d)
    r.value = dict(d); db.flush(); audit(db, a.handle, "dispute.link", f"{did} → {o.id}")
    if d.get("outcome"):   # decided before the order was known
        if over: PO.alert(db, o, f"linked dispute {did} was {d['outcome']} for more than the order; booked {d['amount']}")
        if d["outcome"] == "lost" and not d["amount"]: _ask_amount(db, d, o)
        else: d = resolve(db, d, d["outcome"], a.handle, "decided before it was linked")
        r.value = dict(d)
    db.commit(); return _json(d)


class ProofIn(BaseModel):
    dueAt: int | None = Field(default=None, ge=0); note: str = Field(default="", max_length=1000)      # the bank's last day to answer, and what was sent or found


@router.post("/admin/money/disputes/{did}/proof")
def proof(did: str, b: ProofIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """What we have for the bank and until when: kept with the dispute, never changed afterwards. Nothing is sent from here; the file itself goes up in the gateway's dashboard."""
    if not _get(db, did): raise HTTPException(404, "Dispute not found")
    from .pay_orders import locked
    if oid := _get(db, did).value.get("orderId"): locked(db, oid)      # order, then the dispute's row: as resolve does
    r = _locked(db, did); d = dict(r.value); note = b.note.strip()
    if d["status"] in ("won", "lost"): raise HTTPException(409, "This dispute is closed")
    if not note and b.dueAt is None: raise HTTPException(400, "Write a note or give the last day")
    if b.dueAt is not None and b.dueAt != d.get("dueAt"): d["dueAt"] = b.dueAt; _log(d, a.handle, "last day to answer set")
    if note:
        if len(d.get("proof") or []) >= 30: raise HTTPException(409, "30 notes are kept for one dispute")
        d["proof"] = [*(d.get("proof") or []), {"at": M.now_ms(), "by": a.handle, "note": note}]
    r.value = d; audit(db, a.handle, "dispute.proof", f"{did} {note}"[:300]); db.commit(); return _json(d)


class ResolveIn(BaseModel):
    outcome: Literal["won", "lost"]; note: str = Field(min_length=3, max_length=200); bankSaidLost: bool = False; amount: int | None = Field(default=None, ge=1)   # only where the gateway gave none
    seenOutcome: Literal["won", "lost"] | None = None   # what the bank had said when a second person was asked
    lines: list[str] | None = Field(default=None, max_length=20)  # lost part of an order: which media lines were charged back


def _check_lines(db: Session, d: dict, lines: list[str] | None):
    from . import price_book as PB
    o = db.get(M.Order, d["orderId"]) if d.get("orderId") else None
    if lines is not None and (not o or set(lines) - {x["line"] for x in PB.named_lines(db, o)}): raise HTTPException(400, "Those lines aren't on this order")


class LinesIn(BaseModel): lines: list[str] = Field(max_length=20)


@router.post("/admin/money/disputes/{did}/lines")
def set_lines(did: str, b: LinesIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """After a lost dispute closed by webhook: name the lines it charged back; the order's other unlocks come back."""
    r = _get(db, did)
    if not r or r.value["status"] != "lost": raise HTTPException(409, "Only a lost dispute")
    from .pay_orders import locked
    locked(db, r.value["orderId"]); r = _locked(db, did)   # order, then the dispute's row: as resolve does
    d = dict(r.value); _check_lines(db, d, b.lines); _unlocks(db, d, b.lines); _log(d, a.handle, f"lines {b.lines}")
    r.value = d; audit(db, a.handle, "dispute.lines", f"{did} {b.lines}"[:300]); db.commit(); return _json(d)


@router.post("/admin/money/disputes/{did}/resolve")
def resolve_manual(did: str, b: ResolveIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    r = _get(db, did)
    if not r: raise HTTPException(404, "Dispute not found")
    from .pay_orders import locked
    o = locked(db, r.value["orderId"]) if r.value.get("orderId") else None; db.refresh(r)
    if not o and r.value.get("orderId"): o = locked(db, r.value["orderId"]); db.refresh(r)   # linked between the first read and now
    d = dict(r.value)   # order first, then what is stored now
    if "seenOutcome" in b.model_fields_set and b.seenOutcome != d.get("outcome"): raise HTTPException(409, "The bank decided meanwhile. Look at the dispute again")
    if d["status"] == "open" and b.outcome == "won" and d.get("outcome") == "lost":
        if not b.bankSaidLost: raise HTTPException(409, "The bank decided this one as lost. Closing it as won needs your explicit confirmation of that")
    _check_lines(db, d, b.lines)
    if d["status"] == "open" and b.outcome != d.get("outcome"):      # a person's word instead of the bank's: won ends the payout hold, lost takes the creator's money back
        from . import makerchecker as MC
        if (g := MC.gate(db, a, "policy", "disputes.resolve", {"did": did, **b.model_dump(), "seenOutcome": d.get("outcome")}, d["amount"] or b.amount or 0, f"close dispute {did} as {b.outcome} without the bank's decision: {b.note}")): return g
    if d["status"] == "open" and b.outcome == "won" and d.get("outcome") == "lost":
        _log(d, a.handle, "closed as won although the bank said lost"); audit(db, a.handle, "dispute.won_against_bank", did)
    if d["status"] == "open" and b.outcome == "lost": _entered(d, b.amount, o, a.handle)
    d = resolve(db, d, b.outcome, a.handle, b.note, b.lines); r.value = dict(d); db.commit(); return _json(d)

from . import makerchecker as _MC  # noqa: E402
_MC.register("disputes.resolve")(lambda db, p, ap: resolve_manual(p["did"], ResolveIn(**{k: v for k, v in p.items() if k != "did"}), ap, db))
