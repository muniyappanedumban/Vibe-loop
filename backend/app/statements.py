"""Profit and loss, and balance sheet, from the double-entry journal (owner "OK all", 15 Dec 2026). Switch financeStatements (OFF).

Nothing here is a new book: both read journal lines (journal.py), the same lines as the trial balance.
  P&L (from..to, India days)   income = revenue accounts (credits, sign flipped); costs = expense accounts; profit = income - costs
  Balance sheet (as at a day)  assets, liabilities, and the profit kept so far (all income minus all costs up to that day). Assets =
                               liabilities + profit kept always holds, because every entry balances; "balanced" says so for the numbers shown.
Test-mode entries are left out unless includeTest. Amounts are paise. CSV: ?format=csv (finance.read; each export is audited).

  GET /admin/journal/profit-and-loss?from=YYYY-MM-DD&to=YYYY-MM-DD[&includeTest=1][&format=csv]
  GET /admin/journal/balance-sheet?asOf=YYYY-MM-DD[&includeTest=1][&format=csv]
"""
import csv, datetime as dt, io
from collections import defaultdict
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import journal as J
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import audit

router = APIRouter(tags=["finance"])
SWITCH = "financeStatements"
BASE["features"].setdefault(SWITCH, False); META[SWITCH] = ("both", "vibeloop5", "normal", ["finance"])
IST = dt.timezone(dt.timedelta(hours=5, minutes=30)); DAY = r"^20\d\d-\d\d-\d\d$"
LABEL = {"gateway_clearing": "Money at payment gateways, not yet in the bank", "bank": "Bank", "gst_input_credit": "GST on gateway fees we can claim back", "receivable": "Customers still owe us (debit notes)",
         "creator_payable": "Owed to creators", "advertiser_wallet": "Advertisers' prepaid balances", "shop_wallet": "Stores' and delivery people's wallets", "shop_held": "Shop orders not delivered yet", "shop_payable": "Owed to stores", "shop_delivery_cost": "Paid to delivery people", "tax_payable": "GST owed to the government",
         "deferred_revenue": "Plans paid for, not yet earned", "revenue_commission": "Commission on creator sales", "revenue_subscription": "Plans",
         "revenue_ads": "Ads and leads", "gateway_fees": "Payment gateway fees", "adjustments_expense": "Goodwill and corrections"}


def _ms(day: str, end: bool = False) -> int:
    try: d = dt.datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=IST)
    except ValueError: raise HTTPException(400, "Use a real day, YYYY-MM-DD")
    return int((d + dt.timedelta(days=1 if end else 0)).timestamp() * 1000)

def sums(db: Session, start: int | None, end: int, include_test: bool) -> dict[str, int]:
    """Journal balance per account for entries in [start, end) (start None = from the beginning). + debit, - credit."""
    q = select(J.JournalLine.account, func.sum(J.JournalLine.amount)).join(J.JournalEntry, J.JournalEntry.id == J.JournalLine.entry_id).where(J.JournalEntry.at < end)
    if start is not None: q = q.where(J.JournalEntry.at >= start)
    if not include_test: q = q.where(J.JournalEntry.test_mode == False)  # noqa: E712
    out: dict = defaultdict(int)
    for a, s in db.execute(q.group_by(J.JournalLine.account)).all(): out[a] += int(s or 0)
    return dict(out)

def _rows(b: dict, kind: str, flip: bool) -> list[dict]:
    return [{"account": a, "label": LABEL.get(a, a), "amount": -v if flip else v} for a, v in sorted(b.items()) if J.ACCOUNTS.get(a) == kind and v]

def profit_and_loss(db: Session, start: int, end: int, include_test: bool) -> dict:
    b = sums(db, start, end, include_test); inc = _rows(b, "revenue", True); cost = _rows(b, "expense", False)
    ti, tc = sum(r["amount"] for r in inc), sum(r["amount"] for r in cost)
    return {"income": inc, "costs": cost, "totalIncome": ti, "totalCosts": tc, "profit": ti - tc}

def balance_sheet(db: Session, end: int, include_test: bool) -> dict:
    b = sums(db, None, end, include_test); assets = _rows(b, "asset", False); liab = _rows(b, "liability", True)
    kept = -sum(v for a, v in b.items() if J.ACCOUNTS.get(a) in ("revenue", "expense"))
    ta, tl = sum(r["amount"] for r in assets), sum(r["amount"] for r in liab)
    return {"assets": assets, "liabilities": liab, "profitKept": kept, "totalAssets": ta, "totalLiabilities": tl, "balanced": ta == tl + kept}


def _on(db: Session) -> None:
    from .realtime import feature
    if not feature(db, None, SWITCH): raise HTTPException(404, "Not found")

def _csv(name: str, rows: list[tuple], fmt: str = "csv") -> Response:
    from .csv_safe import as_asked
    f = io.StringIO(); w = csv.writer(f); [w.writerow(r) for r in rows]
    return as_asked(Response("﻿" + f.getvalue(), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{name}.csv"', "Cache-Control": "no-store"}), fmt)

R = lambda p: f"{p / 100:.2f}"      # noqa: E731  rupees in a CSV cell

@router.get("/admin/journal/profit-and-loss")
def pnl(start: str = Query(alias="from", pattern=DAY), to: str = Query(pattern=DAY), includeTest: bool = False, format: str = Query("json", pattern="^(json|csv|xlsx)$"),
        a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    _on(db); s, e = _ms(start), _ms(to, True)
    if e <= s: raise HTTPException(400, "The end day is before the start day")
    out = {"from": start, "to": to, "includesTest": includeTest, "currency": "INR", "unit": "paise", **profit_and_loss(db, s, e, includeTest)}
    if format == "json": return out
    audit(db, a.handle, "finance.export", f"profit and loss {start}..{to}"); db.commit()
    return _csv(f"profit-and-loss-{start}-to-{to}", [("Part", "Account", "Rupees")] + [("Income", r["label"], R(r["amount"])) for r in out["income"]]
                + [("Cost", r["label"], R(r["amount"])) for r in out["costs"]] + [("Total income", "", R(out["totalIncome"])), ("Total costs", "", R(out["totalCosts"])), ("Profit", "", R(out["profit"]))], format)

@router.get("/admin/journal/balance-sheet")
def bs(asOf: str = Query(pattern=DAY), includeTest: bool = False, format: str = Query("json", pattern="^(json|csv|xlsx)$"),
       a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    _on(db); out = {"asOf": asOf, "includesTest": includeTest, "currency": "INR", "unit": "paise", **balance_sheet(db, _ms(asOf, True), includeTest)}
    if format == "json": return out
    audit(db, a.handle, "finance.export", f"balance sheet {asOf}"); db.commit()
    return _csv(f"balance-sheet-{asOf}", [("Part", "Account", "Rupees")] + [("Asset", r["label"], R(r["amount"])) for r in out["assets"]]
                + [("Liability", r["label"], R(r["amount"])) for r in out["liabilities"]] + [("Profit kept", "", R(out["profitKept"])), ("Total assets", "", R(out["totalAssets"])),
                ("Total liabilities", "", R(out["totalLiabilities"])), ("Balanced", "", "yes" if out["balanced"] else "NO")], format)
