"""Every payment, refund and payout compared with the payment company and the bank (switch payMatch, OFF; booking27 A2). It adds to what is there:
routes_recon.py checks our own books each night and compares a company's file, settlements.py reads payouts, pay_more.py reads the bank's lines.

  with the company   once a day: each live payment and refund of the last days is asked for one by one, whichever of the five companies has it. Only reading. A live
                     company is asked only when the owner allowed it (pay_orders.may_ask). A company's own list of disputes isn't asked: those come by its signed messages.
  late payouts       payments whose payout day is over by our books, each by its number.
  with the bank      the bank's lines that nobody can explain stay in the list of problems until a later file explains them, also money that went out. Of the bank's text only the
                     reference is kept, never a name.
Every problem goes into the one list there is (recon_exceptions.py). Nothing here moves money or marks anything paid.

  GET  /admin/money/match          what was compared, when, and how much differs
  POST /admin/money/match/run      compare with the payment companies soon (the money clock does it)"""
import datetime as dt, logging, re, time
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, aliased
from . import models as M, models_recon as R
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import audit

SWITCH = "payMatch"; BASE["features"].setdefault(SWITCH, False); META.setdefault(SWITCH, ("money", "vibeloop5", "money", []))
router = APIRouter(tags=["finance"]); FIN, READ = perm("finance"), perm("finance.read"); log = logging.getLogger("vibeloop.match")
DAY, DAYS, MOST, SECONDS = 86_400_000, 7, 400, 600
NAMES = {"company": "Payments and refunds with the payment companies", "bank": "Our books with the bank", "settlement": "A payment company's file", "ledger": "Our own books", "scheduled": "Our own books, each night"}

def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "payMatch") is True

def _issue(kind: str, sev: str, oid: str | None, detail: str, **more) -> dict: return {"kind": kind, "severity": sev, "orderId": oid, "detail": detail, **more}


# ---------------------------------------------------------------- with the payment companies
def _payment(o: dict, ans: dict) -> dict | None:
    st, came = ans["state"], o["status"] in ("paid", "refunded", "chargeback")
    if st == "mismatch": return _issue("company_other_amount", "error", o["id"], f"{o['provider']}: {ans['why']}")
    if st == "paid" and not came: return _issue("company_says_paid", "error", o["id"], f"{o['provider']} has this payment, here it is {o['status']}. Use Recheck")
    if came and st in ("open", "dead", "absent"): return _issue("company_not_paid", "error", o["id"], f"Paid here, but {o['provider']} doesn't show it as paid")
    return None

def company(db: Session, now: int | None = None, by: str = "scheduler") -> dict:
    """No lock and no transaction is held while a company is asked. Refunds first, then the newest payments; what the time didn't allow is said, never left out in silence. Commits."""
    from .pay_orders import ask, may_ask
    from .providers.adapters import ADAPTERS
    from .providers.common import ProviderError
    from .routes_recon import _look_up
    now = now or M.now_ms(); a = now - DAYS * DAY; O, F = M.Order, R.Refund; end = time.monotonic() + SECONDS; issues: list = []; n = {"payments": 0, "refunds": 0, "noAnswer": 0, "notAllowed": 0, "left": 0}
    mine = [O.provider.in_(list(ADAPTERS)), O.provider_ref.is_not(None), ~O.provider_ref.like("sbx\\_%"), O.test_mode.is_(False), ~O.note.startswith("demo")]
    back = db.execute(select(F.id, F.status).join(O, O.id == F.order_id).where(F.at >= a, F.at < now - 3_600_000, F.status.in_(("processed", "failed")), F.provider_ref.is_not(None), *mine).order_by(F.at.desc()).limit(MOST)).all()
    paid = db.scalars(select(O.id).where(or_(O.paid_at >= a, O.at >= a), O.at < now - 3_600_000, O.status.in_(("paid", "refunded", "chargeback", "failed", "expired", "voided", "cancelled")), *mine).order_by(O.at.desc()).limit(MOST + 1)).all()
    n["left"] = max(0, len(paid) - MOST); todo = [("r", *x) for x in back] + [("p", i, "") for i in paid[:MOST]]; db.commit()
    for k, (what, i, was) in enumerate(todo):
        if time.monotonic() > end: n["left"] += len(todo) - k; break
        try:
            r = db.get(F, i, populate_existing=True) if what == "r" else None; o = db.get(O, r.order_id if r else i, populate_existing=True)
            if not may_ask(db, o): n["notAllowed"] += 1; db.rollback(); continue
            if r:
                oid, prov = o.id, o.provider; n["refunds"] += 1
                try: x = _look_up(db, r)
                except ProviderError as e:
                    if "refund is" in str(e): issues.append(_issue("refund_other_amount", "error", oid, f"Refund {i}: {e}", ref=i))
                    else: n["noAnswer"] += 1
                    continue
                if was == "processed" and not x: issues.append(_issue("refund_not_there", "error", oid, f"Refund {i} is finished here, but {prov} doesn't list it", ref=i))
                elif x and x["status"] != "processing" and x["status"] != was: issues.append(_issue("refund_differs", "error", oid, f"Refund {i} is {was} here and {x['status']} at {prov}", ref=i))
            else:
                v = {"id": o.id, "status": o.status, "provider": o.provider}; n["payments"] += 1; ans = ask(db, o, free=True); db.rollback()
                if ans["state"] == "down": n["noAnswer"] += 1
                elif x := _payment(v, ans): issues.append(x)
        except Exception: log.exception("compare %s failed", i); db.rollback(); n["noAnswer"] += 1
    db.rollback(); issues += [*late(db), *no_file(db, now)]; run = R.ReconRun(by=by, kind="company", summary={**n, "days": DAYS, "issues": len(issues), "errors": sum(x["severity"] == "error" for x in issues)}, issues=issues[:2000]); db.add(run); db.commit()
    return {"id": run.id, "summary": run.summary, "issues": len(issues)}

def late(db: Session, most: int = 200) -> list[dict]:
    """A company pays out the oldest first, so what is late by our books are the newest payments whose day is over. Says nothing while the payout days of a company in use aren't set."""
    from zoneinfo import ZoneInfo
    from .money_limits import get
    from .pay_more import GATEWAYS, bank_day, coming
    left = coming(db)["late"] or 0; out: list = []
    if left < 100: return []
    zone = ZoneInfo("Asia/Kolkata"); today = dt.datetime.now(zone).date(); days = {g: get(db, f"settleDays_{g}") for g in GATEWAYS}
    for o in db.scalars(select(M.Order).where(M.Order.provider.in_([g for g in GATEWAYS if days[g]]), M.Order.test_mode.is_(False), M.Order.status == "paid", M.Order.paid_at >= M.now_ms() - 60 * DAY).order_by(M.Order.paid_at.desc()).limit(5000)):
        due = bank_day(dt.datetime.fromtimestamp(o.paid_at / 1000, zone).date(), days[o.provider])
        if due >= today: continue
        if left <= 0 or len(out) >= most: break
        out.append(_issue("settlement_late", "warn", o.id, f"{o.provider} should have paid this out by {due.isoformat()}, by our reckoning")); left -= o.amount
    return out

def no_file(db: Session, now: int) -> list[dict]:
    """One line while money moved at the bank by our books on a whole day that no bank file covers yet. The file is one a day, so a day is late once the next one is over too."""
    from zoneinfo import ZoneInfo
    from .journal import JournalEntry as E, JournalLine as L
    zone = ZoneInfo("Asia/Kolkata"); day = lambda ms: dt.datetime.fromtimestamp(ms / 1000, zone).date()      # noqa: E731
    till = max((str((x or {}).get("to") or "") for x in db.scalars(select(R.ReconRun.summary).where(R.ReconRun.kind == "bank").order_by(R.ReconRun.at.desc()).limit(200))), default="")
    end = int(dt.datetime.combine(day(now) - dt.timedelta(days=1), dt.time(), zone).timestamp() * 1000); a = int(dt.datetime.combine(dt.date.fromisoformat(till) + dt.timedelta(days=1), dt.time(), zone).timestamp() * 1000) if till else 0
    first = db.scalar(select(func.min(E.at)).join(L, L.entry_id == E.id).where(L.account == "bank", E.test_mode.is_(False), E.at >= a, E.at < end)) if a < end else None
    return [_issue("bank_no_file", "warn", None, f"Money moved at the bank since {day(first).isoformat()} by our books, and no bank file covers it yet. Load the bank's file in Compare with the bank", ref="bankfile")] if first else []

def daily(db: Session) -> dict | None:
    """From the money clock (routes_recon.recon_loop: one process leads it). Once a day, or within ten minutes after staff asked. Only while the switch is on."""
    if not on(db): return None
    last = db.scalar(select(func.max(R.ReconRun.at)).where(R.ReconRun.kind == "company")) or 0; asked = db.get(M.KV, ("money", "matchAsk")); by = None
    if asked: by = (asked.value or {}).get("by"); db.delete(asked); db.commit()
    return company(db, by=by or "scheduler") if by or M.now_ms() - last >= 22 * 3_600_000 else None


# ---------------------------------------------------------------- with the bank
def went_out(db: Session, s: int, e: int) -> list[dict]:
    """Every transfer out of our bank in the books. The jobs of one delivery person that went out together are one transfer."""
    from .journal import JournalEntry as E, JournalLine as L
    P = aliased(E); out: dict = {}
    for x, n in db.execute(select(E, func.sum(L.amount)).join(L, L.entry_id == E.id).where(L.account == "bank", E.test_mode.is_(False), E.at >= s, E.at < e, E.reverses_id.is_(None), E.id.not_in(select(P.reverses_id).where(P.reverses_id.is_not(None)))).group_by(E.id).having(func.sum(L.amount) < 0).order_by(E.at, E.id)):
        k = ("driver", x.ref, x.memo) if x.kind in ("shop_job_pay", "shop_fix_pay") else x.id; r = out.setdefault(k, {"ref": x.memo if x.kind in ("payout", "shop_payout", "shop_job_pay", "shop_fix_pay", "shop_wallet_out") else x.ref, "amount": 0, "at": x.at, "memo": x.memo, "kind": x.kind, "who": x.ref}); r["amount"] += int(n)
    return list(out.values())

def refs(line: str) -> str:
    """Only what looks like a number of a transfer: a name of a person is never kept."""
    return " ".join(w for w in re.findall(r"[A-Za-z0-9_\-]{6,40}", line or "") if sum(c.isdigit() for c in w) >= 4)[:80]

OUT_WORDS = {"payout": "to a creator", "shop_payout": "to a store", "shop_job_pay": "to a delivery person", "shop_fix_pay": "to a delivery person", "shop_wallet_out": "from a wallet", "refund": "back to a customer", "tax_paid": "tax"}
def keep_bank(db: Session, by: str, lo: str, hi: str, agree: int, wait: list[dict], left: list[dict]) -> dict:
    """The answer of one bank check as a run, so its problems stand in the list. A book entry and a line with one reference and two amounts are one problem, not two."""
    issues, used = [], set(); rs = lambda n: f"₹{abs(n) / 100:,.2f}"      # noqa: E731
    for x in wait:
        hit = next((i for i, l in enumerate(left) if i not in used and x["ref"] and len(x["ref"]) >= 6 and (l["amount"] < 0) == (x["amount"] < 0) and x["ref"].lower() in l["text"].lower()), None); way = f"out, {OUT_WORDS.get(x.get('kind'), 'other')}" if x["amount"] < 0 else "in"
        if hit is not None: used.add(hit); issues.append(_issue("bank_other_amount", "error", None, f"{x['ref']}: {rs(x['amount'])} in the books, {rs(left[hit]['amount'])} at the bank ({way})", ref=x["ref"][:60], day=x["day"]))
        else: issues.append(_issue("bank_missing", "error" if x["amount"] < 0 else "warn", None, f"{rs(x['amount'])} {way} on {x['day']}, {x['ref'] or x['memo']}: in our books, not at the bank", ref=f"{x['day']}:{x['amount']}:{x['ref']}"[:60], day=x["day"]))
    seen: dict = {}
    for i, l in enumerate(left):
        if i in used: continue
        r = refs(l["text"]); k = f"{l['day']}:{l['amount']}:{r}"[:52]; seen[k] = seen.get(k, 0) + 1; issues.append(_issue("bank_unknown", "error" if l["amount"] < 0 else "warn", None, f"{rs(l['amount'])} {'out' if l['amount'] < 0 else 'in'} on {l['day']}{', ' + r if r else ''}: at the bank, not in our books", ref=k + (f":{seen[k]}" if seen[k] > 1 else ""), day=l["day"]))
    run = R.ReconRun(by=by, kind="bank", summary={"from": lo, "to": hi, "agree": agree, "issues": len(issues), "errors": sum(x["severity"] == "error" for x in issues)}, issues=issues[:2000]); db.add(run); db.flush(); return {"id": run.id, "issues": len(issues)}

def runs_that_count(db: Session) -> list[tuple[R.ReconRun, list]]:
    """For the list of problems: the newest comparison with the companies, the newest file of each company, and of the bank every line of 120 days that no later file covered."""
    out = []; r = db.scalar(select(R.ReconRun).where(R.ReconRun.kind == "company").order_by(R.ReconRun.at.desc()).limit(1))
    if r: out.append((r, r.issues or []))
    done: set = set(); spans: list = []
    for r in db.scalars(select(R.ReconRun).where(R.ReconRun.kind.in_(("bank", "settlement")), R.ReconRun.at >= M.now_ms() - 120 * DAY).order_by(R.ReconRun.at.desc()).limit(400)):
        s = r.summary or {}
        if r.kind == "settlement":
            if s.get("provider") not in done: done.add(s.get("provider")); out.append((r, r.issues or []))
        else: out.append((r, [i for i in r.issues or [] if not any(a <= i.get("day", "") <= z for a, z in spans)])); spans.append((s.get("from", ""), s.get("to", "")))
    return out


@router.get("/admin/money/match")
def state(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not found")
    out = []
    for k in ("company", "bank", "settlement", "scheduled"):
        r = db.scalar(select(R.ReconRun).where(R.ReconRun.kind == k).order_by(R.ReconRun.at.desc()).limit(1)); s = (r.summary or {}) if r else {}
        out.append({"kind": k, "name": NAMES[k], "at": r.at if r else None, "by": r.by if r else None, "problems": s.get("issues") if r else None, "checked": {x: s[x] for x in ("payments", "refunds", "noAnswer", "notAllowed", "left", "agree", "matched", "provider") if x in s}})
    return {"rows": out, "days": DAYS, "asked": db.get(M.KV, ("money", "matchAsk")) is not None}

@router.post("/admin/money/match/run")
def run_now(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Asking the companies takes minutes, so the money clock does it, never this request."""
    if not on(db): raise HTTPException(404, "Not found")
    db.merge(M.KV(ns="money", key="matchAsk", value={"by": a.handle, "at": M.now_ms()})); audit(db, a.handle, "recon.company", "asked for now"); db.commit(); return {"asked": True}
