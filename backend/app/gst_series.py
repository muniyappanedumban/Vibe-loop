"""R82 (owner, 2 Dec): GST invoice and credit-note numbers, one consecutive series per financial year (Indian FY, 1 Apr IST).
OFF until the owner turns it on (after the CA confirms the format). While OFF nothing is numbered and receipts say
"Receipt with tax details" (routes_my_orders). Once ON:
- a number is taken in the SAME transaction that books the tax snapshot (gst.snapshot / gst.credit_note), so a rolled-back sale never
  burns a number and the series has no gaps; the counter row is locked (FOR UPDATE) so two sales never share a number;
- format "<prefix>/<FY>/<n>", e.g. VL/26-27/00001, at most 16 characters (GST rule 46); credit notes use their own prefix and series;
- test-mode money is never numbered;
- the prefix can't change once a number has been issued in the current FY (the series must stay one series).
KV: ("money","gstSeries") settings · ("gstseq","<inv|cn>:<FY>") counters · ("gstno","<snapshot ref>") the number given.
  GET /admin/finance/gst-series   (finance)       settings, this FY's next numbers, a preview
  PUT /admin/finance/gst-series   (owner only)    {enabled, invoicePrefix, creditPrefix, digits, caReference, reason}"""
import datetime as dt, re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["gst-series"])
DEFAULTS = {"enabled": False, "invoicePrefix": "VL", "creditPrefix": "VLCN", "debitPrefix": "VLDN", "digits": 5, "caReference": ""}
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
MAX_LEN = 16


def settings(db: Session) -> dict:
    r = db.get(M.KV, ("money", "gstSeries")); return {**DEFAULTS, **((r.value if r else None) or {})}


def fy(ms: int) -> str:
    d = dt.datetime.fromtimestamp(ms / 1000, IST); y = d.year if d.month >= 4 else d.year - 1
    return f"{str(y)[2:]}-{str(y + 1)[2:]}"


def fmt(prefix: str, fy_: str, n: int, digits: int) -> str: return f"{prefix}/{fy_}/{n:0{digits}d}"


def _insert_ignore(db: Session, ns: str, key: str, value: dict):
    if db.bind.dialect.name == "postgresql":
        db.execute(pg_insert(M.KV).values(ns=ns, key=key, value=value).on_conflict_do_nothing())
    elif not db.get(M.KV, (ns, key)): db.add(M.KV(ns=ns, key=key, value=value)); db.flush()


def number_for(db: Session, ref: str) -> str | None:
    r = db.get(M.KV, ("gstno", ref)); return (r.value or {}).get("no") if r else None


def assign(db: Session, ref: str, kind: str, at: int, test_mode: bool) -> str | None:
    """kind "inv" | "cn". Called right after the snapshot row is flushed, inside the booking transaction."""
    s = settings(db)
    if not s["enabled"] or test_mode: return None
    if len(ref) > 80: raise ValueError("tax snapshot ref longer than the number key")   # refs are "sale:"/"refund:" + ids today
    if (have := number_for(db, ref)): return have
    f = fy(at); key = f"{kind}:{f}"
    _insert_ignore(db, "gstseq", key, {"n": 0})
    row = db.get(M.KV, ("gstseq", key), with_for_update=True, populate_existing=True)
    n = int((row.value or {}).get("n", 0)) + 1
    prefix = s[{"inv": "invoicePrefix", "cn": "creditPrefix", "dn": "debitPrefix"}[kind]]
    no = fmt(prefix, f, n, int(s["digits"]))
    row.value = {"n": n, "prefix": prefix}
    db.add(M.KV(ns="gstno", key=ref[:80], value={"no": no, "kind": kind, "fy": f, "n": n, "at": at})); db.flush()
    return no


# ---------------------------------------------------------------- admin
@router.get("/admin/finance/gst-series")
def get_series(a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    s = settings(db); f = fy(M.now_ms()); out = {}
    for k, p in (("inv", s["invoicePrefix"]), ("cn", s["creditPrefix"]), ("dn", s["debitPrefix"])):
        r = db.get(M.KV, ("gstseq", f"{k}:{f}")); n = int(((r.value if r else None) or {}).get("n", 0))
        out[k] = {"issued": n, "next": fmt(p, f, n + 1, int(s["digits"]))}
    return {**s, "fy": f, "series": out, "maxLength": MAX_LEN}


class SeriesIn(BaseModel):
    enabled: bool
    invoicePrefix: str = Field(pattern=r"^[A-Z0-9]{1,6}$")
    creditPrefix: str = Field(pattern=r"^[A-Z0-9]{1,6}$")
    debitPrefix: str = Field(default="VLDN", pattern=r"^[A-Z0-9]{1,6}$")
    digits: int = Field(ge=3, le=6)
    caReference: str = Field("", max_length=200)
    reason: str = Field(min_length=5, max_length=300)


from .routes_roles import owner_only


@router.put("/admin/finance/gst-series")
def put_series(b: SeriesIn, u: M.User = Depends(owner_only), db: Session = Depends(get_db)):
    if u.role != "owner": raise HTTPException(403, "Only the owner can set the GST number series")
    if len({b.invoicePrefix, b.creditPrefix, b.debitPrefix}) < 3: raise HTTPException(400, "Invoices, credit notes and debit notes need different prefixes")
    f = fy(M.now_ms())
    for p in (b.invoicePrefix, b.creditPrefix, b.debitPrefix):
        if len(fmt(p, f, 10 ** b.digits - 1, b.digits)) > MAX_LEN: raise HTTPException(400, f"{p}: the number would be longer than {MAX_LEN} characters")
    if b.enabled and len(b.caReference.strip()) < 5: raise HTTPException(400, "Record the CA's confirmation (who, date) before turning numbering on")
    old = settings(db)
    for k, p in (("inv", "invoicePrefix"), ("cn", "creditPrefix"), ("dn", "debitPrefix")):
        r = db.get(M.KV, ("gstseq", f"{k}:{f}"))
        if r and int((r.value or {}).get("n", 0)) > 0 and (getattr(b, p) != old[p] or b.digits != old["digits"]):
            raise HTTPException(409, "Numbers were already issued this financial year; the prefix and length stay until next 1 April")
    v = {k: getattr(b, k) for k in ("enabled", "invoicePrefix", "creditPrefix", "debitPrefix", "digits")} | {"caReference": b.caReference.strip(), "by": u.handle, "at": M.now_ms()}
    db.merge(M.KV(ns="money", key="gstSeries", value=v))
    audit(db, u.handle, "gst.series", f"enabled={b.enabled} {b.invoicePrefix}/{b.creditPrefix} digits={b.digits} ({b.reason.strip()[:120]})"); db.commit()
    return get_series(u, db)
