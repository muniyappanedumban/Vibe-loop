"""LS-7 settlement auto-fetch (gateway → bank) for Razorpay and Cashfree.

Once a day (recon loop) or on demand (POST /admin/finance/settlements/sync) we ask each configured gateway for
settlements in the window and book each new one through journal.on_settlement: gross out of gateway_clearing, fees
to gateway_fees, GST on fees to gst_input_credit, the rest to bank. Idempotent by the provider's settlement id.
A settlement larger than what is waiting in clearing isn't booked: it waits in KV `settle_wait` with the reason, stands on the
list below and in the daily check, and is booked by itself once the missing payment is in.

  GET /admin/finance/settlements/each?month=   each payout of a payment company to our bank, its UTR, the fees, and what is not in the books yet

Staging (SANDBOX_MONEY on, never in prod): there are no real settlements, so a sandbox stub settles the sandbox
(test-mode) money waiting in clearing, T+1, with a demo 2% charge + 18% GST, booked as test-mode entries that the
real finance views exclude."""
import datetime as dt, logging
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import journal as J
from .security import audit
from .perms import perm

router = APIRouter()
FIN = perm("finance")
DAY = 86_400_000
log = logging.getLogger("vibeloop.settlements")
SANDBOX_FEE_BPS, GST_BPS = 200, 1800


WAIT, NOTE = "settle_wait", "settlement"      # KV, key "<company>:<its number>"

def note(db: Session, provider: str, reference: str, utr: str | None, at: int | None) -> None:
    """What the journal has no place for: the UTR (finance finds the line in the bank statement by it) and when the company paid out."""
    db.merge(M.KV(ns=NOTE, key=f"{provider}:{reference}"[:80], value={"utr": (utr or "")[:40], "paidAt": at}))
    if (w := db.get(M.KV, (WAIT, f"{provider}:{reference}"[:80]))): db.delete(w)

def _clearing(db: Session, test_mode: bool) -> int:
    q = select(func.coalesce(func.sum(J.JournalLine.amount), 0)).join(J.JournalEntry, J.JournalEntry.id == J.JournalLine.entry_id).where(
        J.JournalLine.account == "gateway_clearing", J.JournalEntry.test_mode == test_mode)
    return int(db.scalar(q) or 0)

def sandbox_stub(db: Session, now: int) -> list[dict]:
    """Settle yesterday's sandbox collections (T+1) with demo fees."""
    from . import sandbox
    if not sandbox.enabled(): return []
    gross = _clearing(db, True)
    if gross <= 0: return []
    day = dt.datetime.fromtimestamp((now - DAY) / 1000, dt.timezone.utc).strftime("%Y%m%d")
    fees = gross * SANDBOX_FEE_BPS // 10000; tax = fees * GST_BPS // 10000
    return [{"provider": "sandbox", "reference": sandbox.ref("SETL", day), "gross": gross, "fees": fees, "feeTax": tax, "utr": None, "test": True}]

def fetch(db: Session, since: int, until: int) -> tuple[list[dict], list[dict]]:
    from .routes_integrations import get_config
    from .providers import razorpay, cashfree
    rows, errors = [], []
    cfgs = {n: get_config(db, n) for n in ("razorpay", "cashfree")}; db.commit()      # nothing is held while the gateways are asked. This also saves routes_recon's "done today": a sync that broke off is caught up tomorrow (3 days are read)
    for name, mod in (("razorpay", razorpay), ("cashfree", cashfree)):
        cfg = cfgs[name]
        if not cfg: continue
        try: rows += [{"provider": name, "test": False, **s} for s in mod.settlements(cfg, since=since, until=until)]
        except Exception as e:  # noqa: BLE001  one gateway down mustn't block the other
            log.warning("settlements %s failed (%s)", name, type(e).__name__)
            errors.append({"provider": name, "error": f"Couldn't reach {name}. Try again later."})      # CodeQL stack-trace: no exception text to the client
    return rows, errors

def own_upi_to_bank(db: Session) -> int:
    """Payments to our own UPI ID that were booked before journal.till() stand at a payment company, and no payout ever clears them. Each such entry (and what was given back of it)
    is moved to the bank by one entry of its own; nothing old is changed. Once nothing is left to move it isn't looked for again."""
    if db.get(M.KV, ("money", "tillMoved")): return 0
    from .models_recon import Refund
    E, L = J.JournalEntry, J.JournalLine; n = 0
    own = select(M.Order.id).where(M.Order.provider == "upi_direct")
    old = select(E, func.sum(L.amount)).join(L, L.entry_id == E.id).where(L.account == "gateway_clearing", E.reverses_id.is_(None), E.id.not_in(select(E.reverses_id).where(E.reverses_id.is_not(None))),
              E.ref.in_(own) | E.idem.in_(select("refund:" + Refund.id).where(Refund.order_id.in_(own)))).group_by(E.id).having(func.sum(L.amount) != 0)
    for e, amount in db.execute(old).all():
        n += bool(J.post(db, "to_bank", [("bank", None, int(amount)), ("gateway_clearing", None, -int(amount))], idem=f"till:{e.id}", ref=e.id, memo="paid to our own UPI ID: it was in our bank from the start", currency=e.currency, test_mode=e.test_mode))
    if not n: db.merge(M.KV(ns="money", key="tillMoved", value={"at": M.now_ms()})); db.flush()
    return n

def sync(db: Session, days: int = 3, now: int | None = None, by: str = "system") -> dict:
    own_upi_to_bank(db); now = now or M.now_ms(); old = [(v or {}).get("paidAt") or (v or {}).get("seen") or now for v in db.scalars(select(M.KV.value).where(M.KV.ns == WAIT).limit(200))]
    if old: days = max(days, min(60, (now - min(old)) // DAY + 1))      # one that couldn't be booked is asked for again until its payment is in
    rows, errors = fetch(db, now - days * DAY, now)
    rows += sandbox_stub(db, now)
    booked, dup, skipped = [], 0, []
    for s in rows:
        if db.scalar(select(J.JournalEntry.id).where(J.JournalEntry.idem == f"settle:{s['provider']}:{s['reference']}")): dup += 1; continue
        why = "bad amounts" if s["fees"] + s["feeTax"] >= s["gross"] or s["gross"] <= 0 else "more than is waiting in gateway clearing" if s["gross"] > _clearing(db, s["test"]) else ""
        if why:
            skipped.append({**s, "reason": why}); k = f"{s['provider']}:{s['reference']}"[:80]; was = db.get(M.KV, (WAIT, k))
            db.merge(M.KV(ns=WAIT, key=k, value={**{x: s.get(x) for x in ("provider", "reference", "gross", "fees", "feeTax", "utr", "test")}, "paidAt": s.get("at"), "why": why, "seen": (was.value or {}).get("seen", now) if was else now})); continue
        e = J.on_settlement(db, s["provider"], s["reference"], s["gross"], s["fees"], s["feeTax"], by, test_mode=s["test"])
        if e: booked.append({k: s[k] for k in ("provider", "reference", "gross", "fees", "feeTax", "utr", "test")}); note(db, s["provider"], s["reference"], s.get("utr"), s.get("at") or now)
    db.merge(M.KV(ns="money", key="settleLast", value={"at": now, "by": by, "booked": len(booked), "notBooked": len(skipped), "unreachable": [x["provider"] for x in errors]})); db.flush()
    if skipped: log.warning("settlements skipped: %s", skipped)
    return {"booked": booked, "duplicates": dup, "skipped": skipped, "errors": errors}

def rows(db: Session, start: int, end: int, test: bool = False, most: int = 500) -> list[dict]:
    """The payouts written down in this time, newest first. takenBack: corrected since by a reversing entry."""
    E, L = J.JournalEntry, J.JournalLine
    es = db.scalars(select(E).where(E.kind == "settlement", E.at >= start, E.at < end, *([] if test else [E.test_mode.is_(False)])).order_by(E.at.desc(), E.id).limit(most)).all(); ids = [e.id for e in es]
    sums: dict = {}; back = set(db.scalars(select(E.reverses_id).where(E.reverses_id.in_(ids)))) if ids else set()
    for i, a, n in (db.execute(select(L.entry_id, L.account, func.sum(L.amount)).where(L.entry_id.in_(ids)).group_by(L.entry_id, L.account)) if ids else []): sums.setdefault(i, {})[a] = int(n)
    more = {k.key: k.value or {} for k in db.scalars(select(M.KV).where(M.KV.ns == NOTE, M.KV.key.in_([e.idem.removeprefix("settle:")[:80] for e in es])))} if es else {}
    out = []
    for e in es:
        s, v = sums.get(e.id, {}), more.get(e.idem.removeprefix("settle:")[:80], {}); company, _, ref = e.idem.removeprefix("settle:").partition(":")
        out.append({"id": e.id, "company": company, "reference": ref, "utr": v.get("utr") or "", "paidAt": v.get("paidAt") or e.at, "at": e.at, "amount": -s.get("gateway_clearing", 0), "fees": s.get("gateway_fees", 0), "feeTax": s.get("gst_input_credit", 0),
                    "toBank": s.get("bank", 0), "by": e.by, "test": e.test_mode, "takenBack": e.id in back})
    return out

@router.get("/admin/finance/settlements/each")
def each(month: str = Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$"), includeTest: bool = False, a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    from .routes_finance_dash import month_start, next_month
    xs = rows(db, month_start(month), month_start(next_month(month)), includeTest, 501); real = [x for x in xs if not x["takenBack"]]; last = db.get(M.KV, ("money", "settleLast"))
    wait = [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == WAIT).order_by(M.KV.key).limit(200)) if includeTest or not (r.value or {}).get("test")]
    return {"month": month, "items": xs[:500], "more": len(xs) > 500, "total": {k: sum(x[k] for x in real) for k in ("amount", "fees", "feeTax", "toBank")}, "notBooked": sorted(wait, key=lambda x: x.get("seen") or 0), "last": last.value if last else None}

@router.post("/admin/finance/settlements/sync")
def sync_now(days: int = Query(3, ge=1, le=60), a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    r = sync(db, days, by=a.handle); audit(db, a.handle, "finance.settlements.sync", f"booked={len(r['booked'])} skipped={len(r['skipped'])}"); db.commit()
    return r
