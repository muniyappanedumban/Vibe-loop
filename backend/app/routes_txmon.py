"""ADMIN-3 transaction monitor (finance). Read-only search over payment orders plus a health summary.
Test-mode/sandbox orders are included by default on staging (that is all there is) and flagged per row.
CSV export is audited; amounts are paise."""
import csv, io
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm

router = APIRouter()
FIN = perm("finance")
STUCK_MS = 3_600_000  # created and unpaid for over an hour


def _q(status, provider, kind, q, frm, to, test):
    s = select(M.Order)
    if status: s = s.where(M.Order.status == status)
    if provider: s = s.where(M.Order.provider == provider)
    if kind: s = s.where(M.Order.kind == kind)
    if test is not None: s = s.where(M.Order.test_mode == test)
    if frm: s = s.where(M.Order.at >= frm)
    if to: s = s.where(M.Order.at < to)
    if q: s = s.where(or_(M.Order.id == q, M.Order.provider_ref == q, M.Order.user_id == q, M.Order.creator_id == q))
    return s

def row(o: M.Order) -> dict:
    return {"id": o.id, "userId": o.user_id, "creatorId": o.creator_id, "kind": o.kind, "amount": o.amount, "currency": o.currency, "provider": o.provider,
            "providerRef": o.provider_ref, "status": o.status, "fee": o.fee, "testMode": o.test_mode, "sandbox": (o.provider_ref or "").startswith("sbx_"),
            "at": o.at, "paidAt": o.paid_at}

def stages(db: Session, rows: list[M.Order]) -> dict[str, str]:
    """Audit C-66: the order's status, or what the refunds and disputes say about it. Whether the provider settled it isn't kept per order."""
    from .models_recon import Refund
    ids = [o.id for o in rows]
    if not ids: return {}
    back = set(db.scalars(select(Refund.order_id).where(Refund.order_id.in_(ids), Refund.status == "processed")))
    oid = M.KV.value["orderId"].as_string()
    disputed = set(db.scalars(select(oid).where(M.KV.ns == "disputes", M.KV.value["status"].as_string() == "open", oid.in_(ids))))
    return {o.id: "disputed" if o.id in disputed else "partly_refunded" if o.status == "paid" and o.id in back else o.status for o in rows}

Filters = dict(status=Query(None, max_length=12), provider=Query(None, max_length=12), kind=Query(None, max_length=12), q=Query(None, max_length=80),
               frm=Query(None, alias="from", ge=0), to=Query(None, ge=0), testMode=Query(None))

@router.get("/admin/money/orders")
def orders(status: str | None = Filters["status"], provider: str | None = Filters["provider"], kind: str | None = Filters["kind"], q: str | None = Filters["q"],
           frm: int | None = Filters["frm"], to: int | None = Filters["to"], testMode: bool | None = Filters["testMode"],
           limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0, le=100_000), a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    s = _q(status, provider, kind, q, frm, to, testMode)
    total = db.scalar(select(func.count()).select_from(s.subquery()))
    rows = db.scalars(s.order_by(M.Order.at.desc()).limit(limit).offset(offset)).all()
    st = stages(db, rows)
    return {"total": total, "orders": [{**row(o), "stage": st[o.id]} for o in rows]}

@router.get("/admin/money/orders.csv")
def orders_csv(status: str | None = Filters["status"], provider: str | None = Filters["provider"], kind: str | None = Filters["kind"], q: str | None = Filters["q"],
               frm: int | None = Filters["frm"], to: int | None = Filters["to"], testMode: bool | None = Filters["testMode"],
               a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    buf = io.StringIO(); w = csv.writer(buf); cols = ["id", "userId", "creatorId", "kind", "amount", "currency", "provider", "providerRef", "status", "fee", "testMode", "at", "paidAt"]
    w.writerow(cols)
    for o in db.scalars(_q(status, provider, kind, q, frm, to, testMode).order_by(M.Order.at.desc()).limit(50_000)):
        r = row(o); w.writerow([("'" + v) if isinstance(v, str) and v[:1] in "=+-@" else v for v in (r[c] for c in cols)])
    audit(db, a.handle, "money.orders.export", f"status={status} provider={provider} q={q}"); db.commit()
    return Response(buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="orders.csv"'})

@router.get("/admin/money/health")
def health(hours: int = Query(24, ge=1, le=720), a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Per provider over the window: orders by status, paid share, paid value, and unpaid orders older than an hour;
    webhook events processed (replay table)."""
    now = M.now_ms(); since = now - hours * 3_600_000
    out: dict = {}
    for prov, st, n, amt in db.execute(select(M.Order.provider, M.Order.status, func.count(), func.coalesce(func.sum(M.Order.amount), 0))
                                       .where(M.Order.at >= since).group_by(M.Order.provider, M.Order.status)).all():
        p = out.setdefault(prov, {"byStatus": {}, "paidValue": 0, "stuck": 0, "webhooks": 0})
        p["byStatus"][st] = int(n)
        if st == "paid": p["paidValue"] = int(amt)
    for prov, n in db.execute(select(M.Order.provider, func.count()).where(M.Order.at >= since, M.Order.status.in_(("created", "creating", "unknown")), M.Order.at < now - STUCK_MS)
                              .group_by(M.Order.provider)).all():
        out.setdefault(prov, {"byStatus": {}, "paidValue": 0, "stuck": 0, "webhooks": 0})["stuck"] = int(n)
    for prov, n in db.execute(select(M.WebhookEvent.provider, func.count()).where(M.WebhookEvent.at >= since).group_by(M.WebhookEvent.provider)).all():
        out.setdefault(prov, {"byStatus": {}, "paidValue": 0, "stuck": 0, "webhooks": 0})["webhooks"] = int(n)
    for p in out.values():
        tot = sum(p["byStatus"].values()); p["total"] = tot
        p["paidRate"] = round(p["byStatus"].get("paid", 0) / tot, 4) if tot else None
    return {"hours": hours, "providers": out}
