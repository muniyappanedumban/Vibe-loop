"""Revenue Pulse monthly report from real orders (owner 29 Nov: no demo data, INR only).
GET /admin/revenue/monthly?months=6  → per India-time month: paid orders, gross and VibeLoop fees in paise, split live / test."""
import datetime as dt
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .perms import perm

router = APIRouter(tags=["revenue"])
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))

@router.get("/admin/revenue/monthly")
def monthly(months: int = Query(6, ge=1, le=24), a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    now = dt.datetime.now(IST); keys = []
    y, m = now.year, now.month
    for _ in range(months): keys.append(f"{y:04d}-{m:02d}"); m -= 1; y, m = (y - 1, 12) if m == 0 else (y, m)
    keys.reverse(); start = dt.datetime(int(keys[0][:4]), int(keys[0][5:]), 1, tzinfo=IST); since = int(start.timestamp() * 1000)
    out = {k: {"month": k, "orders": 0, "gross": 0, "fees": 0, "testOrders": 0, "testGross": 0} for k in keys}
    for o in db.scalars(select(M.Order).where(M.Order.status == "paid", M.Order.paid_at >= since, M.Order.currency == "INR")):
        k = dt.datetime.fromtimestamp(o.paid_at / 1000, IST).strftime("%Y-%m"); r = out.get(k)
        if not r: continue
        if o.test_mode: r["testOrders"] += 1; r["testGross"] += o.amount
        else: r["orders"] += 1; r["gross"] += o.amount; r["fees"] += o.fee or 0
    return {"currency": "INR", "unit": "paise", "months": list(out.values()), "note": "Paid orders only (verified by the payment provider). Test-mode orders are shown separately and never counted as revenue."}
