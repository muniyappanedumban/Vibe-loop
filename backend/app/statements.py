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
from sqlalchemy import and_, func, or_, select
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
LABEL = {"gateway_clearing": "Money at payment gateways, not yet in the bank", "bank": "Bank", "gst_input_credit": "GST on gateway fees we can claim back", "receivable": "Still owed to us (debit notes, shop cash with drivers)",
         "creator_payable": "Owed to creators", "parts_held": "Paid in parts, not complete yet", "to_give_back": "Paid after the payment was cancelled, to give back", "advertiser_wallet": "Advertisers' prepaid balances", "shop_wallet": "Stores' and delivery people's wallets", "shop_held": "Shop orders not delivered yet", "shop_payable": "Owed to stores", "shop_delivery_cost": "Pay of delivery people", "tax_payable": "GST owed to the government", "tds_payable": "Tax held back from creators (TDS), owed to the government",
         "driver_payable": "Owed to delivery people", "deferred_revenue": "Plans paid for, not yet earned", "revenue_commission": "Share of creators' sales, and our own fees and services", "revenue_subscription": "Plans",
         "revenue_ads": "Ads and leads", "gateway_fees": "Payment gateway fees", "adjustments_expense": "Goodwill and corrections", "offer_funding": "Offers and codes paid by LoopVib", "creator_rewards": "Creators' income for views, ads and rewards"}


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

def given_back(db: Session, start: int, end: int, include_test: bool) -> list[dict]:
    """Refunds as figures of their own: what refunds took out of each income account in this time. The income rows are after this."""
    E, L = J.JournalEntry, J.JournalLine; income = [a for a, k in J.ACCOUNTS.items() if k == "revenue"]
    q = select(L.account, func.sum(L.amount)).join(E, E.id == L.entry_id).where(E.at >= start, E.at < end, L.account.in_(income), or_(E.kind.in_(("refund", "ad_refund", "lead_refund", "shop_fee_back")), and_(E.kind == "shop_settle", L.amount > 0)))      # shop_settle: a debit is money back on a delivered order
    if not include_test: q = q.where(E.test_mode.is_(False))
    return _rows({a: int(n or 0) for a, n in db.execute(q.group_by(L.account))}, "revenue", False)

def profit_and_loss(db: Session, start: int, end: int, include_test: bool) -> dict:
    b = sums(db, start, end, include_test); inc = _rows(b, "revenue", True); cost = _rows(b, "expense", False)
    ti, tc = sum(r["amount"] for r in inc), sum(r["amount"] for r in cost)
    back = given_back(db, start, end, include_test)
    return {"givenBack": back, "totalGivenBack": sum(r["amount"] for r in back), "income": inc, "costs": cost, "totalIncome": ti, "totalCosts": tc, "profit": ti - tc}

def balance_sheet(db: Session, end: int, include_test: bool) -> dict:
    b = sums(db, None, end, include_test); assets = _rows(b, "asset", False); liab = _rows(b, "liability", True)
    kept = -sum(v for a, v in b.items() if J.ACCOUNTS.get(a) in ("revenue", "expense"))
    ta, tl = sum(r["amount"] for r in assets), sum(r["amount"] for r in liab)
    return {"assets": assets, "liabilities": liab, "profitKept": kept, "totalAssets": ta, "totalLiabilities": tl, "balanced": ta == tl + kept}


def _on(db: Session) -> None:
    from .realtime import feature
    if not feature(db, None, SWITCH): raise HTTPException(404, "Not found")

def _csv(name: str, rows: list[tuple], fmt: str = "csv", title: str = "") -> Response:
    if fmt == "pdf":
        from .money_book import as_file
        return as_file({"title": title or name, "header": list(rows[0]), "rows": [list(r) for r in rows[1:-1]], "total": list(rows[-1])}, name, "pdf")
    from .csv_safe import as_asked
    f = io.StringIO(); w = csv.writer(f); [w.writerow(r) for r in rows]
    return as_asked(Response("﻿" + f.getvalue(), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{name}.csv"', "Cache-Control": "no-store"}), fmt)

R = lambda p: f"{p / 100:.2f}"      # noqa: E731  rupees in a CSV cell

@router.get("/admin/journal/profit-and-loss")
def pnl(start: str = Query(alias="from", pattern=DAY), to: str = Query(pattern=DAY), includeTest: bool = False, format: str = Query("json", pattern="^(json|csv|xlsx|pdf)$"),
        a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    _on(db); s, e = _ms(start), _ms(to, True)
    if e <= s: raise HTTPException(400, "The end day is before the start day")
    out = {"from": start, "to": to, "includesTest": includeTest, "currency": "INR", "unit": "paise", **profit_and_loss(db, s, e, includeTest)}
    if format == "json": return out
    audit(db, a.handle, "finance.export", f"profit and loss {start}..{to}"); db.commit()
    return _csv(f"profit-and-loss-{start}-to-{to}", [("Part", "Account", "Rupees")] + [("Income", r["label"], R(r["amount"])) for r in out["income"]]
                + [("Cost", r["label"], R(r["amount"])) for r in out["costs"]] + [("Refunds, already taken off the income", r["label"], R(r["amount"])) for r in out["givenBack"]] + [("Total income", "", R(out["totalIncome"])), ("Total costs", "", R(out["totalCosts"])), ("Profit", "", R(out["profit"]))], format, f"Profit and loss, {start} to {to}" + (", with test money" if includeTest else ""))

@router.get("/admin/journal/balance-sheet")
def bs(asOf: str = Query(pattern=DAY), includeTest: bool = False, format: str = Query("json", pattern="^(json|csv|xlsx|pdf)$"),
       a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    _on(db); out = {"asOf": asOf, "includesTest": includeTest, "currency": "INR", "unit": "paise", **balance_sheet(db, _ms(asOf, True), includeTest)}
    if format == "json": return out
    audit(db, a.handle, "finance.export", f"balance sheet {asOf}"); db.commit()
    return _csv(f"balance-sheet-{asOf}", [("Part", "Account", "Rupees")] + [("Asset", r["label"], R(r["amount"])) for r in out["assets"]]
                + [("Liability", r["label"], R(r["amount"])) for r in out["liabilities"]] + [("Profit kept", "", R(out["profitKept"])), ("Total assets", "", R(out["totalAssets"])),
                ("Total liabilities", "", R(out["totalLiabilities"])), ("Balanced", "", "yes" if out["balanced"] else "NO")], format, f"Balance sheet, {asOf}" + (", with test money" if includeTest else ""))


# ---------------------------------------------------------------- income that comes back every month (financeRepeating, OFF)
BASE["features"].setdefault("financeRepeating", False); META["financeRepeating"] = ("both", "vibeloop8", "normal", ["finance"])
MONTH = 30 * 86_400_000

def repeating(db: Session, now: int, test: bool = False) -> dict:
    """What the plans that run today were bought for, brought to 30 days. An order counts once, only when really paid; free and given plans are 0 and not counted."""
    from .models_earn import Membership
    from .models_shop import ShopPlan, ShopPlanUse
    from .routes_subs import period_ms
    good = lambda o: o is not None and o.status == "paid" and o.amount > 0 and o.currency == "INR" and (test or not o.test_mode)      # noqa: E731
    O = M.Order; money = {"plans": [0, 0], "members": [0, 0], "stores": [0, 0]}; by: dict[str, list] = {}; length: dict[str, int] = {}
    def add(k: str, paise: float): money[k][0] += 1; money[k][1] += paise
    for s, o in db.execute(select(M.Subscription, O).join(O, O.id == M.Subscription.order_id).where(M.Subscription.status == "active", M.Subscription.renews_at > now)):
        if not good(o): continue
        if s.plan_id not in length: length[s.plan_id] = period_ms(db, s.plan_id) or MONTH
        n = o.amount * MONTH / length[s.plan_id]; add("plans", n); r = by.setdefault(s.plan_id, [0, 0]); r[0] += 1; r[1] += n
    for _, o in db.execute(select(Membership.id, O).join(O, O.id == Membership.order_id).where(Membership.status == "active", Membership.renews_at > now)):
        if good(o): add("members", o.fee or 0)      # ours is the fee, the rest is the creator's
    for _, p, o in db.execute(select(ShopPlanUse.id, ShopPlan, O).join(ShopPlan, ShopPlan.id == ShopPlanUse.plan_id).join(O, O.id == ShopPlanUse.pay_order_id).where(ShopPlanUse.from_at <= now, ShopPlanUse.until_at > now, ShopPlanUse.state.in_(("live", "grace")))):
        if good(o) and p.days: add("stores", o.amount * 30 / p.days)
    names = dict(db.execute(select(M.Plan.id, M.Plan.name).where(M.Plan.id.in_(list(by)))).all()) if by else {}
    total = round(sum(v[1] for v in money.values()))
    return {"month": total, "year": total * 12, "parts": [{"key": k, "label": l, "count": money[k][0], "month": round(money[k][1])} for k, l in (("plans", "LoopVib plans"), ("members", "Our part of creators' memberships"), ("stores", "Store and buyer plans"))],
            "plans": sorted(({"id": i, "name": names.get(i, i), "count": c, "month": round(n)} for i, (c, n) in by.items()), key=lambda x: -x["month"])}

@router.get("/admin/finance/repeating")
def repeating_route(includeTest: bool = False, a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, None, "financeRepeating"): raise HTTPException(404, "Not found")
    return {"at": M.now_ms(), "includesTest": includeTest, **repeating(db, M.now_ms(), includeTest)}
