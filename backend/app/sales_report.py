"""Audit C-72: what was sold, by item and by state. Money collected is not VibeLoop's money: `kept` is the platform's own share in the ledger, after
refunds. Real, confirmed orders only; states with few buyers are folded into "Other", and "Other" takes the
smallest state shown until it has enough buyers itself: one person's purchases can't be read from it, nor from the total minus the states.
  GET /admin/finance/sales?months&includeTest"""
import datetime as dt
from fastapi import APIRouter, Depends, Query
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session
from . import ledger as L, models as M, models_recon as R
from .db import get_db
from .perms import perm
from .price_book import OrderLine
from .security import audit

router = APIRouter(tags=["finance"])
FEW = 10
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


@router.get("/admin/finance/sales")
def sales(months: int = Query(3, ge=1, le=36), includeTest: bool = False, a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    n = dt.datetime.now(IST); y, m = divmod(n.year * 12 + n.month - months, 12); start = int(dt.datetime(y, m + 1, 1, tzinfo=IST).timestamp() * 1000); O = M.Order
    w = and_(O.status.in_(("paid", "refunded", "chargeback")), O.paid_at >= start, O.currency == "INR", ~O.note.startswith("demo"), *(() if includeTest else (O.test_mode.is_(False),)))
    back = select(R.Refund.order_id.label("i"), func.sum(R.Refund.amount).label("n")).where(R.Refund.status == "processed", R.Refund.order_id.in_(select(O.id).where(w))).group_by(R.Refund.order_id).subquery()
    kept = select(L.LedgerEntry.order_id.label("i"), func.sum(L.LedgerEntry.net).label("n")).where(L.LedgerEntry.account == "platform", L.LedgerEntry.order_id.in_(select(O.id).where(w))).group_by(L.LedgerEntry.order_id).subquery()
    sums = (func.count(O.id), func.sum(O.amount), func.coalesce(func.sum(back.c.n), 0), func.coalesce(func.sum(kept.c.n), 0))
    q = lambda *by: select(*by, *sums).select_from(O).outerjoin(back, back.c.i == O.id).outerjoin(kept, kept.c.i == O.id)
    row = lambda r: {"orders": int(r[0]), "collected": int(r[1] or 0), "refunded": int(r[2]), "kept": int(r[3])}
    items = [{"kind": k, **row(r)} for k, *r in db.execute(q(O.kind).where(w).group_by(O.kind))]
    plans = dict(db.execute(select(M.Plan.id, M.Plan.name)).all())
    subs = [{"plan": plans.get(i, i), **row(r)} for i, *r in db.execute(q(O.ref_id).where(w, O.kind == "subscription").group_by(O.ref_id))]
    people = func.count(func.distinct(O.user_id)); s = func.coalesce(M.User.state, "")
    found = sorted(((who if st else 0, who, st, row(r)) for st, who, *r in db.execute(select(s, people, *sums).select_from(O).join(M.User, M.User.id == O.user_id).outerjoin(back, back.c.i == O.id).outerjoin(kept, kept.c.i == O.id).where(w).group_by(s))), key=lambda x: x[:3])      # no state first, then the fewest buyers
    states: dict[str, dict] = {}; other = 0
    for _, who, st, r in found:
        fold = not st or who < FEW or 0 < other < FEW
        if fold: other += who
        x = states.setdefault("Other" if fold else st, dict.fromkeys(r, 0))
        for k, v in r.items(): x[k] += v
    services = [{"code": c, "name": nm, "sold": int(k), "listed": int(v)} for c, nm, k, v in db.execute(select(OrderLine.code, func.max(OrderLine.name), func.sum(OrderLine.qty), func.sum(OrderLine.unit_price * OrderLine.qty))
                .join(O, O.id == OrderLine.order_id).where(w).group_by(OrderLine.code).order_by(OrderLine.code))]      # before any discount
    audit(db, a.handle, "finance.sales.view", f"months={months} includeTest={includeTest}"); db.commit()
    big = lambda xs: sorted(xs, key=lambda x: -x["collected"])
    return {"unit": "paise", "from": start, "includesTest": includeTest, "byKind": big(items), "byPlan": big(subs), "services": services, "byState": big([{"state": k, **v} for k, v in states.items()]),
            "note": "Collected is what people paid. Kept is VibeLoop's own share after refunds, GST included; the rest is creators' money or ad money not spent yet. Neither is profit."}
