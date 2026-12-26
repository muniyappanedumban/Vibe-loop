"""LS-4 finance dashboard data (one endpoint for the Mission Control finance page), read from the LS-1 journal.

For a period (whole months in India, as on invoices and GST):
  billings      gross money collected through the gateway (creator sales, platform sales, ad wallet top-ups)
  refunds       money returned to buyers through the gateway
  settled       cash that reached our bank from the gateway, net of gateway fees (MDR, booked to gateway_fees,
                with their GST as gst_input_credit) (settlement entries, recorded from the provider's
                settlement report via POST /admin/finance/settlements)
  recognised    revenue booked: commission, subscriptions, ads (net of refunds); GST moved to tax_payable shown apart
  payouts       cash paid out to creators
Balances at the period end:
  inClearing    collected by the gateway but not yet settled to the bank
  deferred      ad wallets (prepaid, not yet spent; liability) + deferred_revenue (subscriptions paid, not yet earned;
                LS-5 releases it daily)
  receivable    agency wallets below zero (credit lines)
  creatorPayable  owed to creators
Test-mode / sandbox money is excluded unless includeTest=true. Every number comes from journal lines, so the page
always agrees with the trial balance."""
import datetime as dt
from collections import defaultdict
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import case, literal_column, select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import journal as J
from .security import audit
from .perms import perm

router = APIRouter()
from . import deferral as _DF  # noqa: E402  LS-5 deferred revenue endpoints
router.include_router(_DF.router)
from . import settlements as _ST  # noqa: E402  LS-7 settlement auto-fetch
router.include_router(_ST.router)
FIN = perm("finance")
REVENUE = ("revenue_commission", "revenue_subscription", "revenue_ads")
COLLECT_KINDS = ("sale", "platform_sale", "ad_topup")


def month_start(m: str) -> int:
    from .routes_advertisers import month_range
    return month_range(m)[0]

def next_month(m: str) -> str:
    y, mo = map(int, m.split("-")); return f"{y + (mo == 12)}-{mo % 12 + 1:02d}"

def months(frm: str, to: str) -> list[str]:
    if month_start(to) < month_start(frm): raise HTTPException(400, "'to' must not be before 'from'")
    out, m = [], frm
    while month_start(m) <= month_start(to):
        out.append(m); m = next_month(m)
        if len(out) > 36: raise HTTPException(400, "At most 36 months")
    return out

def _lines(db: Session, start: int | None, end: int, include_test: bool, *where):
    """Added up by the database (the journal can hold millions of lines): kind, account, whose ad wallet, amount. Money in and money out stay apart."""
    party = case((J.JournalLine.account == literal_column("'advertiser_wallet'"), J.JournalLine.party_id)); way = J.JournalLine.amount > 0
    q = select(J.JournalEntry.kind, J.JournalLine.account, party, func.sum(J.JournalLine.amount)).join(
        J.JournalEntry, J.JournalEntry.id == J.JournalLine.entry_id).where(J.JournalEntry.at < end, *where).group_by(J.JournalEntry.kind, J.JournalLine.account, party, way)
    if start is not None: q = q.where(J.JournalEntry.at >= start)
    if not include_test: q = q.where(J.JournalEntry.test_mode == False)  # noqa: E712
    return [(k, acct, p, int(n)) for k, acct, p, n in db.execute(q)]

def flows(db: Session, start: int, end: int, include_test: bool) -> dict:
    f = defaultdict(int)
    for kind, acct, _, amt in _lines(db, start, end, include_test, J.not_handed_over()):      # GST collected in a month stays that, also after it was paid to the government
        if acct in ("gateway_clearing", "bank"):      # bank: paid to our own UPI ID (journal.till)
            if kind in COLLECT_KINDS and amt > 0: f["billings"] += amt; f["byCompany"] += amt if acct == "gateway_clearing" else 0
            elif kind == "refund": f["refunds"] += -amt
        if acct == "bank" and kind == "settlement": f["settled"] += amt
        if acct == "gateway_fees": f["fees"] += amt
        if acct == "gst_input_credit" and kind == "settlement": f["feeTax"] += amt
        if acct == "bank" and kind in ("payout", "payout_return"): f["payouts"] += -amt
        if acct in REVENUE: f[acct] += -amt
        if acct == "deferred_revenue" and kind == "platform_sale": f["deferredIn"] += -amt
        if acct == "tax_payable": f["gst"] += -amt
    rec = {a.replace("revenue_", ""): f[a] for a in REVENUE}
    return {"billings": f["billings"], "refunds": f["refunds"], "netBillings": f["billings"] - f["refunds"], "settled": f["settled"],
            "recognised": {**rec, "total": sum(rec.values())}, "gstCollected": f["gst"], "deferredBilled": f["deferredIn"], "payouts": f["payouts"],
            "gatewayFees": f["fees"], "gatewayFeeTax": f["feeTax"], "effectiveMdrBps": round(f["fees"] * 10000 / f["byCompany"]) if f["byCompany"] else None,      # of what the payment companies took; our own UPI ID costs nothing
            "recognisedAfterFees": sum(rec.values()) - f["fees"]}

def balances_at(db: Session, end: int, include_test: bool) -> dict:
    b = defaultdict(int); wallets = defaultdict(int)
    for _, acct, party, amt in _lines(db, None, end, include_test):
        b[acct] += amt
        if acct == "advertiser_wallet": wallets[party] += amt
    prepaid = sum(-v for v in wallets.values() if v < 0)          # credit balance = we owe ad time
    receivable = sum(v for v in wallets.values() if v > 0)        # debit balance = agency owes us (credit line)
    subs = -b["deferred_revenue"]  # LS-5: real liability from the journal
    return {"inClearing": b["gateway_clearing"], "bank": b["bank"], "gstInputCredit": b["gst_input_credit"], "creatorPayable": -b["creator_payable"], "taxPayable": -b["tax_payable"], "tdsPayable": -b["tds_payable"], "toGiveBack": -b["to_give_back"],
            "deferred": {"adWallets": prepaid, "subscriptions": subs, "total": prepaid + subs, "subscriptionsNote": "deferred_revenue balance (released daily over each paid period)"},
            "receivable": receivable}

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
    amount: int = Field(ge=1, le=10_000_000_000)          # gross settled out of clearing (before fees)
    fees: int = Field(default=0, ge=0, le=1_000_000_000)    # gateway charges (MDR) in this settlement
    feeTax: int = Field(default=0, ge=0, le=1_000_000_000)  # GST on those charges (input tax credit)
    provider: str = Field(pattern=r"^(razorpay|cashfree|phonepe|paytm|payu)$")
    reference: str = Field(min_length=4, max_length=60, pattern=r"^\S(.*\S)?$")   # the payment company's number of this payout
    utr: str = Field(default="", max_length=40)      # as the bank statement shows it
    day: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")      # when the bank got it; the books keep the day it was written down
    testMode: bool = False

@router.post("/admin/finance/settlements")
def record_settlement(b: SettlementIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Record a gateway → bank settlement from the provider's settlement report (bank +, gateway_clearing −).
    Idempotent per provider reference. Can't settle more than is sitting in clearing."""
    if db.scalar(select(J.JournalEntry.id).where(J.JournalEntry.idem == f"settle:{b.provider}:{b.reference}")): return {"duplicate": True}
    clearing = J.balances(db, include_test=b.testMode).get("gateway_clearing", 0)
    if b.amount > clearing: raise HTTPException(400, f"Only ₹{clearing / 100:g} is waiting in gateway clearing")
    if b.fees + b.feeTax >= b.amount: raise HTTPException(400, "Fees can't be more than the settlement")
    from .settlements import note
    try: at = int(dt.datetime.combine(dt.date.fromisoformat(b.day), dt.time(12), dt.timezone(dt.timedelta(hours=5, minutes=30))).timestamp() * 1000) if b.day else M.now_ms()
    except ValueError: raise HTTPException(422, "The day is not a date")
    if at > M.now_ms() + 86_400_000: raise HTTPException(422, "This day is still to come")
    e = J.on_settlement(db, b.provider, b.reference, b.amount, b.fees, b.feeTax, a.handle, b.testMode)
    if not e: return {"duplicate": True}
    note(db, b.provider, b.reference, b.utr.strip(), at)
    audit(db, a.handle, "finance.settlement", f"{b.provider} {b.reference} {b.amount} fees {b.fees}+{b.feeTax}"); db.commit()
    return {"entryId": e.id, "settled": b.amount, "toBank": b.amount - b.fees - b.feeTax, "fees": b.fees, "feeTax": b.feeTax, "inClearing": clearing - b.amount}
