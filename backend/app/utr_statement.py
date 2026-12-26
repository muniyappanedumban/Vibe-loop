"""Direct UPI: paid only on the bank's statement (owner 22 Dec payment spec item 3/4, vl5). Extends pay_direct (company UPI ID, the payer's UTR).
Switches, all OFF, staff only (no person):
  utrStatementMatch  finance uploads the bank statement (CSV text or rows); every credit whose UTR and amount match a waiting
                     direct-UPI order pays that order through routes_money.mark_paid, the one door to "paid".
  utrStatementOnly   the staff "paid" button on a UTR check is refused unless the bank statement already showed that UTR and amount.
                     A screenshot or a typed reference alone never pays an order.
Each import reports: matched (paid), already paid, amount different (alert, not paid), UTR seen twice in the file or used before
(alert, not paid), a UTR that staff turned down before and the bank shows after all (alert, a person looks again), and credits with no waiting order. What is kept: per UTR, the amount, the day and who imported it (KV "utr_stmt"),
so the same credit can never pay two orders; no account numbers, names or balances from the statement.
  POST /admin/money/utr-statement {csv?: text, rows?: [{utr, amount (paise), date?}]}     finance write
  GET  /admin/money/utr-statement/alerts                                                  finance read"""
import csv, io, re
from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .security import audit

for _k in ("utrStatementMatch", "utrStatementOnly"): BASE["features"].setdefault(_k, False); META.setdefault(_k, ("money", "vibeloop5", "money", ["payDirectUpi"]))
router = APIRouter(tags=["money"])
NS, ALERTS = "utr_stmt", "utr_alerts"; UTR = re.compile(r"(?<!\d)(\d{12})(?!\d)")


def on(db: Session, k: str) -> bool:
    from .realtime import feature
    return feature(db, None, k) is True

def seen(db: Session, utr: str, amount: int | None) -> bool:
    """For pay_direct.check: did a statement already show this UTR with this amount?"""
    r = db.get(M.KV, (NS, utr)); v = r.value if r else None
    return bool(v) and (amount is None or int(v.get("amount", -1)) == int(amount))

def in_bank(db: Session, checks: list[dict]) -> dict[str, str]:
    """{order: the payer's UTR a statement has shown with the right amount}, for the list staff work through."""
    from .pay_direct import sent
    seen_ = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_({n for c in checks for n in sent(c)} or {""})))}
    return {c["orderId"]: n for c in checks for n in reversed(sent(c)) if n in seen_ and int(seen_[n].get("amount", -1)) == int(c.get("amount") or 0) and seen_[n].get("order") in (None, c["orderId"])}

def _paise(s) -> int | None:
    t = re.sub(r"[₹,\s]|INR|Rs\.?", "", str(s or ""), flags=re.I)
    try: return round(float(t) * 100) if t else None
    except ValueError: return None

def parse_csv(text: str) -> list[dict]:
    """Any bank's CSV: the row's 12-digit number in the narration is the UTR; the credit column (else amount) is the money."""
    rd = csv.DictReader(io.StringIO(text)); out = []
    for row in rd:
        low = {str(k or "").strip().lower(): v for k, v in row.items()}
        m = UTR.search(" ".join(str(v or "") for k, v in low.items() if any(w in k for w in ("narration", "description", "remark", "particular", "utr", "ref"))))
        amt = next((_paise(v) for k, v in low.items() if "credit" in k or k in ("cr", "deposit")), None) or next((_paise(v) for k, v in low.items() if k == "amount"), None)
        if m and amt and amt > 0: out.append({"utr": m.group(1), "amount": amt, "date": next((str(v)[:20] for k, v in low.items() if "date" in k), "")})
    return out

def _alerts(db: Session, new: list[dict]) -> None:
    if not new: return
    r = kv_lock(db, ALERTS, "v", {"items": []}); r.value = {"items": (list((r.value or {}).get("items", [])) + new)[-500:]}


@router.post("/admin/money/utr-statement")
def import_statement(b: dict = Body(...), a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    from .pay_direct import NS as CHECKS, PROVIDER, sent
    from .routes_money import mark_paid
    if not on(db, "utrStatementMatch"): raise HTTPException(404, "Not found")
    rows = parse_csv(b["csv"]) if isinstance(b.get("csv"), str) else [{"utr": str(x.get("utr", "")), "amount": int(x.get("amount") or 0), "date": str(x.get("date", ""))[:20]} for x in (b.get("rows") or []) if isinstance(x, dict)]
    import hashlib
    digest = hashlib.sha256((b.get("csv") if isinstance(b.get("csv"), str) else repr(b.get("rows"))).encode()).hexdigest()
    files = kv_lock(db, "utr_files", "v", {"items": []}); past = list((files.value or {}).get("items", []))
    if any(f["hash"] == digest for f in past): raise HTTPException(409, {"code": "same_file", "message": "This statement file was imported before"})
    rows = [x for x in rows if re.fullmatch(r"\d{12}", x["utr"]) and x["amount"] > 0][:5000]
    if not rows: raise HTTPException(422, "No credits with a 12-digit UTR were found")
    open_ = db.scalars(select(M.KV).where(M.KV.ns == CHECKS, M.KV.value["state"].as_string().in_(("waiting", "refused")))).all()
    waiting = {r.value.get("utr"): r for r in open_ if r.value["state"] == "waiting"}
    once = {n: r for r in open_ for n in sent(r.value) if n not in waiting}      # a person turned this number down before: the file alone never overrules them, they are told and look again
    used = set(db.scalars(select(M.KV.value["utr"].as_string()).where(M.KV.ns == CHECKS, M.KV.value["state"].as_string() == "paid", M.KV.value["utr"].as_string().in_([x["utr"] for x in rows]))))      # paid by a person's look since: one credit never pays two orders
    count: dict[str, int] = {}; new: list[dict] = []
    def _alert(_db, kind, utr, detail, by): new.append({"kind": kind, "utr": utr, "detail": detail[:200], "by": by, "at": M.now_ms()})
    for x in rows: count[x["utr"]] = count.get(x["utr"], 0) + 1
    out = {"rows": len(rows), "matched": [], "alreadyPaid": 0, "amountDifferent": 0, "duplicates": 0, "noOrder": 0, "foundLater": 0}
    for x in rows:
        u, amt = x["utr"], x["amount"]; before = db.get(M.KV, (NS, u))
        if count[u] > 1: out["duplicates"] += 1; _alert(db, "twice_in_file", u, f"{count[u]} credits with one UTR", a.handle); continue
        if u in used or (before and (before.value or {}).get("order")): out["alreadyPaid"] += 1; continue
        r = waiting.get(u)
        if not r and u in once and int(once[u].value.get("amount") or 0) == amt: out["foundLater"] += 1; _alert(db, "found_later", u, f"order {once[u].key}: this UTR was turned down before, and now the bank shows it with the right amount. Look at it again under Payments to your UPI ID", a.handle)
        elif not r: out["noOrder"] += 1
        if not r: kv_lock(db, NS, u, {}).value = {"amount": amt, "date": x["date"], "by": a.handle, "at": M.now_ms()}; continue
        v = dict(r.value or {})
        if int(v.get("amount") or 0) != amt: out["amountDifferent"] += 1; _alert(db, "amount_different", u, f"order {r.key}: expected {v.get('amount')}, bank {amt}", a.handle); continue
        o = mark_paid(db, r.key, PROVIDER, amt)
        if o and o.status == "voided":      # it came after the cancel: in the books as owed to the payer, and this credit is used
            v.update(state="paid", by="bank statement", note=f"came after the cancel, matched by {a.handle}", done=M.now_ms()); r.value = v
            kv_lock(db, NS, u, {}).value = {"amount": amt, "date": x["date"], "by": a.handle, "order": r.key, "at": M.now_ms()}
            _alert(db, "not_paid", u, f"order {r.key} was cancelled before its money came: give it back on the Refunds page", a.handle); continue
        if not o or o.status != "paid": _alert(db, "not_paid", u, f"order {r.key} could not be marked paid", a.handle); continue
        v.update(state="paid", by="bank statement", note=f"matched by {a.handle}", done=M.now_ms()); r.value = v
        kv_lock(db, NS, u, {}).value = {"amount": amt, "date": x["date"], "by": a.handle, "order": r.key, "at": M.now_ms()}; out["matched"].append(r.key)
    _alerts(db, new)
    files.value = {"items": [*past, {"hash": digest, "rows": len(rows), "paid": len(out["matched"]), "by": a.handle, "at": M.now_ms()}][-1000:]}      # import history: file hash, never its contents
    audit(db, a.handle, "pay.utr_statement", f"{len(rows)} rows, {len(out['matched'])} paid, {out['amountDifferent']} amount, {out['duplicates']} twice"); db.commit()
    return out

@router.get("/admin/money/utr-statement/alerts")
def alerts(a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    r = db.get(M.KV, (ALERTS, "v")); return {"items": list(reversed((r.value or {}).get("items", [])))[:200] if r else []}


@router.get("/admin/money/utr-statement/files")
def files(a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    r = db.get(M.KV, ("utr_files", "v")); return {"items": list(reversed((r.value or {}).get("items", [])))[:200] if r else []}
