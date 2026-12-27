"""Books: payout settlement, payout liability, creator statements, settlement reports (JSON or CSV).

Everything reads the authoritative ledger (ledger_entries), not orders or dashboards. Amounts are paise (minor units)."""
import csv, datetime as dt, io
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import ledger as L
from .notice_words import lang_of, say
from .security import current_user, audit
from .perms import perm

router = APIRouter()
FIN = perm("finance")


from .routes_advertisers import month_range  # noqa: E402  (single source)

def as_csv(rows: list[dict], name: str, fmt: str = "csv") -> Response:
    from .csv_safe import as_asked, cell
    buf = io.StringIO()
    if rows:
        w = csv.DictWriter(buf, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows({k: cell(v) for k, v in r.items()} for r in rows)
    return as_asked(Response(buf.getvalue(), media_type="text/csv", headers={"content-disposition": f'attachment; filename="{name}.csv"'}), fmt)

def iso(ms: int | None) -> str: return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat(timespec="seconds") if ms else ""


# ---------- payouts settlement ----------
class PaidIn(BaseModel):
    reference: str = Field(min_length=3, max_length=80)  # bank UTR / provider transfer id

@router.post("/admin/payouts/{pid}/paid")
def mark_paid(pid: str, b: PaidIn, a: M.User = Depends(perm("payouts.approve")), db: Session = Depends(get_db)):
    """After an approved payout has actually been sent, record the transfer reference; the ledger row becomes paid."""
    from .payouts import PayoutTransfer, locked
    p = locked(db, pid)
    if not p: raise HTTPException(404, "Payout not found")
    t = db.get(PayoutTransfer, pid, populate_existing=True); unclear = p.status == "processing" and not (t and t.ref)   # sent, answer lost, no webhook
    if p.status != "approved" and not unclear: raise HTTPException(409, f"Only approved payouts can be marked paid (status: {p.status})")
    if unclear and t and M.now_ms() - t.at < 300_000: raise HTTPException(409, "It may still be on its way to the provider. Try in five minutes")
    from . import makerchecker as MC, payout_tax as PT   # an unclear one always needs a second person, who looks in the provider's dashboard (owner decision 47)
    n, tax = PT.words(db, p)      # what was sent, and what was held back of it
    if (g := MC.gate(db, a, "payout_paid", "payout.paid", {"pid": pid, **b.model_dump()}, p.amount_paise, ("UNCLEAR, look in the provider's dashboard first: " if unclear else "") + f"mark payout {pid} ({n}{tax}) paid, ref {b.reference}", always=unclear)): return g
    if unclear and t: t.ref, t.status, t.settled_at = b.reference.strip()[:80], "paid", M.now_ms()
    e = L.settle_payout(db, p.id, "paid", b.reference.strip())
    if not e: raise HTTPException(409, "This payout has no ledger reservation (created before the ledger) — settle it manually")
    p.status = "paid"
    db.add(M.Notice(user_id=p.creator_id, kind="earning", title=(w := say(db, "payout.sent", lang_of(db, p.creator_id), amount=n, reference=f"{tax} · ref {b.reference.strip()}"))[0], body=w[1], route="Earnings"))
    audit(db, a.handle, "payout.paid", f"{p.id} ref {b.reference.strip()}"); db.commit()
    return {"id": p.id, "status": p.status, "reference": e.settlement_id}

class FailedIn(BaseModel):
    reason: str = Field(min_length=3, max_length=150)

@router.post("/admin/payouts/{pid}/failed")
def mark_failed(pid: str, b: FailedIn, a: M.User = Depends(perm("payouts")), db: Session = Depends(get_db)):
    """The transfer bounced: amount returns to the creator's available balance."""
    from .payouts import locked
    p = locked(db, pid)
    if not p: raise HTTPException(404, "Payout not found")
    if p.status not in ("approved", "paid"): raise HTTPException(409, f"Can't fail a payout that is {p.status}")
    if p.status == "paid":  # un-paying puts the money back in the creator's balance: same four-eyes rule as paying
        from . import makerchecker as MC
        if (g := MC.gate(db, a, "payout_paid", "payout.failed", {"pid": pid, **b.model_dump()}, p.amount_paise, f"reverse paid payout {pid} (₹{p.amount:g}) — {b.reason}")): return g
    L.settle_payout(db, p.id, "reversed"); p.status = "failed"
    db.add(M.Notice(user_id=p.creator_id, kind="earning", title=(w := say(db, "payout.failed", lang_of(db, p.creator_id), amount=f"₹{p.amount:g}", reason=b.reason))[0], body=w[1], route="Earnings"))
    audit(db, a.handle, "payout.failed", f"{p.id} {b.reason}"); db.commit()
    return {"id": p.id, "status": p.status}


# ---------- liability ----------
@router.get("/admin/books/liability")
def liability(limit: int = Query(100, ge=1, le=1000), format: Literal["json", "csv", "xlsx"] = "json", a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """What we owe each creator right now, largest first."""
    L.release_due(db); db.commit()
    ids = db.scalars(select(L.LedgerEntry.creator_id).where(L.LedgerEntry.account == "creator", L.LedgerEntry.creator_id.is_not(None)).distinct()).all()
    users = {u.id: u for u in db.scalars(select(M.User).where(M.User.id.in_(ids or [""])))}
    rows = []
    for cid in ids:
        b = L.balances(db, cid, release=False)   # released above: no lock is kept from one creator to the next
        owed = b["available"] + b["pending"] + b["held"] + b["payoutRequested"]
        if owed:
            rows.append({"creatorId": cid, "handle": users[cid].handle if cid in users else "", "available": b["available"], "pending": b["pending"],
                         "held": b["held"], "payoutRequested": b["payoutRequested"], "owed": owed, "paidToDate": b["paid"], "onHold": b["onHold"]})
    rows.sort(key=lambda r: -r["owed"])
    if format != "json": return as_csv(rows, "creator-liability", format)
    return {"currency": "INR", "total": sum(r["owed"] for r in rows), "count": len(rows), **{f"{k}Total": sum(r[k] for r in rows) for k in ("available", "pending", "held", "payoutRequested")}, "creators": rows[:limit]}


# ---------- statements ----------
def statement(db: Session, cid: str, month: str | None) -> dict:
    start, end, label = month_range(month)
    mine = (L.LedgerEntry.account == "creator", L.LedgerEntry.creator_id == cid)
    def bal_before(t: int) -> int:
        earn = db.scalar(select(func.coalesce(func.sum(L.LedgerEntry.net), 0)).where(*mine, L.LedgerEntry.at < t, L.LedgerEntry.kind != "payout")) or 0
        out = db.scalar(select(func.coalesce(func.sum(L.LedgerEntry.net), 0)).where(*mine, L.LedgerEntry.at < t, L.LedgerEntry.kind == "payout",
                                                                                    L.LedgerEntry.status.in_(("requested", "paid")))) or 0
        return int(earn) + int(out)
    entries = db.scalars(select(L.LedgerEntry).where(*mine, L.LedgerEntry.at >= start, L.LedgerEntry.at < end).order_by(L.LedgerEntry.at, L.LedgerEntry.id)).all()
    lines = [{"date": iso(e.at), "kind": e.kind, "orderId": e.order_id or "", "payoutId": e.payout_id or "", "gross": e.gross, "commission": e.commission,
              "tax": e.tax, "net": e.net if not (e.kind == "payout" and e.status == "reversed") else 0, "status": e.status, "reference": e.settlement_id or "",
              "note": e.note} for e in entries]
    totals: dict[str, int] = {}
    for x in lines: totals[x["kind"]] = totals.get(x["kind"], 0) + x["net"]
    opening = bal_before(start)
    from .payout_tax import many
    tds = {k: t for k, v in many(db, [x["payoutId"] for x in lines if x["kind"] == "payout" and x["status"] != "reversed" and x["payoutId"]]).items() if (t := int(v.get("tax") or 0))}      # tax held back of a payout (payout_tax.py)
    return {"creatorId": cid, "month": label, "tds": tds, "currency": "INR", "opening": opening, "closing": opening + sum(totals.values()),
            "totalsByKind": totals, "gross": sum(x["gross"] for x in lines if x["kind"] not in ("payout", "adjustment")),
            "commission": sum(x["commission"] for x in lines), "lines": lines,
            "note": "Opening/closing are earned-minus-withdrawn balances including amounts still in the hold window."}

@router.get("/me/earnings/statement")
def my_statement(month: str | None = Query(None, max_length=7), format: Literal["json", "csv", "xlsx", "pdf"] = "json", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = statement(db, u.id, month)
    if format in ("xlsx", "pdf"): return _to_read(s, u, format)
    return as_csv(s["lines"], f"loopvib-statement-{s['month']}") if format == "csv" else s

EARNED = {"tip": "Props", "gift": "Gift", "membership": "Membership", "digital": "Shop item", "coaching": "Coaching", "booking": "Booking", "refund": "Given back to the buyer", "payout": "Paid out to you", "adjustment": "Corrected by our team"}

def _to_read(s: dict, u: M.User, fmt: str) -> Response:
    """The same month for a person's eyes: rupees, India days and words, instead of the raw rows of the CSV."""
    from .money_book import as_file
    from .money_next import _rs
    from .pay_more import _when
    from .payout_tax import rs
    what = lambda x: EARNED.get(x["kind"], x["kind"].replace("_", " ").capitalize()) + (f" ({rs(t)} of it tax, TDS, held back)" if (t := s["tds"].get(x["payoutId"])) else "")      # noqa: E731
    ms = lambda x: int(dt.datetime.fromisoformat(x).timestamp() * 1000)      # noqa: E731
    return as_file({"title": f"Earnings of {u.name or u.handle}, {s['month']}", "header": ["When (IST)", "What", "Sale (₹)", "Fee (₹)", "Tax (₹)", "You get (₹)", "State", "Payment"],
                    "rows": [["", "At the start of the month", "", "", "", _rs(s["opening"]), "", ""], *([_when(ms(x["date"])), what(x), _rs(x["gross"]), _rs(x["commission"]), _rs(x["tax"]), _rs(x["net"]), x["status"], x["orderId"] or x["payoutId"]] for x in s["lines"])],
                    "total": ["Total", "At the end of the month", "", _rs(s["commission"]), "", _rs(s["closing"]), "", ""], "below": [s["note"]]}, f"loopvib-earnings-{s['month']}", fmt)

@router.get("/admin/books/statements/{cid}")
def creator_statement(cid: str, month: str | None = Query(None, max_length=7), format: Literal["json", "csv", "xlsx"] = "json", a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    if not db.get(M.User, cid): raise HTTPException(404, "Creator not found")
    s = statement(db, cid, month)
    return as_csv(s["lines"], f"statement-{cid}-{s['month']}", format) if format != "json" else s


# ---------- settlement report ----------
@router.get("/admin/books/settlement")
def settlement(fromMs: int = Query(ge=0), toMs: int = Query(ge=0), provider: Literal["razorpay", "cashfree", "phonepe", "paytm", "payu"] | None = None,
               format: Literal["json", "csv", "xlsx"] = "json", a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Per paid order in the window: provider, gross, commission, creator share, refunded, net to platform. Live orders only."""
    if toMs <= fromMs: raise HTTPException(400, "toMs must be after fromMs")
    if toMs - fromMs > 370 * 86_400_000: raise HTTPException(400, "At most about a year per report")
    q = select(M.Order).where(M.Order.status.in_(("paid", "refunded")), M.Order.paid_at >= fromMs, M.Order.paid_at < toMs, M.Order.test_mode == False,  # noqa: E712
                              M.Order.provider != "credits", M.Order.kind != "part", ~M.Order.note.startswith("demo")).order_by(M.Order.paid_at)
    if provider: q = q.where(M.Order.provider == provider)
    orders = db.scalars(q).all(); ids = [o.id for o in orders] or [""]
    led: dict[str, dict] = {}
    for e in db.scalars(select(L.LedgerEntry).where(L.LedgerEntry.order_id.in_(ids))):
        x = led.setdefault(e.order_id, {"creator": 0, "platform": 0, "refunded": 0})
        if e.kind == "refund": x["refunded"] += -e.gross if e.account == "platform" else 0
        x[e.account] += e.net
    rows = [{"orderId": o.id, "paidAt": iso(o.paid_at), "provider": o.provider, "providerRef": o.provider_ref or "", "kind": o.kind, "creatorId": o.creator_id or "",
             "gross": o.amount, "refunded": led.get(o.id, {}).get("refunded", 0), "creatorShare": led.get(o.id, {}).get("creator", 0),
             "platformNet": led.get(o.id, {}).get("platform", 0), "status": o.status} for o in orders]
    if format != "json": return as_csv(rows, f"settlement-{provider or 'all'}-{fromMs}-{toMs}", format)
    tot = {k: sum(r[k] for r in rows) for k in ("gross", "refunded", "creatorShare", "platformNet")}
    return {"currency": "INR", "orders": len(rows), "totals": tot, "rows": rows,
            "note": "Gateway fees aren't known until the provider settlement file is reconciled (/admin/money/reconcile/settlement)."}


from . import makerchecker as _MC
_MC.register("payout.failed")(lambda db, p, ap: mark_failed(p["pid"], FailedIn(reason=p["reason"]), ap, db))
_MC.register("payout.paid")(lambda db, p, ap: mark_paid(p["pid"], PaidIn(reference=p["reference"]), ap, db))


from .config_resolver import BASE as _BASE  # noqa: E402
_BASE["features"].setdefault("creatorTaxDocs", False)


def year_summary(db: Session, cid: str, fy: str) -> dict:
    """One Indian financial year (April to March) of a creator's own ledger, month by month, from the same monthly statement."""
    try: y = int(fy[:4]); assert fy == f"{y}-{str(y + 1)[2:]}"
    except (ValueError, AssertionError): raise HTTPException(400, "fy is like 2025-26")
    from .payout_tax import rs
    months, tot = [], {"gross": 0, "commission": 0, "tax": 0, "earned": 0, "paidOut": 0}; held = 0
    for i in range(12):
        yy, mm = (y, 4 + i) if i < 9 else (y + 1, i - 8)
        s = statement(db, cid, f"{yy}-{mm:02d}")
        tax = sum(x["tax"] for x in s["lines"])
        paid = -sum(x["net"] for x in s["lines"] if x["kind"] == "payout" and x["status"] == "paid")
        held += sum(s["tds"].get(x["payoutId"], 0) for x in s["lines"] if x["kind"] == "payout" and x["status"] == "paid")
        earned = sum(x["net"] for x in s["lines"] if x["kind"] != "payout")
        months.append({"month": s["month"], "gross": s["gross"], "commission": s["commission"], "tax": tax, "earned": earned, "paidOut": paid})
        for k, v in (("gross", s["gross"]), ("commission", s["commission"]), ("tax", tax), ("earned", earned), ("paidOut", paid)): tot[k] += v
    return {"creatorId": cid, "financialYear": fy, "currency": "INR", "months": months, "totals": tot, "tds": held,      # tds: held back from what was paid out
            "note": "A summary of your LoopVib earnings ledger for your own records and your tax filing. It is not a tax certificate: "
                    + (f"LoopVib held back {rs(held)} of tax (TDS) from the payouts of this year; paid out is before that tax. Your certificate is the one from the income tax department." if held else "LoopVib has not deducted or deposited TDS on these amounts.") + " Amounts are in paise."}


@router.get("/me/earnings/tax-summary")
def my_year_summary(fy: str = Query(..., max_length=7), format: Literal["json", "csv"] = "json", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "creatorTaxDocs"): raise HTTPException(404, "Not available")
    s = year_summary(db, u.id, fy)
    if format != "csv": return s
    blank = {k: "" for k in s["months"][0]}
    rows = [*s["months"], {"month": f"total {fy}", **s["totals"]}, {**blank, "month": s["note"]}]      # what goes to an accountant carries its totals and what it isn't
    return as_csv(rows, f"vibeloop-earnings-{fy}")
