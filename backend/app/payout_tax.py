"""Tax held back on creators' payouts (TDS), and the entry in the books for tax that was paid to the government.

features.payoutTax, OFF; it needs features.taxRules too, because the rule is one of finance's tax rules (tax_rules.py, "payout"): saved by two people, with the CA's reference.
No rate stands in this file. Without a rule nothing is held back and a payout goes out in full, as before.
  {bps, noPanBps, fromPaise, whole, section}
     bps, noPanBps   what is held back; noPanBps: of a person whose PAN nobody has checked (left empty: they need a checked PAN first)
     fromPaise       nothing is held back until the payouts of the financial year (April to March) are over this
     whole           once over it: the whole year's payouts, or only what is above
     section         the section the CA named, for the papers
Worked out when the creator asks, under their lock, and shown before they sign; it stays with that payout (KV "payout_tds") whatever the rule says later. Their balance goes down by the whole payout, the transfer is
what is left, and the books owe the tax to the government (journal: tds_payable). A payout that is turned down or comes back takes its tax with it; the next one is worked out anew.

features.taxHanded, OFF, staff only: finance writes down GST or TDS it has paid to the government, so that what is owed goes down in the books. It moves no money.
  GET  /me/payouts/tax?amount=        amount in rupees, as at POST /payouts: what would be held back and what would arrive
  GET  /admin/finance/tax-handed      what the books owe now, and what was written down
  POST /admin/finance/tax-handed      {kind: gst | tds, amount, credit, day, reference, reason}: finance write, a second person when tax settings need one; one challan number counts once"""
import datetime as dt
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import journal as J, models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["finance"])
for _k, _need in (("payoutTax", ["taxRules"]), ("taxHanded", ["finance"])):
    BASE["features"].setdefault(_k, False); META.setdefault(_k, ("money", "vibeloop5", "high", _need))
NS = "payout_tds"; IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
NOTHING = ("rejected", "failed", "cancelled", "reversed")      # no money went out: not part of the year


class PayoutRule(BaseModel):
    bps: int | None = Field(default=None, ge=0, le=3000)
    noPanBps: int | None = Field(default=None, ge=0, le=3000)
    fromPaise: int = Field(default=0, ge=0, le=10**12)
    whole: bool = False
    section: str = Field(default="", max_length=20, pattern=r"^[0-9A-Za-z()\- ]*$")


def rule(db: Session) -> dict | None:
    from . import tax_rules as T
    from .realtime import feature
    if feature(db, None, "payoutTax") is not True or not T.on(db): return None
    r = T.get(db).get("payout") or {}; return r if r.get("bps") is not None else None

def year_of(ms: int) -> tuple[str, int, int]:
    """India's financial year a moment is in: ("2026-27", start, end)."""
    d = dt.datetime.fromtimestamp(ms / 1000, IST); y = d.year - (d.month < 4)
    return f"{y}-{str(y + 1)[2:]}", *(int(dt.datetime(n, 4, 1, tzinfo=IST).timestamp() * 1000) for n in (y, y + 1))

def many(db: Session, ids) -> dict[str, dict]:
    ids = {*ids}; return {} if not ids else dict(db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == NS, M.KV.key.in_(ids))).all())

def held(db: Session, payout_id: str) -> int:
    """Paise held back of one payout."""
    r = db.get(M.KV, (NS, payout_id)); return int(r.value.get("tax") or 0) if r else 0

def rs(paise: int) -> str: return f"₹{paise // 100:,}" if paise % 100 == 0 else f"₹{paise / 100:,.2f}"

def says(r: PayoutRule) -> str:
    """The rule in words, for the second person who approves it."""
    if r.bps is None: return "none"
    return f"{r.bps / 100:g}% ({'a checked PAN is needed' if r.noPanBps is None else f'{r.noPanBps / 100:g}% without a checked PAN'}) once a year's payouts are over {rs(r.fromPaise)}, on {'all of them' if r.whole else 'what is above'}"

def work(db: Session, uid: str, paise: int) -> dict | None:
    """What is held back of a payout asked for now, or None: nobody set a rule. For the real one the caller holds the creator's lock."""
    r = rule(db)
    if not r: return None
    from .payouts import CreatorKyc
    P = M.Payout; fy, start, end = year_of(M.now_ms())
    rows = db.execute(select(P.id, P.amount_paise).where(P.creator_id == uid, P.at >= start, P.at < end, P.status.not_in(NOTHING))).all()
    before = sum(int(n) for _, n in rows); done = sum(int(v.get("base") or 0) for v in many(db, [i for i, _ in rows]).values()); total, free = before + paise, int(r.get("fromPaise") or 0)
    base = 0 if total <= free else paise + max(0, before - done) if r.get("whole") else min(paise, total - free)
    k = db.get(CreatorKyc, uid); pan = bool(k and k.status == "verified"); bps = r["bps"] if pan or not base else r.get("noPanBps")
    if bps is None: raise HTTPException(403, {"code": "need_pan", "message": "Tax has to be held back from this payout, and for that we need your PAN. Add it to your payout details; you can cash out once it is checked"})
    tax = (base * bps + 5000) // 10_000
    if tax >= paise: raise HTTPException(409, {"code": "tax_more", "message": f"The tax on this year's payouts is {rs(tax)} with this one, and that is more than {rs(paise)}. Ask for a larger amount, or write to us in Help"})
    return {"tax": tax, "base": base, "bps": bps if base else 0, "pan": pan, "fy": fy, "section": r.get("section") or ""}

def keep(db: Session, payout_id: str, w: dict | None) -> None:
    if w and w["base"]: db.add(M.KV(ns=NS, key=payout_id, value={**w, "at": M.now_ms()}))

def rupees(amount: int, tax: int) -> dict:
    """Beside a payout's `amount` (rupees): what was held back and what is sent. Nothing when there is no tax, so a payout without one looks as before."""
    return {"tax": tax / 100, "net": (amount - tax) / 100} if tax else {}

def listed(db: Session, rows) -> list[dict]:
    """The person's own payouts, as their app lists them."""
    rows = list(rows); t = many(db, [p.id for p in rows])
    return [{"id": p.id, "amount": p.amount, "status": p.status, "at": p.at, "tokenId": p.token_id, **rupees(p.amount_paise, (t.get(p.id) or {}).get("tax") or 0)} for p in rows]

def words(db: Session, p: M.Payout) -> tuple[str, str]:
    """(what is sent, the note about tax) for a person's notice."""
    t = held(db, p.id); return rs(p.amount_paise - t) if t else f"₹{p.amount:g}", f" · {rs(t)} tax (TDS) held back" if t else ""


@router.get("/me/payouts/tax")
def preview(amount: float = Query(gt=0, le=100_000_000), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Before the creator signs. Worked out again when they ask."""
    paise = round(amount * 100); w = work(db, u.id, paise)
    return {"on": False} if w is None else {"on": True, "amount": paise, "tax": w["tax"], "net": paise - w["tax"], "bps": w["bps"], "year": w["fy"], "section": w["section"]}


# ---------------------------------------------------------------- tax paid to the government
KINDS = {"gst": "tax_payable", "tds": "tds_payable"}

def _on(db: Session) -> None:
    from .realtime import feature
    if feature(db, None, "taxHanded") is not True: raise HTTPException(404, "Not available")

def owed(db: Session) -> dict:
    b = J.balances(db); return {"gst": -b.get("tax_payable", 0), "tds": -b.get("tds_payable", 0), "credit": b.get("gst_input_credit", 0)}

class HandedIn(BaseModel):
    kind: Literal["gst", "tds"]
    amount: int = Field(gt=0, le=10**12)                    # paise of tax that is settled with this
    credit: int = Field(default=0, ge=0, le=10**12)         # GST: how much of it was settled with input tax credit
    day: dt.date
    reference: str = Field(min_length=5, max_length=60, pattern=r"^[0-9A-Za-z/\- ]+$")      # the challan or CPIN number
    reason: str = Field(min_length=3, max_length=80)

@router.get("/admin/finance/tax-handed")
def handed(a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    _on(db); E = J.JournalEntry; L = J.JournalLine
    rows = db.scalars(select(E).where(E.kind == "tax_paid").order_by(E.at.desc(), E.id).limit(200)).all(); back = set(db.scalars(select(E.reverses_id).where(E.reverses_id.in_([e.id for e in rows] or [""]))))
    lines: dict[str, dict] = {}
    for x in db.scalars(select(L).where(L.entry_id.in_([e.id for e in rows] or [""]))): lines.setdefault(x.entry_id, {})[x.account] = x.amount
    return {"owed": owed(db), "items": [{"id": e.id, "at": e.at, "kind": "tds" if "tds_payable" in (n := lines.get(e.id, {})) else "gst", "amount": n.get("tds_payable") or n.get("tax_payable") or 0, "credit": -n.get("gst_input_credit", 0),
                                         "fromBank": -n.get("bank", 0), "reference": e.ref, "memo": e.memo, "by": e.by, "takenBack": e.id in back} for e in rows]}

@router.post("/admin/finance/tax-handed")
def write_down(b: HandedIn, a: M.User = Depends(perm("finance.write")), db: Session = Depends(get_db)):
    from . import makerchecker as MC
    from .shop_pay import lock
    _on(db); lock(db, "taxpaid"); o = owed(db); ref = " ".join(b.reference.split()).upper()
    if b.day > dt.datetime.now(IST).date(): raise HTTPException(400, "The day can't be in the future: write it down once it is paid")
    if b.credit and b.kind != "gst": raise HTTPException(400, "Input tax credit settles GST only")
    if b.credit > min(b.amount, o["credit"]): raise HTTPException(400, f"The books have {rs(max(0, o['credit']))} of input tax credit, and it can't be more than the tax itself")
    if b.amount > o[b.kind]: raise HTTPException(400, f"The books owe {rs(max(0, o[b.kind]))}. Interest and late fees are not tax: leave them out here")
    E = J.JournalEntry; was = db.scalars(select(E.id).where(E.kind == "tax_paid", E.idem.like(f"taxpaid:{b.kind}:{ref}:%"))).all(); back = len(db.scalars(select(E.id).where(E.reverses_id.in_(was or [""]))).all())
    if len(was) > back: raise HTTPException(409, {"code": "written", "message": "This challan number was written down before"})      # one that was taken back (a reversal) may be written again
    if (g := MC.gate(db, a, "tax", "tax.handed", b.model_dump(mode="json"), b.amount, f"{b.kind.upper()} of {rs(b.amount)} paid to the government on {b.day}, challan {ref}")): return g
    J.post(db, "tax_paid", [(KINDS[b.kind], None, b.amount), ("gst_input_credit", None, -b.credit), ("bank", None, b.credit - b.amount)], idem=f"taxpaid:{b.kind}:{ref}:{len(was)}", ref=ref, memo=f"{b.kind.upper()} paid on {b.day}: {b.reason}", by=a.handle)
    audit(db, a.handle, "tax.handed", f"{b.kind} {b.amount} credit {b.credit} challan {ref} day {b.day} {b.reason}"[:300]); db.commit(); return handed(a, db)


def _register():
    from . import makerchecker as MC
    MC.register("tax.handed")(lambda db, p, ap: write_down(HandedIn(**p), ap, db))
_register()
