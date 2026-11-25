"""LS-4 finance dashboard data (one endpoint for the Mission Control finance page), read from the LS-1 journal.

For a period (whole months, UTC):
  billings      gross money collected through the gateway (creator sales, platform sales, ad wallet top-ups)
  refunds       money returned to buyers through the gateway
  settled       cash that reached our bank from the gateway (settlement entries, recorded from the provider's
                settlement report via POST /admin/finance/settlements)
  recognised    revenue booked: commission, subscriptions, ads (net of refunds); GST moved to tax_payable shown apart
  payouts       cash paid out to creators
Balances at the period end:
  inClearing    collected by the gateway but not yet settled to the bank
  deferred      ad wallets (prepaid, not yet spent; liability) + the unexpired part of active subscriptions
                (estimated: subscriptions are booked as revenue when paid, so this is a disclosure, not a posting)
  receivable    agency wallets below zero (credit lines)
  creatorPayable  owed to creators
Test-mode / sandbox money is excluded unless includeTest=true. Every number comes from journal lines, so the page
always agrees with the trial balance."""
import datetime as dt
from collections import defaultdict
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import journal as J
from .security import audit
from .perms import perm

router = APIRouter()
FIN = perm("finance")
REVENUE = ("revenue_commission", "revenue_subscription", "revenue_ads")
COLLECT_KINDS = ("sale", "platform_sale", "ad_topup")


def month_start(m: str) -> int:
    try: d = dt.datetime.strptime(m, "%Y-%m").replace(tzinfo=dt.timezone.utc)
    except ValueError: raise HTTPException(400, "Months are YYYY-MM")  # noqa: B904
    return int(d.timestamp() * 1000)

def next_month(m: str) -> str:
    y, mo = map(int, m.split("-")); return f"{y + (mo == 12)}-{mo % 12 + 1:02d}"

def months(frm: str, to: str) -> list[str]:
    if month_start(to) < month_start(frm): raise HTTPException(400, "'to' must not be before 'from'")
    out, m = [], frm
    while month_start(m) <= month_start(to):
        out.append(m); m = next_month(m)
        if len(out) > 36: raise HTTPException(400, "At most 36 months")
    return out

def _lines(db: Session, start: int | None, end: int, include_test: bool):
    q = select(J.JournalEntry.kind, J.JournalLine.account, J.JournalLine.party_id, J.JournalLine.amount, J.JournalEntry.at).join(
        J.JournalEntry, J.JournalEntry.id == J.JournalLine.entry_id).where(J.JournalEntry.at < end)
    if start is not None: q = q.where(J.JournalEntry.at >= start)
    if not include_test: q = q.where(J.JournalEntry.test_mode == False)  # noqa: E712
    return db.execute(q).all()

def flows(db: Session, start: int, end: int, include_test: bool) -> dict:
    f = defaultdict(int)
    for kind, acct, _, amt, _ in _lines(db, start, end, include_test):
        if acct == "gateway_clearing":
            if kind in COLLECT_KINDS and amt > 0: f["billings"] += amt
            elif kind == "refund": f["refunds"] += -amt
        if acct == "bank" and kind == "settlement": f["settled"] += amt
        if acct == "bank" and kind in ("payout", "payout_return"): f["payouts"] += -amt
        if acct in REVENUE: f[acct] += -amt
        if acct == "tax_payable": f["gst"] += -amt
    rec = {a.replace("revenue_", ""): f[a] for a in REVENUE}
    return {"billings": f["billings"], "refunds": f["refunds"], "netBillings": f["billings"] - f["refunds"], "settled": f["settled"],
            "recognised": {**rec, "total": sum(rec.values())}, "gstCollected": f["gst"], "payouts": f["payouts"]}

def balances_at(db: Session, end: int, include_test: bool) -> dict:
    b = defaultdict(int); wallets = defaultdict(int)
    for _, acct, party, amt, _ in _lines(db, None, end, include_test):
        b[acct] += amt
        if acct == "advertiser_wallet": wallets[party] += amt
    prepaid = sum(-v for v in wallets.values() if v < 0)          # credit balance = we owe ad time
    receivable = sum(v for v in wallets.values() if v > 0)        # debit balance = agency owes us (credit line)
    subs = deferred_subscriptions(db, end, include_test)
    return {"inClearing": b["gateway_clearing"], "bank": b["bank"], "creatorPayable": -b["creator_payable"], "taxPayable": -b["tax_payable"],
            "deferred": {"adWallets": prepaid, "subscriptions": subs, "total": prepaid + subs, "subscriptionsNote": "estimate; booked as revenue when paid"},
            "receivable": receivable}

def deferred_subscriptions(db: Session, at: int, include_test: bool) -> int:
    """Unexpired share of each active subscription's last paid order (straight-line over its period)."""
    total = 0
    for s in db.scalars(select(M.Subscription).where(M.Subscription.status.in_(("active", "grace", "cancelled")), M.Subscription.renews_at > at)):
        o = db.get(M.Order, s.order_id)
        if not o or o.status != "paid" or (o.test_mode and not include_test) or not o.paid_at or o.paid_at > at: continue
        period = max(1, s.renews_at - o.paid_at)
        total += o.amount * (s.renews_at - at) // period
    return total


@router.get("/admin/finance/position")
def overview(frm: str = Query(..., alias="from", pattern=r"^\d{4}-\d{2}$"), to: str = Query(..., pattern=r"^\d{4}-\d{2}$"), includeTest: bool = False,
             a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    ms = months(frm, to)
    start, end = month_start(frm), month_start(next_month(to))
    series = [{"month": m, **flows(db, month_start(m), month_start(next_month(m)), includeTest)} for m in ms]
    return {"from": frm, "to": to, "currency": "INR", "includesTestMode": includeTest,
            "period": flows(db, start, end, includeTest), "atEnd": balances_at(db, min(end, M.now_ms() + 1), includeTest),
            "months": series, "trialBalanced": J.trial_balance(db, includeTest)["balanced"]}


class SettlementIn(BaseModel):
    amount: int = Field(ge=1, le=10_000_000_000)
    provider: str = Field(pattern=r"^(razorpay|cashfree)$")
    reference: str = Field(min_length=4, max_length=60)   # provider settlement id (UTR)
    testMode: bool = False

@router.post("/admin/finance/settlements")
def record_settlement(b: SettlementIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Record a gateway → bank settlement from the provider's settlement report (bank +, gateway_clearing −).
    Idempotent per provider reference. Can't settle more than is sitting in clearing."""
    if db.scalar(select(J.JournalEntry.id).where(J.JournalEntry.idem == f"settle:{b.provider}:{b.reference}")): return {"duplicate": True}
    clearing = J.balances(db, include_test=b.testMode).get("gateway_clearing", 0)
    if b.amount > clearing: raise HTTPException(400, f"Only ₹{clearing / 100:g} is waiting in gateway clearing")
    e = J.post(db, "settlement", [("bank", None, b.amount), ("gateway_clearing", None, -b.amount)], idem=f"settle:{b.provider}:{b.reference}",
               ref=b.reference, memo=f"{b.provider} settlement", by=a.handle, test_mode=b.testMode)
    if not e: return {"duplicate": True}
    audit(db, a.handle, "finance.settlement", f"{b.provider} {b.reference} {b.amount}"); db.commit()
    return {"entryId": e.id, "settled": b.amount, "inClearing": clearing - b.amount}
