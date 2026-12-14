"""LS-7 settlement auto-fetch (gateway → bank) for Razorpay and Cashfree.

Once a day (recon loop) or on demand (POST /admin/finance/settlements/sync) we ask each configured gateway for
settlements in the window and book each new one through journal.on_settlement: gross out of gateway_clearing, fees
to gateway_fees, GST on fees to gst_input_credit, the rest to bank. Idempotent by the provider's settlement id.
A settlement larger than what is waiting in clearing isn't booked — it's reported as a reconciliation issue.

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

def sync(db: Session, days: int = 3, now: int | None = None, by: str = "system") -> dict:
    now = now or M.now_ms()
    rows, errors = fetch(db, now - days * DAY, now)
    rows += sandbox_stub(db, now)
    booked, dup, skipped = [], 0, []
    for s in rows:
        if s["fees"] + s["feeTax"] >= s["gross"] > 0 or s["gross"] <= 0: skipped.append({**s, "reason": "bad amounts"}); continue
        if db.scalar(select(J.JournalEntry.id).where(J.JournalEntry.idem == f"settle:{s['provider']}:{s['reference']}")): dup += 1; continue
        if s["gross"] > _clearing(db, s["test"]): skipped.append({**s, "reason": "more than is waiting in gateway clearing"}); continue
        e = J.on_settlement(db, s["provider"], s["reference"], s["gross"], s["fees"], s["feeTax"], by, test_mode=s["test"])
        if e: booked.append({k: s[k] for k in ("provider", "reference", "gross", "fees", "feeTax", "utr", "test")})
    db.flush()
    if skipped: log.warning("settlements skipped: %s", skipped)
    return {"booked": booked, "duplicates": dup, "skipped": skipped, "errors": errors}

@router.post("/admin/finance/settlements/sync")
def sync_now(days: int = Query(3, ge=1, le=60), a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    r = sync(db, days, by=a.handle); audit(db, a.handle, "finance.settlements.sync", f"booked={len(r['booked'])} skipped={len(r['skipped'])}"); db.commit()
    return r
