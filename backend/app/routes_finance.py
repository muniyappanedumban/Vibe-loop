"""Financial control centre (Mission Control): one read-only view of the money.

  revenue      — gross paid volume, platform revenue, by kind / provider / month
  commissions  — platform fees taken, effective rate, by kind
  refunds      — requested / processed / failed, refund rate
  settlements  — latest gateway settlement comparison per provider + latest ledger self-check
  liabilities  — what VibeLoop owes creators: their share of paid orders, minus refunds, payouts paid and pending

Units: every amount is in minor units (paise) to match orders/refunds. Payouts are stored in rupees and converted (×100).
Only live-mode, non-demo orders count (the same rule as reconciliation). Requires finance.read."""
import datetime as dt
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import models_recon as R
from .perms import perm

router = APIRouter()
READ = perm("finance.read")
KINDS = {"subscription": "subscriptions", "product": "store", "tip": "tips"}

def _month(ms: int) -> str: return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).strftime("%Y-%m")

@router.get("/admin/finance/overview")
def overview(months: int = Query(6, ge=1, le=24), top: int = Query(10, ge=1, le=50), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    orders = db.scalars(select(M.Order).where(M.Order.status.in_(("paid", "refunded")), M.Order.test_mode.is_(False), ~M.Order.note.startswith("demo"))).all()
    refunds = db.scalars(select(R.Refund)).all()
    live_ids = {o.id for o in orders}
    processed: dict[str, int] = {}
    for r in refunds:
        if r.status == "processed" and r.order_id in live_ids: processed[r.order_id] = processed.get(r.order_id, 0) + r.amount

    # ---- revenue + commissions ----
    gross = sum(o.amount for o in orders); fees = sum(o.fee for o in orders); refunded = sum(processed.values())
    # Platform plans (subscriptions without a creator) are platform revenue in full; creator-linked orders earn the platform its fee.
    platform_plans = sum(o.amount - processed.get(o.id, 0) for o in orders if o.kind == "subscription" and not o.creator_id)
    by_kind: dict[str, dict] = {}
    for o in orders:
        k = by_kind.setdefault(KINDS.get(o.kind, o.kind), {"gross": 0, "fees": 0, "orders": 0, "refunded": 0})
        k["gross"] += o.amount; k["fees"] += o.fee; k["orders"] += 1; k["refunded"] += processed.get(o.id, 0)
    by_provider: dict[str, dict] = {}
    for o in orders:
        p = by_provider.setdefault(o.provider, {"gross": 0, "orders": 0}); p["gross"] += o.amount; p["orders"] += 1
    now = M.now_ms(); month_keys = []
    d = dt.datetime.fromtimestamp(now / 1000, dt.timezone.utc).replace(day=1)
    for _ in range(months):
        month_keys.insert(0, d.strftime("%Y-%m")); d = (d - dt.timedelta(days=1)).replace(day=1)
    by_month = {m: {"month": m, "gross": 0, "fees": 0, "refunded": 0, "orders": 0} for m in month_keys}
    for o in orders:
        m = by_month.get(_month(o.paid_at or o.at))
        if m: m["gross"] += o.amount; m["fees"] += o.fee; m["orders"] += 1; m["refunded"] += processed.get(o.id, 0)

    # ---- refunds ----
    def rsum(st): return sum(r.amount for r in refunds if r.status == st)
    refund_block = {"requested": {"count": sum(1 for r in refunds if r.status == "requested"), "amount": rsum("requested")},
                    "processed": {"count": sum(1 for r in refunds if r.status == "processed"), "amount": rsum("processed")},
                    "failed": {"count": sum(1 for r in refunds if r.status == "failed"), "amount": rsum("failed")},
                    "rate": round(refunded / gross, 4) if gross else 0.0}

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
    earned: dict[str, int] = {}
    for o in orders:
        if not o.creator_id: continue
        share = o.amount - o.fee
        if (rf := processed.get(o.id)): share -= round(rf * share / o.amount) if o.amount else 0  # refunds come out of the creator's share pro rata
        earned[o.creator_id] = earned.get(o.creator_id, 0) + max(0, share)
    paid: dict[str, int] = {}; pending: dict[str, int] = {}
    for p in db.scalars(select(M.Payout).where(M.Payout.status != "rejected")):
        tgt = pending if p.status == "pending_review" else paid
        tgt[p.creator_id] = tgt.get(p.creator_id, 0) + round(p.amount * 100)
    ids = set(earned) | set(paid) | set(pending)
    users = {u.id: u for u in db.scalars(select(M.User).where(M.User.id.in_(ids)))} if ids else {}
    rows = []
    for cid in ids:
        e, pd, pn = earned.get(cid, 0), paid.get(cid, 0), pending.get(cid, 0)
        u = users.get(cid)
        rows.append({"creatorId": cid, "handle": u.handle if u else cid, "name": u.name if u else "", "earned": e, "paidOut": pd, "pendingPayout": pn,
                     "owed": e - pd - pn, "overpaid": e - pd - pn < 0})
    rows.sort(key=lambda x: -x["owed"])
    liabilities = {"creators": len(rows), "earned": sum(r["earned"] for r in rows), "paidOut": sum(r["paidOut"] for r in rows),
                   "pendingPayouts": sum(r["pendingPayout"] for r in rows), "owed": sum(max(0, r["owed"]) for r in rows),
                   "overpaidCreators": sum(1 for r in rows if r["overpaid"]), "top": rows[:top]}

    return {"currency": "INR", "unit": "paise", "generatedAt": now,
            "revenue": {"gross": gross, "net": gross - refunded, "platform": fees + platform_plans, "paidOrders": len(orders),
                        "byKind": by_kind, "byProvider": by_provider, "byMonth": list(by_month.values())},
            "commissions": {"fees": fees, "effectiveRate": round(fees / gross, 4) if gross else 0.0,
                            "byKind": {k: {"fees": v["fees"], "rate": round(v["fees"] / v["gross"], 4) if v["gross"] else 0.0} for k, v in by_kind.items()}},
            "refunds": refund_block, "settlements": settlements, "liabilities": liabilities,
            "notes": ["Live-mode, non-demo orders only; test-mode payments are excluded.",
                      "Creator share = order amount − platform fee, reduced pro rata by processed refunds. Payouts in review count as pending, approved ones as paid out.",
                      "Settlement figures come from the latest comparison run in Reconcile — run one after each provider settlement."]}
