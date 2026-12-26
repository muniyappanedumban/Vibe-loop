"""Journal (double-entry book of record) — finance staff APIs: entries, trial balance, integrity, reversal, backfill."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import journal as J
from .security import audit
from .perms import perm

router = APIRouter()
FIN = perm("finance")
from . import routes_finance_dash as _FD  # noqa: E402  LS-4 finance overview + settlements (mounted here; main.py untouched)
router.include_router(_FD.router)
from . import statements as _ST  # noqa: E402  profit and loss, balance sheet (financeStatements OFF)
router.include_router(_ST.router)


def entry_json(db: Session, e: J.JournalEntry) -> dict:
    lines = db.scalars(select(J.JournalLine).where(J.JournalLine.entry_id == e.id).order_by(J.JournalLine.id)).all()
    return {"id": e.id, "kind": e.kind, "ref": e.ref, "memo": e.memo, "currency": e.currency, "reversesId": e.reverses_id, "testMode": e.test_mode,
            "by": e.by, "at": e.at, "lines": [{"account": l.account, "party": l.party_id, "debit": max(l.amount, 0), "credit": max(-l.amount, 0)} for l in lines]}

@router.get("/admin/journal/accounts")
def accounts(a: M.User = Depends(FIN)):
    return [{"account": k, "type": v, "partyAccount": k in J.PARTY_ACCOUNTS} for k, v in J.ACCOUNTS.items()]

@router.get("/admin/journal")
def list_entries(kind: str | None = None, account: str | None = None, party: str | None = None, ref: str | None = None,
                 before: int | None = None, beforeId: str | None = None, limit: int = Query(50, ge=1, le=200), a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    q = select(J.JournalEntry).order_by(J.JournalEntry.at.desc(), J.JournalEntry.id.desc()).limit(limit + 1)
    if kind: q = q.where(J.JournalEntry.kind == kind)
    if ref: q = q.where(J.JournalEntry.ref == ref)
    if before: q = q.where(or_(J.JournalEntry.at < before, and_(J.JournalEntry.at == before, J.JournalEntry.id < beforeId)) if beforeId else J.JournalEntry.at < before)   # entries of one payment share a moment
    if account or party:
        sub = select(J.JournalLine.entry_id)
        if account: sub = sub.where(J.JournalLine.account == account)
        if party: sub = sub.where(J.JournalLine.party_id == party)
        q = q.where(J.JournalEntry.id.in_(sub))
    rows = db.scalars(q).all()
    return {"items": [entry_json(db, e) for e in rows[:limit]], "next": rows[limit - 1].at if len(rows) > limit else None}

@router.get("/admin/journal/trial-balance")
def trial_balance(includeTest: bool = False, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    return J.trial_balance(db, includeTest)

@router.get("/admin/journal/integrity")
def integrity(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    issues = J.integrity_issues(db)
    return {"ok": not issues, "issues": issues}

class ReverseIn(BaseModel): reason: str = Field(min_length=5, max_length=200)

@router.post("/admin/journal/{eid}/reverse")
def reverse(eid: str, b: ReverseIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Book-level correction only: posts the mirror entry. Sub-ledger statuses are not changed — use the business action
    (refund, payout failed, adjustment) when the money movement itself changes."""
    from . import makerchecker as MC
    from .realtime import feature
    if feature(db, None, "payStrictApprovals") is True and (g := MC.gate(db, a, "policy", "journal.reverse", {"eid": eid, "reason": b.reason, "by": a.handle}, 0, f"Reverse journal entry {eid}: {b.reason}"[:300], always=True)): return g
    try: e = J.reverse(db, eid, a.handle, b.reason)
    except LookupError: raise HTTPException(404, "Entry not found")  # noqa: B904
    except ValueError as x: raise HTTPException(409, str(x))  # noqa: B904
    if e is None: raise HTTPException(409, "Entry was already reversed")
    audit(db, a.handle, "journal.reverse", f"{eid} → {e.id} {b.reason}"); db.commit()
    return entry_json(db, e)

@router.post("/admin/journal/backfill")
def backfill(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Post journal entries for money events recorded before the journal existed (idempotent — safe to re-run)."""
    from . import ledger as L
    n = {"sales": 0, "refunds": 0, "adjustments": 0, "payouts": 0, "adTopups": 0, "adSpend": 0, "adRefunds": 0}
    for o in db.scalars(select(M.Order).where(M.Order.status.in_(("paid", "refunded")))):
        cre = db.scalar(select(L.LedgerEntry).where(L.LedgerEntry.idem == f"order:{o.id}:creator"))
        plat = db.scalar(select(L.LedgerEntry).where(L.LedgerEntry.idem == f"order:{o.id}:platform"))
        if cre: n["sales"] += bool(J.post(db, "sale", [(J.till(o), None, o.amount), ("creator_payable", o.creator_id, -cre.net), ("revenue_commission", None, -(o.amount - cre.net))],
                                           idem=f"sale:{o.id}", ref=o.id, memo="backfill", currency=o.currency, test_mode=o.test_mode))
        elif plat: n["sales"] += bool(J.post(db, "platform_sale", [(J.till(o), None, o.amount), (J.REVENUE_FOR.get(L.ORDER_PRODUCT.get(o.kind, o.kind), "revenue_commission"), None, -o.amount)],
                                              idem=f"sale:{o.id}", ref=o.id, memo="backfill", currency=o.currency, test_mode=o.test_mode))
    for r in db.scalars(select(L.LedgerEntry).where(L.LedgerEntry.kind == "refund", L.LedgerEntry.account == "platform")):
        rid = (r.idem or "").split(":")[1] if r.idem.startswith("refund:") else None
        o = db.get(M.Order, r.order_id) if r.order_id else None
        if not rid or not o: continue
        cpart = db.scalar(select(L.LedgerEntry.net).where(L.LedgerEntry.idem == f"refund:{rid}:creator")) or 0
        amt = -r.gross
        n["refunds"] += bool(J.post(db, "refund", [(J.till(o), None, -amt), (J.REVENUE_FOR.get(L.ORDER_PRODUCT.get(o.kind, o.kind), "revenue_commission"), None, amt + int(cpart))]
                                    + ([("creator_payable", o.creator_id, -int(cpart))] if cpart else []), idem=f"refund:{rid}", ref=rid, memo="backfill", test_mode=o.test_mode))
    for e in db.scalars(select(L.LedgerEntry).where(L.LedgerEntry.kind == "adjustment")):
        n["adjustments"] += bool(J.post(db, "adjustment", [("adjustments_expense", None, e.net), ("creator_payable", e.creator_id, -e.net)], idem=e.idem, ref=e.creator_id or "", memo="backfill"))
    from .payout_tax import held
    for e in db.scalars(select(L.LedgerEntry).where(L.LedgerEntry.kind == "payout", L.LedgerEntry.status == "paid")):
        n["payouts"] += bool(J.post(db, "payout", [("creator_payable", e.creator_id, -e.net), ("bank", None, e.net + (t := held(db, e.payout_id or ""))), ("tds_payable", None, -t)], idem=f"payout:{e.payout_id}", ref=e.payout_id or "", memo="backfill"))
    try:
        from . import models_ads as A
        for w in db.scalars(select(A.AdWalletEntry)):
            if w.kind == "topup": n["adTopups"] += bool(J.post(db, "ad_topup", [(J.till(db.get(M.Order, w.order_id) if w.order_id else None), None, w.amount), ("advertiser_wallet", w.advertiser_id, -w.amount)], idem=f"adtopup:{w.order_id}", ref=w.order_id or "", memo="backfill"))
            elif w.kind == "spend": n["adSpend"] += bool(J.post(db, "ad_spend", [("advertiser_wallet", w.advertiser_id, -w.amount), ("revenue_ads", None, w.amount)], idem=w.idem if w.idem.startswith("lead:") else "adspend:" + ("ev:" + w.idem.split(":", 1)[1] if w.idem.startswith("spend:") else w.idem), ref=w.campaign_id or "", memo="backfill"))
            elif w.kind == "refund": n["adRefunds"] += bool(J.post(db, "ad_refund", [("revenue_ads", None, w.amount), ("advertiser_wallet", w.advertiser_id, -w.amount)], idem=f"adrefund:{w.idem}" if w.idem.startswith("refund:") else w.idem, ref=w.campaign_id or "", memo="backfill"))
    except ImportError:
        pass
    audit(db, a.handle, "journal.backfill", str(n)); db.commit()
    return n


# ---------- R26 income dashboard: every money stream, from the double-entry journal (the books), never from orders ----------
STREAMS = {"revenue_commission": "LoopVib's share of creators' sales, and its own fees and services (joining fee, RAJI plans, shop fees)",
           "revenue_subscription": "LoopVib subscriptions", "revenue_ads": "Ads and leads (campaign and lead spend, net of ad refunds and GST)"}


@router.get("/admin/finance/income")
def income(months: int = Query(12, ge=1, le=36), includeTest: bool = False, a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    """Income per stream and per month (IST), from journal lines on the revenue accounts (credits are income, so the sign is flipped).
    Test-mode entries are left out unless asked for. Viewing is audited (finance data)."""
    import datetime as dt
    from sqlalchemy import select as _sel, func
    IST = dt.timezone(dt.timedelta(hours=5, minutes=30)); now = dt.datetime.now(IST)
    keys = []; y, m = now.year, now.month
    for _ in range(months): keys.append(f"{y:04d}-{m:02d}"); y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    first = keys[-1]; start_ms = int(dt.datetime(int(first[:4]), int(first[5:]), 1, tzinfo=IST).timestamp() * 1000)
    # vibeloop2 M1: only the months shown, summed in SQL (a few rows back, whatever the size of the books)
    month = func.to_char(func.timezone("Asia/Kolkata", func.to_timestamp(J.JournalEntry.at / 1000.0)), "YYYY-MM")
    q = _sel(J.JournalLine.account, J.JournalEntry.kind, month, func.sum(J.JournalLine.amount)) \
        .join(J.JournalEntry, J.JournalEntry.id == J.JournalLine.entry_id) \
        .where(J.JournalLine.account.in_(tuple(STREAMS)), J.JournalEntry.at >= start_ms).group_by(J.JournalLine.account, J.JournalEntry.kind, month)
    if not includeTest: q = q.where(J.JournalEntry.test_mode.is_(False))
    by_month = {k: {"month": k, **{s_: 0 for s_ in STREAMS}, "total": 0} for k in reversed(keys)}
    totals = {s_: 0 for s_ in STREAMS}; by_kind: dict[str, int] = {}
    for acct, kind, k, amt in db.execute(q):
        inc = -int(amt or 0); totals[acct] += inc; by_kind[kind] = by_kind.get(kind, 0) + inc
        if k in by_month: by_month[k][acct] += inc; by_month[k]["total"] += inc
    # audited, but at most once an hour per person and query (vibeloop2): a reload doesn't flood the log
    detail = f"{months} months, {'test entries too' if includeTest else 'real entries only'}"
    last = db.scalar(_sel(M.Audit.at).where(M.Audit.actor == a.handle, M.Audit.action == "finance.income.view", M.Audit.detail == detail).order_by(M.Audit.at.desc()).limit(1))
    if not last or M.now_ms() - last > 3_600_000: audit(db, a.handle, "finance.income.view", detail); db.commit()
    return {"currency": "INR", "unit": "paise", "streams": [{"key": s, "label": STREAMS[s], "total": totals[s]} for s in STREAMS],
            "total": sum(totals.values()), "byEntryKind": by_kind, "byMonth": list(by_month.values()), "includesTest": includeTest, "window": f"last {months} months (IST), from {first}",
            "source": "journal (double-entry books): revenue accounts only; creator payables and advertiser wallets are not income"}


from . import makerchecker as _MC  # noqa: E402
from .config_resolver import BASE as _B  # noqa: E402
from .feature_registry import META as _META  # noqa: E402
_B["features"].setdefault("payStrictApprovals", False); _META.setdefault("payStrictApprovals", ("money", "vibeloop5", "money", []))      # owner spec §14: manual journals by two people

_MC.LOOK["journal.reverse"] = "Journal: is this the entry to reverse, and does the reason say what was wrong?"

@_MC.register("journal.reverse")
def _reverse_approved(db: Session, p: dict, approver: M.User) -> dict:
    e = J.reverse(db, p["eid"], p.get("by") or approver.handle, p["reason"])
    if e is None: raise HTTPException(409, "Entry was already reversed")
    audit(db, approver.handle, "journal.reverse", f"{p['eid']} -> {e.id} {p['reason']} (approved)"); db.commit(); return {"id": e.id}
