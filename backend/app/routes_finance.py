"""Financial control centre (Mission Control): one read-only view of the money.

  revenue      — gross paid volume, platform revenue, by kind / provider / month
  commissions  — platform fees taken, effective rate, by kind
  refunds      — requested / processed / failed, refund rate
  settlements  — latest gateway settlement comparison per provider + latest ledger self-check
  liabilities  — what LoopVib owes creators: their share of paid orders, minus refunds, payouts paid and pending

Units: every amount is in minor units (paise) to match orders/refunds. Payouts are stored in rupees and converted (×100).
Only live-mode, non-demo orders count (the same rule as reconciliation). Requires finance.read."""
import datetime as dt
from fastapi import APIRouter, Depends, Query
from sqlalchemy import BigInteger, case, cast, func, literal_column, select, union_all
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import models_recon as R
from .perms import perm

router = APIRouter()
READ = perm("finance.read")
KINDS = {"subscription": "subscriptions", "product": "store", "tip": "tips"}

def _orders(db: Session, months: list[str]):
    """Live paid orders (not those paid with service credits: the money came with the pack) with what was paid back on each. month = its place in `months` (India's months, as on invoices); None = earlier."""
    from .routes_advertisers import month_range
    back = select(R.Refund.order_id, func.sum(R.Refund.amount).label("back")).where(R.Refund.status == "processed").group_by(R.Refund.order_id).subquery()
    at = func.coalesce(M.Order.paid_at, M.Order.at); rf = func.coalesce(back.c.back, 0)
    big = cast(M.Order.amount - M.Order.fee, BigInteger)                            # the creator's share; refunds come out of it pro rata
    share = case((M.Order.amount > 0, big - (rf * big + M.Order.amount // 2) // M.Order.amount), else_=big)
    place = case(*[(at >= month_range(m)[0], i) for i, m in reversed(list(enumerate(months)))])
    return select(M.Order.kind, M.Order.provider, M.Order.creator_id, M.Order.amount, M.Order.fee, rf.label("back"), share.label("share"), place.label("month")).outerjoin(
        back, back.c.order_id == M.Order.id).where(M.Order.status.in_(("paid", "refunded")), M.Order.test_mode.is_(False), M.Order.provider != "credits", M.Order.kind != "part", ~M.Order.note.startswith("demo")).subquery()

@router.get("/admin/finance/overview")
def overview(months: int = Query(6, ge=1, le=24), top: int = Query(10, ge=1, le=50), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    """The database adds up: there can be millions of orders."""
    from .routes_advertisers import IST
    from . import journal as J, pay_orders as PO
    from .ledger import NOT_OURS
    now = M.now_ms(); month_keys = []; d = dt.datetime.fromtimestamp(now / 1000, IST).replace(day=1)
    for _ in range(months): month_keys.insert(0, d.strftime("%Y-%m")); d = (d - dt.timedelta(days=1)).replace(day=1)
    o = _orders(db, month_keys); own = o.c.creator_id.is_(None)
    gross = fees = refunded = platform_plans = count = 0; by_kind: dict[str, dict] = {}; by_provider: dict[str, dict] = {}
    by_month = {m: {"month": m, "gross": 0, "fees": 0, "refunded": 0, "orders": 0} for m in month_keys}
    for kind, provider, ours, month, n, amount, fee, back in db.execute(select(o.c.kind, o.c.provider, own, o.c.month, func.count(), func.sum(o.c.amount), func.sum(o.c.fee), func.sum(o.c.back))
                                                                        .group_by(o.c.kind, o.c.provider, own, o.c.month)):
        amount, fee, back = int(amount), 0 if kind in NOT_OURS else int(fee), int(back); gross += amount; fees += fee; refunded += back; count += n
        if ours and kind not in NOT_OURS: platform_plans += amount - back - fee          # LoopVib's own sales (plans, RAJI, services, joining fees) are its revenue in full, their fee stands in `fees` already; creator-linked orders earn it the fee
        rows = [by_kind.setdefault(KINDS.get(kind, kind), {"gross": 0, "fees": 0, "orders": 0, "refunded": 0})] + ([by_month[month_keys[month]]] if month is not None else [])
        for x in rows: x["gross"] += amount; x["fees"] += fee; x["orders"] += n; x["refunded"] += back
        p = by_provider.setdefault(provider, {"gross": 0, "orders": 0}); p["gross"] += amount; p["orders"] += n
    # Not money yet: started in the last 7 days and neither paid nor given up
    open_n, open_sum = db.execute(select(func.count(), func.coalesce(func.sum(M.Order.amount), 0)).where(M.Order.at >= now - 7 * 86_400_000, M.Order.status.in_(("created", *PO.UNRESOLVED)), M.Order.test_mode.is_(False))).one()
    tax = -int(db.scalar(select(func.sum(J.JournalLine.amount)).join(J.JournalEntry, J.JournalEntry.id == J.JournalLine.entry_id)
                         .where(J.JournalLine.account == "tax_payable", J.JournalEntry.test_mode.is_(False))) or 0)

    # ---- refunds ----
    by_state = {st: {"count": n, "amount": int(x)} for st, n, x in db.execute(select(R.Refund.status, func.count(), func.sum(R.Refund.amount)).join(M.Order, M.Order.id == R.Refund.order_id)
                                                                                      .where(M.Order.test_mode.is_(False), M.Order.provider != "credits", M.Order.kind != "part", ~M.Order.note.startswith("demo")).group_by(R.Refund.status))}      # live money, as everything on this page
    refund_block = {**{st: by_state.get(st, {"count": 0, "amount": 0}) for st in ("requested", "processing", "processed", "failed")}, "rate": round(refunded / gross, 4) if gross else 0.0}

    # ---- settlements (from reconciliation runs) ----
    runs = db.scalars(select(R.ReconRun).order_by(R.ReconRun.at.desc()).limit(200)).all()
    latest_ledger = next((r for r in runs if r.kind == "ledger"), None)
    latest_settle: dict[str, dict] = {}
    for r in runs:
        prov = (r.summary or {}).get("provider")
        if r.kind == "settlement" and prov and prov not in latest_settle:
            latest_settle[prov] = {"runId": r.id, "at": r.at, "by": r.by, **{k: (r.summary or {}).get(k) for k in ("rows", "matched", "issues", "errors")}}
    settlements = {"providers": {p: latest_settle.get(p) for p in sorted(set(by_provider) | set(latest_settle))},
                   "ledgerCheck": {"runId": latest_ledger.id, "at": latest_ledger.at, "issues": (latest_ledger.summary or {}).get("issues"),
                                   "errors": (latest_ledger.summary or {}).get("errors")} if latest_ledger else None,
                   "staleDays": round((now - latest_ledger.at) / 86_400_000, 1) if latest_ledger else None}

    # ---- creator liabilities ----
    zero = literal_column("0"); rupees = M.Payout.amount_paise; waits = M.Payout.status == "pending_review"
    moves = union_all(select(o.c.creator_id.label("who"), case((o.c.share > 0, o.c.share), else_=0).label("earned"), zero.label("paid"), zero.label("pending")).where(~own),
                      select(M.Payout.creator_id, zero, case((waits, 0), else_=rupees), case((waits, rupees), else_=0)).where(M.Payout.status.not_in({"rejected", "failed", "cancelled", "reversed"}))).subquery()
    per = select(moves.c.who, func.sum(moves.c.earned).label("earned"), func.sum(moves.c.paid).label("paid"), func.sum(moves.c.pending).label("pending")).group_by(moves.c.who).subquery()
    owed = per.c.earned - per.c.paid - per.c.pending
    n, earned, paid, pending, owing, over = (int(x or 0) for x in db.execute(select(func.count(), func.sum(per.c.earned), func.sum(per.c.paid), func.sum(per.c.pending),
                                                                                    func.sum(case((owed > 0, owed), else_=0)), func.sum(case((owed < 0, 1), else_=0))).select_from(per)).one())
    rows = [{"creatorId": who, "handle": h or who, "name": nm or "", "earned": int(e), "paidOut": int(pd), "pendingPayout": int(pn), "owed": int(e - pd - pn), "overpaid": e - pd - pn < 0}
            for who, e, pd, pn, h, nm in db.execute(select(per, M.User.handle, M.User.name).outerjoin(M.User, M.User.id == per.c.who).order_by(owed.desc(), per.c.who).limit(top))]
    liabilities = {"creators": n, "earned": earned, "paidOut": paid, "pendingPayouts": pending, "owed": owing, "overpaidCreators": over, "top": rows}

    return {"currency": "INR", "unit": "paise", "generatedAt": now,
            "revenue": {"gross": gross, "net": gross - refunded, "platform": fees + platform_plans, "paidOrders": count, "tax": tax, "pending": {"count": open_n, "amount": int(open_sum)},
                        "byKind": by_kind, "byProvider": by_provider, "byMonth": list(by_month.values())},
            "commissions": {"fees": fees, "effectiveRate": round(fees / gross, 4) if gross else 0.0,
                            "byKind": {k: {"fees": v["fees"], "rate": round(v["fees"] / v["gross"], 4) if v["gross"] else 0.0} for k, v in by_kind.items()}},
            "refunds": refund_block, "settlements": settlements, "liabilities": liabilities,
            "notes": ["Live-mode, non-demo orders only; test-mode payments are excluded.",
                      "Creator share = order amount − platform fee, reduced pro rata by processed refunds. Payouts in review count as pending, approved ones as paid out.",
                      "These numbers come from the last check on the page Match payments. Run it again after each payout of the payment company."]}
