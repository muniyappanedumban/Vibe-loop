"""LoopVib's own tax invoice to a store, once a month: the fee on its sales and the Quick delivery it paid, so the store can claim the GST (asked by vibeloop5, 17 Dec 2026).

Made from the settlement rows (shop_pay.settle) after the month has ended, India time, with a number of our series (gst_series). Nothing while GST is off, our details are empty or numbers are off:
the month is made later, when they are on. A paper never changes. When money back makes a fee smaller, a credit note says the difference; a fee that grew gets its own invoice for the difference.
Kept in KV ("shop_fee_bill", "<store>:<2026-12>"). Test payments never.

  GET /shop/stores/{sid}/fee-papers            the months, for the owner and who does the accounts
  GET /shop/stores/{sid}/fee-papers/{month}    ?format=json|pdf|xlsx|png"""
import datetime as dt
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import gst_series, models as M, models_shop as S, shop_base as B, shop_papers as PA
from .db import get_db
from .kvutil import kv_lock
from .security import current_user

router = APIRouter(tags=["shop"]); NS, RUN, BACK = "shop_fee_bill", "shop_fee_run", 3      # looked at again for three months: later money back still gets its credit note
SE, P = S.ShopSettlement, S.ShopOrderPart

def month_of(ms: int) -> str: return dt.datetime.fromtimestamp(ms / 1000, PA.IST).strftime("%Y-%m")
def before(month: str, n: int = 1) -> str: y, m = map(int, month.split("-")); k = y * 12 + m - 1 - n; return f"{k // 12}-{k % 12 + 1:02d}"
def word(month: str) -> str: return dt.date.fromisoformat(month + "-01").strftime("%B %Y")

def owed(rows: list[tuple[dict, dict]]) -> dict[str, dict]:
    """(settlement sums, quote) of a month -> one line for each fee and rate, GST inside. A fee without GST isn't on a tax invoice."""
    out: dict[str, dict] = {}
    def add(key: str, name: str, gross: int, tax: int, bps: int) -> None:
        if not gross or not tax or not bps: return
        r = out.setdefault(f"{key}:{bps}", {"id": f"{key}:{bps}", "name": name, "bps": bps, "qty": 0, "gross": 0, "tax": 0}); r["qty"] += 1; r["gross"] += gross; r["tax"] += tax
    for x, q in rows:
        if x.get("test"): continue
        add("fee", "Fee on sales", x.get("fee") or 0, x.get("feeTax") or 0, (q.get("saleFee") or {}).get("bps") or 0)
        if x.get("storePays"):
            for l in q.get("storePays") or []: add(l["kind"], f"{PA.NAMES.get(l['kind'], 'Delivery')}, Quick orders", l["gross"], l["tax"], l["bps"])
    return out

def told(papers: list[dict]) -> dict[str, dict]:
    """What the papers of this month already say, invoices less credit notes."""
    out: dict[str, dict] = {}
    for d in papers:
        for r in d["rows"]: x = out.setdefault(r["id"], {**r, "gross": 0, "tax": 0}); k = -1 if d["kind"] == "credit" else 1; x["gross"] += k * r["gross"]; x["tax"] += k * r["tax"]
    return out

def missing(want: dict[str, dict], papers: list[dict]) -> tuple[list[dict], list[dict]]:
    """(lines for an invoice, lines for a credit note), each as a plus."""
    had = told(papers); up, down = [], []
    for k in sorted({*want, *had}):
        w, h = want.get(k), had.get(k); r = w or h; g, t = (w["gross"] if w else 0) - (h["gross"] if h else 0), (w["tax"] if w else 0) - (h["tax"] if h else 0)
        if g: (up if g > 0 else down).append({"id": k, "name": r["name"], "hsn": "", "qty": r["qty"], "full": abs(g), "off": 0, "gross": abs(g), "tax": max(0, t if g > 0 else -t), "bps": r["bps"]})
    return up, down

def make(db: Session, s: S.ShopStore, month: str, now: int | None = None) -> list[dict]:
    """Adds what this month still needs and gives the new papers. The caller commits: the number and the paper stand or fall together."""
    from .shop_pay import _ours, _state2
    now = now or M.now_ms(); ours = _ours(db)
    if not ours["gstin"] or not ours["name"] or not ours["address"] or not gst_series.settings(db)["enabled"] or month >= month_of(now): return []
    a, b = PA.period("month", month + "-01"); box = kv_lock(db, NS, f"{s.id}:{month}"); had = list((box.value or {}).get("papers") or [])
    up, down = missing(owed(list(db.execute(select(SE.sums, P.quote).join(P, P.id == SE.part_id).where(SE.store_id == s.id, SE.at >= a, SE.at < b)).tuples())), had); new: list[dict] = []
    buyer = {"name": s.name, "address": ", ".join(x for x in (s.address, s.town, s.pin) if x), "gstin": B.gst_no(db, s), "state": _state2(s.state_code)}
    for kind, rows in (("inv", up), ("cn", down)):
        if not rows: continue
        no = gst_series.assign(db, f"shopfee:{s.id}:{month}:{len(had) + len(new)}", kind, now, False); bills = [d for d in had if d["kind"] == "bill"]; credit = kind == "cn"; more = {"against": bills[0]["number"], "reason": "Money went back to buyers", "_before": [t for d in had if d["kind"] == "credit" for t in d["taxes"]]} if credit else {}
        new.append({**PA._paper("credit" if credit else "bill", ours, buyer, no, now, rows, False, who="loopvib", order=word(month), part=None, month=month, **more), "title": "Credit note" if credit else "Tax invoice"})
    if new:
        box.value = {"papers": had + new}
        db.add(M.Notice(user_id=s.owner_id, kind="account", title="Your invoice from LoopVib", body=f"{s.name}: our fees of {word(month)}, with the GST", route="ShopStoreMoney", params={"id": s.id, "tab": "reports"}))
    db.flush(); return new

def sweep(db: Session) -> int:
    """Once a day, from the shop's clock (shop_pay.sweep): the last three months, one store at a time."""
    from .shop_pay import insert_once
    now = M.now_ms(); day = dt.datetime.fromtimestamp(now / 1000, PA.IST).strftime("%Y-%m-%d"); n = 0
    if not gst_series.settings(db)["enabled"] or not insert_once(db, M.KV, ns=RUN, key=day, value={"at": now}): return 0
    db.commit(); this = month_of(now)
    for month in (before(this, k) for k in range(BACK, 0, -1)):
        a, b = PA.period("month", month + "-01")
        for sid in list(db.scalars(select(SE.store_id).where(SE.at >= a, SE.at < b).distinct().order_by(SE.store_id))):
            n += len(make(db, db.get(S.ShopStore, sid), month, now)); db.commit()
    return n

def _box(db: Session, u: M.User, sid: str) -> S.ShopStore: return B.store_of(db, u, sid, "accounts")

@router.get("/shop/stores/{sid}/fee-papers")
def months(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _box(db, u, sid); rows = db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == NS, M.KV.key.startswith(f"{sid}:", autoescape=True)).order_by(M.KV.key.desc()).limit(60)).all()
    return {"items": [{"month": k.split(":")[1], "name": word(k.split(":")[1]), "papers": [{"title": d["title"], "number": d["number"], "at": d["at"], "total": d["total"], "tax": d["tax"], "credit": d["kind"] == "credit"} for d in v["papers"]]} for k, v in rows if (v or {}).get("papers")]}

@router.get("/shop/stores/{sid}/fee-papers/{month}")
def one(sid: str, month: str = Path(pattern=r"^20\d{2}-(0[1-9]|1[0-2])$"), format: Literal["json", "pdf", "xlsx", "png"] = "json", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _box(db, u, sid); r = db.get(M.KV, (NS, f"{sid}:{month}")); ds = (r.value or {}).get("papers") if r else None
    if not ds: raise HTTPException(404, "There is no invoice for this month")
    if format == "json": return {"month": month, "papers": ds}
    from .paper_files import bill
    return bill(ds, format, f"loopvib-fees-{month}")
