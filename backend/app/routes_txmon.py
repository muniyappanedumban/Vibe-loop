"""ADMIN-3 transaction monitor (finance). Read-only search over payment orders plus a health summary.
Test-mode/sandbox orders are included by default on staging (that is all there is) and flagged per row.
CSV export is audited; amounts are paise."""
import csv, datetime as dt, io, re
from zoneinfo import ZoneInfo
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import select, func, literal, or_
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm

router = APIRouter()
FIN = perm("finance")
STUCK_MS = 3_600_000  # created and unpaid for over an hour


def _q(status, provider, kind, q, frm, to, test, way=None, plan=None, standing=None):
    s = select(M.Order)
    if standing:
        from .pay_standing import expr
        s = s.where(expr() == standing)
    if status: s = s.where(M.Order.status == status)
    if provider: s = s.where(M.Order.provider == provider)
    if kind: s = s.where(M.Order.kind == kind)
    if plan: s = s.where(M.Order.kind == "subscription", M.Order.ref_id == plan)
    if way: s = s.where(M.Order.id.in_(select(M.KV.key).where(M.KV.ns == "payhow", M.KV.value["way"].as_string() == way)))
    if test is not None: s = s.where(M.Order.test_mode == test)
    if frm: s = s.where(M.Order.at >= frm)
    if to: s = s.where(M.Order.at < to)
    if q:      # also the person by name or @ID, and a payment to our own UPI ID by the payer's bank number
        q = q.strip(); h = q.lstrip("@").lower(); who = select(M.User.id).where(or_(func.lower(M.User.handle).in_([h, f"@{h}"]), func.lower(M.User.name) == q.lower()))
        s = s.where(or_(M.Order.id == q, M.Order.provider_ref == q, M.Order.user_id == q, M.Order.creator_id == q, M.Order.user_id.in_(who),
                        *([M.Order.id.in_(select(M.KV.key).where(M.KV.ns == "utr_check", M.KV.value["utr"].as_string() == q))] if re.fullmatch(r"\d{12}", q) else [])))
    return s

def row(o: M.Order) -> dict:
    return {"id": o.id, "userId": o.user_id, "creatorId": o.creator_id, "kind": o.kind, "amount": o.amount, "currency": o.currency, "provider": o.provider,
            "providerRef": o.provider_ref, "status": o.status, "fee": o.fee, "testMode": o.test_mode, "sandbox": (o.provider_ref or "").startswith("sbx_"),
            "at": o.at, "paidAt": o.paid_at}

def payers(db: Session, ids) -> dict[str, dict]:
    """The name and @ID of who paid, for finance's lists (owner, 27 Dec: staff must see which person paid)."""
    ids = {i for i in ids if i}
    return {i: {"payerName": n, "payerHandle": h} for i, n, h in db.execute(select(M.User.id, M.User.name, M.User.handle).where(M.User.id.in_(ids)))} if ids else {}

def hows(db: Session, ids: list[str]) -> dict[str, dict]:
    """How each was paid and why it failed, as the gateway said (pay_more.note_how)."""
    return {k: {"way": v.get("way"), "failReason": v.get("why")} for k, v in db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == "payhow", M.KV.key.in_(ids)))} if ids else {}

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
               frm=Query(None, alias="from", ge=0), to=Query(None, ge=0), testMode=Query(None), way=Query(None, max_length=40), plan=Query(None, max_length=80), standing=Query(None, max_length=16))

@router.get("/admin/money/orders")
def orders(status: str | None = Filters["status"], provider: str | None = Filters["provider"], kind: str | None = Filters["kind"], q: str | None = Filters["q"],
           frm: int | None = Filters["frm"], to: int | None = Filters["to"], testMode: bool | None = Filters["testMode"], way: str | None = Filters["way"], plan: str | None = Filters["plan"], standing: str | None = Filters["standing"],
           limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0, le=100_000), a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    s = _q(status, provider, kind, q, frm, to, testMode, way, plan, standing)
    total = db.scalar(select(func.count()).select_from(s.subquery()))
    rows = db.scalars(s.order_by(M.Order.at.desc()).limit(limit).offset(offset)).all()
    st = stages(db, rows)
    how = hows(db, [o.id for o in rows]); who = payers(db, {o.user_id for o in rows})
    from . import pay_standing as PS
    say = PS.of(db, [o.id for o in rows]) if PS.on(db) else {}
    return {"total": total, "orders": [{**row(o), "stage": st[o.id], **how.get(o.id, {}), **who.get(o.user_id, {}), **({"standing": say[o.id], "standingName": PS.NAMES[say[o.id]], **({"payUrl": o.pay_url} if say[o.id] == "pending" and (o.pay_url or "").startswith("https://") else {})} if o.id in say else {})} for o in rows], **({"standings": PS.NAMES} if PS.on(db) else {})}

@router.get("/admin/money/orders-by")
def orders_by(status: str | None = Filters["status"], provider: str | None = Filters["provider"], kind: str | None = Filters["kind"], q: str | None = Filters["q"],
              frm: int | None = Filters["frm"], to: int | None = Filters["to"], testMode: bool | None = Filters["testMode"], way: str | None = Filters["way"], plan: str | None = Filters["plan"], standing: str | None = Filters["standing"],
              a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """The orders of the list, counted by gateway, by way to pay, by what was bought, by plan and by day (India time): how many were started, how many were paid, and the money of the paid ones."""
    o = _q(status, provider, kind, q, frm, to, testMode, way, plan, standing).subquery(); paid = o.c.paid_at.is_not(None)      # later given back: it was still paid
    from sqlalchemy import desc
    def by(key, src=o, n=200, newest=False):
        k = key.label("k"); c = func.count()
        rows = db.execute(select(k, c, func.count().filter(paid), func.coalesce(func.sum(o.c.amount).filter(paid), 0)).select_from(src).group_by("k").order_by(desc("k") if newest else c.desc()).limit(n)).all()
        return [{"key": x, "orders": int(t), "paid": int(p), "paidRate": round(p / t, 4), "value": int(v)} for x, t, p, v in rows]
    how = o.outerjoin(M.KV, (M.KV.ns == "payhow") & (M.KV.key == o.c.id)); subs = o.c.kind == "subscription"
    from sqlalchemy import case
    from .money_pauses import NAMES
    plans = [x for x in by(case((subs, o.c.ref_id))) if x["key"]]; names = dict(db.execute(select(M.Plan.id, M.Plan.name).where(M.Plan.id.in_([x["key"] for x in plans]))).all()) if plans else {}
    return {"gateway": by(o.c.provider), "way": by(M.KV.value["way"].as_string(), how), "kind": [{**x, "name": NAMES.get(x["key"], x["key"])} for x in by(o.c.kind)], "plan": [{**x, "name": names.get(x["key"], x["key"])} for x in plans],
            "day": by(func.to_char(func.timezone("Asia/Kolkata", func.to_timestamp(o.c.at / 1000.0)), "YYYY-MM-DD"), n=92, newest=True)}

@router.get("/admin/money/orders.csv")
def orders_csv(status: str | None = Filters["status"], provider: str | None = Filters["provider"], kind: str | None = Filters["kind"], q: str | None = Filters["q"],
               frm: int | None = Filters["frm"], to: int | None = Filters["to"], testMode: bool | None = Filters["testMode"], way: str | None = Filters["way"], plan: str | None = Filters["plan"], standing: str | None = Filters["standing"],
               a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    buf = io.StringIO(); w = csv.writer(buf); cols = ["id", "userId", "creatorId", "kind", "amount", "currency", "provider", "providerRef", "status", "fee", "testMode", "at", "paidAt"]
    from .csv_safe import row as safe
    from . import pay_standing as PS
    more = PS.on(db); w.writerow([*cols, *(["standing"] if more else []), "paidBy", "paidById"])
    for o, now, name, handle in db.execute(_q(status, provider, kind, q, frm, to, testMode, way, plan, standing).add_columns(PS.expr() if more else literal(""), M.User.name, M.User.handle).outerjoin(M.User, M.User.id == M.Order.user_id).order_by(M.Order.at.desc()).limit(50_000)):
        r = row(o); w.writerow(safe([r[c] for c in cols] + ([PS.NAMES[now]] if more else []) + [name or "", handle or ""]))
    audit(db, a.handle, "money.orders.export", f"status={status} provider={provider} q={q}"); db.commit()
    return Response(buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="orders.csv"'})

DAY, ROWS = 86_400_000, 50_000
GONE = {"cancel_scheduled": "cancelled, runs to the end", "cancelled": "cancelled", "admin_cancel_now": "cancelled by staff", "resumed": "cancellation taken back"}

@router.get("/admin/money/plans.csv")
def plans_csv(by: Literal["plan", "region", "renewal", "cancellation"], frm: int = Query(alias="from", ge=0), to: int = Query(ge=0), testMode: bool = False,
              a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """R67 section 16: subscription money as a file, by plan or by state (one row per currency), or the list of renewals or cancellations. Times are India time."""
    from sqlalchemy import case
    from .kvutil import kv_ms
    from .models_recon import Refund
    from .routes_subs import SubEvent
    if not frm < to <= frm + 366 * DAY: raise HTTPException(400, "Choose up to one year")
    O, S = M.Order, M.Subscription; paid = [O.kind == "subscription", O.paid_at >= frm, O.paid_at < to, O.test_mode == testMode, ~func.coalesce(O.note, "").startswith("demo")]; renewal = func.coalesce(O.note, "").like("renewal:%")
    when = lambda ms: dt.datetime.fromtimestamp(ms / 1000, ZoneInfo("Asia/Kolkata")).strftime("%Y-%m-%d %H:%M")   # noqa: E731
    money = lambda n: f"{int(n or 0) / 100:.2f}"   # noqa: E731
    names = dict(db.execute(select(M.Plan.id, M.Plan.name)).all())
    if by in ("plan", "region"):
        back = select(Refund.order_id, func.sum(Refund.amount).label("amount")).where(Refund.status == "processed").group_by(Refund.order_id).subquery()
        oid = M.KV.value["orderId"].as_string()      # what the bank took after a lost dispute; a refund of the same order is already left out of takenBack
        bank = select(oid.label("order_id"), func.sum(func.coalesce(kv_ms("takenBack"), kv_ms("amount"), 0)).label("amount")).where(M.KV.ns == "disputes", M.KV.value["status"].as_string() == "lost").group_by(oid).subquery()
        key = O.ref_id if by == "plan" else func.upper(func.coalesce(M.User.state, ""))
        q = select(key, O.currency, func.sum(case((renewal, 0), else_=1)), func.sum(case((renewal, 1), else_=0)), func.sum(O.amount), func.sum(func.coalesce(back.c.amount, 0)), func.sum(func.coalesce(bank.c.amount, 0)))
        q = q.select_from(O).outerjoin(M.User, M.User.id == O.user_id).outerjoin(back, back.c.order_id == O.id).outerjoin(bank, bank.c.order_id == O.id).where(*paid).group_by(key, O.currency).order_by(key, O.currency)
        head = [by if by == "plan" else "state", "currency", "first payments", "renewals", "paid", "refunded", "lost disputes", "kept"]
        rows = [[names.get(k, k) if by == "plan" else k or "not known", c, n, r, money(amt), money(b), money(x), money(amt - b - x)] for k, c, n, r, amt, b, x in db.execute(q)]
    elif by == "renewal":
        head = ["time", "person", "plan", "result", "currency", "amount", "order"]
        q = select(O.paid_at, O.user_id, O.ref_id, O.currency, O.amount, O.id).where(*paid, renewal).order_by(O.paid_at.desc()).limit(ROWS + 1)
        rows = [(t, [when(t), u, names.get(p, p), "paid", c, money(n), oid]) for t, u, p, c, n, oid in db.execute(q)]
        rows += [(t, [when(t), u, names.get(p, p), "not paid", "", "", ""]) for t, u, p in _events(db, frm, to, ("past_due",), testMode, SubEvent.at, S.user_id, S.plan_id)]
        rows = [r for _, r in sorted(rows, key=lambda x: -x[0])]
    else:
        head = ["time", "person", "plan", "what", "note"]
        rows = [[when(t), u, names.get(p, p), GONE[k], d] for t, u, p, k, d in _events(db, frm, to, tuple(GONE), testMode, SubEvent.at, S.user_id, S.plan_id, SubEvent.kind, SubEvent.detail)]
    if len(rows) > ROWS: raise HTTPException(400, "Too many rows. Choose a shorter time")      # never a file with some missing
    buf = io.StringIO(); w = csv.writer(buf); w.writerow(head)
    for r in rows: w.writerow([("'" + v) if isinstance(v, str) and v[:1] in ("=", "+", "-", "@") and not re.fullmatch(r"-\d+\.\d\d", v) else v for v in r])
    audit(db, a.handle, "money.plans.export", f"{by} {when(frm)} to {when(to)}{' test' if testMode else ''}: {len(rows)} rows"); db.commit()
    return Response(buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="subscriptions-{by}.csv"'})

def _events(db: Session, frm: int, to: int, kinds: tuple, test: bool, *cols):
    """What happened to subscriptions. One whose payment isn't there (a free trial) counts as real."""
    from .routes_subs import SubEvent
    q = select(*cols).select_from(SubEvent).join(M.Subscription, M.Subscription.id == SubEvent.sub_id).outerjoin(M.Order, M.Order.id == M.Subscription.order_id)
    return db.execute(q.where(SubEvent.at >= frm, SubEvent.at < to, SubEvent.kind.in_(kinds), func.coalesce(M.Order.test_mode, False) == test).order_by(SubEvent.at.desc()).limit(ROWS + 1)).all()

def look(db: Session, since: int, most: int = 50) -> list[dict]:
    """Payments a person has to look at (pay_orders.alert): maybe paid twice, paid too little, no clear answer. Gone from here once the money went back or the order was closed without a payment."""
    from .pay_orders import NS
    from .routes_recon import refunded_sum
    out = []
    for o, r in db.execute(select(M.Order, M.KV).join(M.KV, (M.KV.ns == NS) & (M.KV.key == M.Order.id)).where(M.Order.at >= since).order_by(M.Order.at.desc()).limit(1000)):
        why = (r.value or {}).get("alerts") or []
        if not why or o.status in ("failed", "expired", "cancelled", "refunded") or o.status == "paid" and refunded_sum(db, o.id) >= o.amount: continue
        out.append({"id": o.id, "kind": o.kind, "amount": o.amount, "status": o.status, "at": o.at, "testMode": bool(o.test_mode), "twice": any("refund" in w for w in why), "why": why[-1]})
        if len(out) >= most: break
    return out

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
    return {"hours": hours, "providers": out, "look": look(db, since)}
