"""One list of a person's bills: our own apps and the shop together (owner 16 Dec, OWN_APPS_PLAN; switches ownBills, ownBillsFiles, ownBillsOffice, ownBillsShare, all OFF). Reads what is there, keeps no copy, moves no money.
  GET  /me/all-bills?month=2026-12&source=food        {month, total, sources: [{id, name, total, count}], items, can}. Only what is finished counts; an amount the other app didn't tell stays empty
  GET  /me/all-bills/file?month=&source=&office=&format=pdf|xlsx
  PUT  /me/all-bills/office {on, ids}                   which ones the office pays. The business name and GSTIN on top of that list are the person's own billing details (buyer_gst)
  POST /me/all-bills/{source}/{id}/share {convId, members?, again?}      one Hush Tab with this amount: shares and who still owes are the Tab's
The list is never called a tax invoice: each bill comes from the app or the shop. Orders of the other apps stay for the days of limits.onetapKeepDays (onetap_orders.purge)."""
import datetime as dt
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, buyer_gst, shop_papers as PA
from .db import get_db
from .kvutil import kv_lock
from .models_onetap import OneTapOrder as T
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["money"]); NS = "ownbills"; MOST = 500; IST = PA.IST
NOTE = "A list made in LoopVib. It is not a tax invoice: each bill comes from the app or the shop."


PARTS = {"files": "ownBillsFiles", "office": "ownBillsOffice", "share": "ownBillsShare"}

def can(db: Session, u: M.User, part: str) -> bool:
    from .realtime import feature
    return feature(db, u, PARTS[part]) is True

def need(db: Session, u: M.User, *parts: str) -> None:
    from .realtime import feature
    if feature(db, u, "ownBills") is not True or not all(can(db, u, p) for p in parts): raise HTTPException(404, "Not available")

def _mine(db: Session, uid: str) -> dict:
    r = db.get(M.KV, (NS, uid)); return dict(r.value) if r and isinstance(r.value, dict) else {}

def _name(db: Session, app: str) -> str:
    from . import onetap_connect as K
    if app in K.APPS: return K.name_of(db, app)
    from .routes_app_family import live
    return (live(db)["apps"].get(app) or {}).get("name") or app.title()

def items(db: Session, u: M.User, month: str, source: str | None = None, only: str | None = None, span: tuple[int, int] | None = None) -> list[dict]:
    """Finished ones of that month, newest first. only: one id, whatever the month. No month and no span: the newest of all (transactions.py)."""
    a, b = span or (PA.period("month", f"{month}-01") if month else (0, M.now_ms() + 86_400_000)); v = _mine(db, u.id); office, shared = set(v.get("office") or []), v.get("shared") or {}; out = []; names: dict[str, str] = {}
    if source in (None, "shop"):
        q = select(S.ShopOrderPart, S.ShopOrder, S.ShopStore.name, M.KV.value).join(S.ShopOrder, S.ShopOrder.id == S.ShopOrderPart.order_id).join(S.ShopStore, S.ShopStore.id == S.ShopOrderPart.store_id).join(M.KV, (M.KV.ns == "shop_bill") & (M.KV.key == S.ShopOrderPart.id)).where(
            S.ShopOrder.buyer_id == u.id, S.ShopOrderPart.state == "delivered")
        q = q.where(S.ShopOrderPart.id == only) if only else q.where(S.ShopOrderPart.state_at >= a, S.ShopOrderPart.state_at < b)
        for p, o, store, bill in db.execute(q.order_by(S.ShopOrderPart.state_at.desc()).limit(MOST)):
            ds = (bill or {}).get("papers") or []
            if ds: out.append({"id": p.id, "source": "shop", "name": "Shop", "title": store, "number": o.number, "at": p.state_at, "amount": sum(d["total"] * (-1 if d["kind"] == "credit" else 1) for d in ds), "test": any(d["test"] for d in ds), "open": {"screen": "ShopBill", "id": o.id}})
    if source != "shop":
        from .crypto_store import decrypt
        q = select(T).where(T.user_id == u.id, T.state.in_(("done", "delivered")))
        q = q.where(T.id == only) if only else q.where(T.at >= a, T.at < b)
        if source: q = q.where(T.app == source)
        for x in db.scalars(q.order_by(T.at.desc()).limit(MOST)):
            n = names[x.app] = names.get(x.app) or _name(db, x.app)
            out.append({"id": x.id, "source": x.app, "name": n, "title": ((decrypt(x.text_enc) or "") if x.text_enc else "").strip()[:80] or n, "number": x.remote_ref or "", "at": x.at, "amount": x.total_minor if x.currency == "INR" else None, "test": False, "open": None})
    return [{**x, "office": f"{x['source']}:{x['id']}" in office, "shared": shared.get(f"{x['source']}:{x['id']}")} for x in sorted(out, key=lambda x: (-x["at"], x["id"]))]

def _one(db: Session, u: M.User, source: str, bid: str) -> dict:
    x = next(iter(items(db, u, "2026-01", source, bid)), None)
    if not x: raise HTTPException(404, "This bill isn't in your list")
    return x

def _sum(rows: list[dict]) -> int: return sum(x["amount"] or 0 for x in rows if not x["test"])

Month = Query(pattern=r"^20\d\d-(0[1-9]|1[0-2])$"); Source = Query(None, pattern=r"^[a-z][a-z0-9]{1,30}$")

@router.get("/me/all-bills")
def mine(month: str = Month, source: str | None = Source, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u); every = items(db, u, month); seen: dict[str, dict] = {}
    for x in every:
        s = seen.setdefault(x["source"], {"id": x["source"], "name": x["name"], "total": 0, "count": 0}); s["count"] += 1; s["total"] += 0 if x["test"] else x["amount"] or 0
    return {"month": month, "total": _sum(every), "sources": sorted(seen.values(), key=lambda s: -s["total"]), "items": [x for x in every if not source or x["source"] == source], "can": {p: can(db, u, p) for p in PARTS}}

@router.get("/me/all-bills/file")
def file(month: str = Month, source: str | None = Source, office: bool = False, format: Literal["pdf", "xlsx"] = "pdf", u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    need(db, u, "files", *(("office",) if office else ())); rows = [x for x in items(db, u, month, source) if not x["test"] and (x["office"] or not office)]
    if not rows: raise HTTPException(404, "Nothing is chosen for the office in this month" if office else "No bills in this month")
    to = (buyer_gst.of(db, u.id) if office else None) or {}; label = dt.date.fromisoformat(f"{month}-01").strftime("%B %Y"); rs = lambda n: "" if n is None else f"{n / 100:.2f}"      # noqa: E731
    t = {"title": f"{'Costs for the office' if office else 'My bills'}, {label}", "header": ["Day", "From", "What", "Number", "Amount (₹)"],
         "rows": [[dt.datetime.fromtimestamp(x["at"] / 1000, IST).strftime("%d %b %Y"), x["name"], x["title"], x["number"], rs(x["amount"])] for x in reversed(rows)], "total": ["Total", "", "", "", rs(_sum(rows))],
         "above": [f"Name: {u.name}", *([f"Company: {to['name']}", f"GSTIN: {to['gstin']}"] if to else [])], "below": [NOTE]}
    if any(x["amount"] is None for x in rows): t["below"].append("An empty amount was not told by the other app and is not in the total.")
    name = f"{'office' if office else 'bills'}-{month}"
    if format == "xlsx":
        from .lead_billing import _xlsx
        body, mime = _xlsx(t["header"], [*t["rows"], t["total"], *([x, "", "", "", ""] for x in (*t["above"], *t["below"]))], "Bills", numbers=True), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        from .invoice_pdf import render_table
        body, mime = render_table(t), "application/pdf"
    return Response(body, media_type=mime, headers={"Content-Disposition": f'attachment; filename="{name}.{format}"', "Cache-Control": "no-store"})


class OfficeIn(BaseModel): on: bool; ids: list[str] = Field(min_length=1, max_length=100)      # "ride:oto_…"

@router.put("/me/all-bills/office")
def office(b: OfficeIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    need(db, u, "office")
    for x in b.ids: _one(db, u, *(x.split(":", 1) if ":" in x else (x, "")))
    r = kv_lock(db, NS, u.id, {}); v = dict(r.value or {}); now = [x for x in v.get("office") or [] if x not in b.ids]
    if b.on: now += list(dict.fromkeys(b.ids))
    r.value = {**v, "office": now[-MOST:]}; db.commit(); return {"office": b.on, "ids": b.ids}

class ShareIn(BaseModel): convId: str = Field(max_length=40); members: list[str] | None = Field(None, min_length=2, max_length=100); again: bool = False

@router.post("/me/all-bills/{source}/{bid}/share")
def share(source: str, bid: str, b: ShareIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .routes_addons import TabIn, tab_create
    need(db, u, "share"); r = kv_lock(db, NS, u.id, {}); x = _one(db, u, source, bid); k = f"{source}:{bid}"; v = dict(r.value or {}); had = dict(v.get("shared") or {})
    if x["test"] or not x["amount"] or x["amount"] < 0: raise HTTPException(409, "This bill has no amount to share")
    if b.members is not None and u.id not in b.members: raise HTTPException(400, "You are part of the split")
    if k in had and not b.again: raise HTTPException(409, "This bill is on a Tab already")
    had.pop(k, None); r.value = {**v, "shared": dict([*had.items(), (k, b.convId)][-MOST:])}      # saved together with the Tab, under the same lock: two taps make one
    return tab_create(b.convId, TabIn(title=x["title"][:80], amount=x["amount"], members=b.members), u, db)
