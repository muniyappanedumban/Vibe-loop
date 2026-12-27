"""A store's suppliers and everything between them and the store (owner 20 and 27 Dec; shopSuppliers OFF), and goods that come back from a buyer (shopReturnPickup, OFF).
The store's own notes, apart from buyers' orders and from LoopVib's money: nothing is paid or ordered anywhere by itself. Tables store_suppliers and supplier_papers (models_food.py). What was kept in
KV until 27 Dec moves over when a store's page is first read, with the same ids; the list "Suppliers" of a business (biz_extra.py) joins its first store then, so there is one list.
Receiving adds stock with the store's own keys (shop_stock.add, shop_pantry.change), so the same key twice counts once. A line is a product (sku) or an ingredient (item, in thousandths of its unit).
  GET  /shop/stores/{sid}/supply                         suppliers + open orders and the last 100 that ended        (stock role)
  PUT  /shop/stores/{sid}/suppliers                      {items: [{id?, name, phone?, note?, ...}]}: the whole list  (manager)
  PUT  /shop/stores/{sid}/suppliers/one                  one supplier: details and what they sell                   (manager) · DELETE /shop/stores/{sid}/suppliers/{id}
  GET  /shop/stores/{sid}/suppliers/{id}                 details, what is open to pay, how reliable they were, counted from the papers
  POST /shop/stores/{sid}/supply-orders                  {supplier, lines: [{sku | item, qty, cost?}], due?, key}   (stock role)
  POST /shop/stores/{sid}/supply-orders/{poid}/receive   {lines: [{sku | item, qty, endsOn?}], key}                 (stock role): stock "in", the order is closed when all came
  POST /shop/stores/{sid}/supply-orders/{poid}/cancel                                                               (manager)
  GET  /shop/stores/{sid}/supply/suggest                 what runs low, by the supplier it last came from
  GET  /shop/stores/{sid}/supply/papers?kind=&supplier=  the whole history · /supply/papers.csv the same as a file · /supply/papers/{id}/file its photo
  POST /shop/stores/{sid}/supply/files · /supply/bills · /supply/paid · /supply/faults · /supply/papers/{id}/settle
  POST /shop/stores/{sid}/orders/{pid}/problem/{rid}/pickup    {how, when?}       after the store agreed: how the product comes back; the buyer is told
  POST /shop/stores/{sid}/orders/{pid}/problem/{rid}/received  {fine, key}        the product is back: fine goes back on the shelf ("back"), else it is only written down"""
import re
import secrets
from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from . import models as M, models_food as F, models_shop as S, paper_keep as PK, shop_base as B, shop_pantry as PY, shop_stock as K
from .crypto_store import decrypt
from .db import get_db
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["shop-supply"]); SP, PA = F.Supplier, F.SupplierPaper
NS, BACK, BIZ = "shop_supply", "shop_return", "bizsupply"
KEY = r"^[A-Za-z0-9_-]{8,40}$"; WRITE = write_limit("shop")
MOST_SUPPLIERS, MOST_ORDERS, SHOWN = 200, 200, 100
MONEY = ("stock", "accounts")      # who sees and writes bills and payments


# ---------------------------------------------------------------- one supplier
def _contact(r: F.Supplier) -> dict:
    """phone_enc keeps the phone and the address together, sealed."""
    t = decrypt(r.phone_enc) if r.phone_enc else ""; return B.json.loads(t) if (t or "").startswith("{") else {"phone": t or "", "address": ""}

def _put(r: F.Supplier, v: dict) -> None:
    """Only what is in v changes."""
    for k in ("name", "person", "gstin", "note"):
        if k in v: setattr(r, k, " ".join((v[k] or "").split()) if k != "note" else (v[k] or "").strip())
    if "phone" in v or "address" in v: c = {**_contact(r), **{k: v[k] or "" for k in ("phone", "address") if k in v}}; r.phone_enc = B.seal(c) if any(c.values()) else None
    if "email" in v: r.email_enc = B.encrypt(v["email"]) if v["email"] else None
    if "sells" in v: r.sells = v["sells"]

def _out(r: F.Supplier) -> dict: return {"id": r.id, "name": r.name, **_contact(r), "note": r.note, "person": r.person, "email": (decrypt(r.email_enc) or "") if r.email_enc else "", "gstin": r.gstin, "sells": r.sells or []}

def _rows(db: Session, sid: str) -> list[F.Supplier]: return list(db.scalars(select(SP).where(SP.store_id == sid, SP.state == "on").order_by(SP.at, SP.id)))

def _one(db: Session, s: S.ShopStore, i: str, gone: bool = False) -> F.Supplier:
    r = db.get(SP, i[:40])
    if not r or r.store_id != s.id or (r.state != "on" and not gone): raise HTTPException(404, "Add this supplier first")
    return r

def _brings(v: str, had: list = ()) -> list[dict]:
    """The one line a business wrote ("milk, curd") as a list; what is known about a thing already stays with it."""
    old = {x["name"].lower(): x for x in had}; names = list(dict.fromkeys(n for x in re.split(r"[,;\n]", v or "") if (n := " ".join(x.split())[:80]))); return [old.get(n.lower(), {"name": n}) for n in names][:200]


# ---------------------------------------------------------------- moving over, once
def _lines(ls: list) -> list[dict]: return [{"sku": x.get("sku"), "qty": x.get("qty") or 0, "cost": x.get("cost"), "came": x.get("came") or 0} for x in ls]

def ready(db: Session, s: S.ShopStore) -> None:
    """Everything of this store is in the tables from here on. The KV row is the lock, and stays as the mark that it was done; two readers at once move it once."""
    r = db.get(M.KV, (NS, s.id))
    if not (r and r.value.get("moved")):
        from .kvutil import kv_lock
        r = kv_lock(db, NS, s.id, {"suppliers": [], "orders": []}); v = r.value or {}
        if not v.get("moved"):
            now, new = M.now_ms(), {}
            def add(i: str, x: dict, state: str) -> None:
                """The same id; only when another store has it already (an id a phone made up) a new one, and its orders follow."""
                new[i] = i if i and not db.get(SP, i) else "sup_" + secrets.token_hex(8); y = SP(id=new[i], store_id=s.id, name=x["name"][:80], state=state, at=now + len(new)); _put(y, x); db.add(y); db.flush()
            for x in v.get("suppliers") or []: add(x["id"], {"name": x["name"], "phone": x.get("phone") or "", "note": x.get("note") or ""}, "on")
            for o in v.get("orders") or []:
                if o["supplier"] not in new: add(o["supplier"], {"name": "A supplier you removed"}, "gone")
                db.add(PA(id=o["id"] if not db.get(PA, o["id"]) else "po_" + secrets.token_hex(8), store_id=s.id, supplier_id=new[o["supplier"]], kind="order", lines=_lines(o["lines"]), state=o["state"], state_at=o["at"], key=f"order:{o['key']}", by_id=o.get("by") if o.get("by") and db.get(M.User, o["by"]) else None, at=o["at"],
                          steps=[{"to": "came", "key": k} for k in o.get("keys") or []])); db.flush()
            r.value = {"moved": now, "suppliers": [], "orders": [], "were": [len(v.get("suppliers") or []), len(v.get("orders") or [])]}; db.flush()
    if s.advertiser_id and home(db, s.advertiser_id) == s.id: _join(db, s)

def home(db: Session, oid: str, moved: bool = False) -> str | None:
    """The store whose list is also the list of its business: the first one. moved: only when its list is in the table already."""
    i = db.scalar(select(S.ShopStore.id).where(S.ShopStore.advertiser_id == oid).order_by(S.ShopStore.at, S.ShopStore.id).limit(1))
    return i if i and (not moved or ((r := db.get(M.KV, (NS, i))) and r.value.get("moved"))) else None

def _join(db: Session, s: S.ShopStore) -> None:
    for r in db.scalars(select(M.KV).where(M.KV.ns == BIZ, M.KV.key.startswith(s.advertiser_id + ":", autoescape=True)).order_by(M.KV.key).with_for_update()).all():
        v = r.value; i = v["id"] if not db.get(SP, v["id"]) else "sup_" + secrets.token_hex(8); y = SP(id=i, store_id=s.id, name=v["name"], at=M.now_ms())
        _put(y, {"person": v.get("person"), "gstin": v.get("gstin"), "note": v.get("note"), "phone": (decrypt(v["phone"]) or "") if v.get("phone") else "", "email": (decrypt(v["email"]) or "") if v.get("email") else "", "sells": _brings(v.get("brings") or "")}); db.add(y); db.delete(r)
    db.flush()

# what biz_extra.py asks: the suppliers of a business that are in the table
def of_business(db: Session, oid: str) -> list[dict]:
    rs = db.scalars(select(SP).join(S.ShopStore, S.ShopStore.id == SP.store_id).where(S.ShopStore.advertiser_id == oid, SP.state == "on")); return [{**{k: v for k, v in _out(r).items() if k not in ("sells", "address")}, "brings": ", ".join(x["name"] for x in r.sells or [])} for r in rs]
def save_business(db: Session, oid: str, v: dict) -> str | None:
    """True id when the row is (or, for a new one, belongs) in the table; None: the business keeps its own list as before."""
    if v["id"]:
        r = db.scalar(select(SP).join(S.ShopStore, S.ShopStore.id == SP.store_id).where(SP.id == v["id"], S.ShopStore.advertiser_id == oid, SP.state == "on").with_for_update(of=SP))
        if not r: return None
    else:
        if not (i := home(db, oid, True)): return None
        r = SP(id="sup_" + secrets.token_hex(8), store_id=i, name=v["name"]); db.add(r)
    _put(r, {**{k: v.get(k) or "" for k in ("name", "person", "gstin", "note", "phone", "email")}, "sells": _brings(v.get("brings") or "", r.sells or [])}); db.flush(); return r.id
def drop_business(db: Session, oid: str, i: str) -> bool:
    r = db.scalar(select(SP).join(S.ShopStore, S.ShopStore.id == SP.store_id).where(SP.id == i, S.ShopStore.advertiser_id == oid, SP.state == "on"))
    if r: r.state = "gone"
    return bool(r)


def _store(db: Session, u: M.User, sid: str, role: str | tuple = "stock", lock: bool = False) -> S.ShopStore:
    s = B.store_of(db, u, sid[:40], role, lock=lock); B.need(db, u, "shopSuppliers", s); ready(db, s); return s

def _sku(db: Session, s: S.ShopStore, sku: str) -> S.ShopItem:
    x = db.scalar(select(S.ShopItem).where(S.ShopItem.store_id == s.id, S.ShopItem.sku == sku))
    if not x: raise HTTPException(404, f"{s.name} has no product with SKU {sku}")
    return x

def _day(ms: int) -> date: return datetime.fromtimestamp(ms / 1000, B.IST).date()

def _order(o: F.SupplierPaper) -> dict:
    """The shape phones know since 20 Dec, and what came with 27 Dec."""
    return {"id": o.id, "key": o.key.removeprefix("order:"), "supplier": o.supplier_id, "state": o.state, "at": o.at, "by": o.by_id, "lines": o.lines, "keys": [x["key"] for x in o.steps or [] if x.get("key")], "due": o.due_at, "note": o.note}

def _paper(o: F.SupplierPaper, paid: int | None = None) -> dict:
    x = next((l for l in o.lines or []), {}) if o.kind in ("bill", "paid", "fault") else {}
    return {"id": o.id, "kind": o.kind, "supplier": o.supplier_id, "ref": o.ref_id, "number": o.number, "amount": o.amount, "state": o.state, "at": o.at, "due": o.due_at, "note": o.note, "file": bool(o.file_id), "lines": o.lines if o.kind in ("order", "goods") else [],
            **({"gst": x.get("gst"), "day": x.get("day"), "paid": paid or 0, "open": max(0, (o.amount or 0) - (paid or 0))} if o.kind == "bill" else {"how": x.get("how"), "day": x.get("day")} if o.kind == "paid" else {"what": x.get("what"), "answer": x.get("answer")} if o.kind == "fault" else {})}

def _paid(db: Session, bills: list[str]) -> dict[str, int]: return {k: int(n) for k, n in db.execute(select(PA.ref_id, func.sum(PA.amount)).where(PA.kind == "paid", PA.ref_id.in_(bills)).group_by(PA.ref_id))} if bills else {}


# ---------------------------------------------------------------- the list
def _supply(db: Session, s: S.ShopStore) -> dict:
    W = (PA.store_id == s.id, PA.kind == "order"); live = list(db.scalars(select(PA).where(*W, PA.state == "open").order_by(PA.at.desc(), PA.id))); done = list(db.scalars(select(PA).where(*W, PA.state != "open").order_by(PA.at.desc(), PA.id).limit(SHOWN)))
    rows = sorted([*live, *done], key=lambda o: o.at, reverse=True); names = dict(db.execute(select(SP.id, SP.name).where(SP.id.in_({o.supplier_id for o in rows}))).all()) if rows else {}
    return {"suppliers": [_out(r) for r in _rows(db, s.id)], "orders": [{**_order(o), "supplierName": names.get(o.supplier_id, "")} for o in rows]}

@router.get("/shop/stores/{sid}/supply")
def supply(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): out = _supply(db, _store(db, u, sid)); db.commit(); return out


class Sells(BaseModel): name: str = Field(min_length=1, max_length=80); sku: str = Field("", max_length=60); item: str = Field("", max_length=40); price: int | None = Field(None, ge=0, le=10**10); pack: str = Field("", max_length=40)
class Supplier(BaseModel):
    id: str | None = Field(None, max_length=40); name: str = Field(min_length=2, max_length=80); phone: str = Field("", max_length=16, pattern=r"^(\+?[0-9]{10,15})?$"); note: str = Field("", max_length=300)
    person: str = Field("", max_length=80); email: str = Field("", max_length=120, pattern=r"^([^@\s]{1,64}@[^@\s.]+(\.[^@\s.]+)+)?$"); gstin: str = Field("", max_length=15, pattern=r"^([0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][A-Z0-9]Z[A-Z0-9])?$"); address: str = Field("", max_length=300); sells: list[Sells] = Field(default_factory=list, max_length=200)
class SuppliersIn(BaseModel): items: list[Supplier] = Field(max_length=MOST_SUPPLIERS)

def _given(x: Supplier) -> dict:
    """What the phone really sent: one from before 27 Dec doesn't wipe what it doesn't know."""
    return {k: v for k, v in x.model_dump(exclude_unset=True).items() if k != "id"}

@router.put("/shop/stores/{sid}/suppliers")
def set_suppliers(sid: str, b: SuppliersIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    s = _store(db, u, sid, "manager", lock=True); had = {r.id: r for r in db.scalars(select(SP).where(SP.store_id == s.id))}; keep = [x.id for x in b.items if x.id]
    if len(set(keep)) != len(keep): raise HTTPException(422, "The same supplier twice")
    for r in had.values():
        if r.state == "on" and r.id not in keep: r.state = "gone"      # its papers stay
    out, now = [], M.now_ms()
    for n, x in enumerate(b.items):
        r = had.get(x.id or "")
        if not r: r = SP(id="sup_" + secrets.token_hex(8), store_id=s.id, name=x.name, at=now + n); db.add(r)
        _put(r, _given(x)); r.state = "on"; out.append(r)
    db.flush(); audit(db, u.handle, "shop.suppliers", f"{s.id} {len(out)}"); items = [_out(r) for r in out]; db.commit(); return {"suppliers": items}

@router.put("/shop/stores/{sid}/suppliers/one")
def set_one(sid: str, b: Supplier, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = _store(db, u, sid, "manager", lock=True); name = " ".join(b.name.split()); rows = _rows(db, s.id)
    if any(r.name.lower() == name.lower() and r.id != b.id for r in rows): raise HTTPException(409, f"{name} is on your list already")
    if b.id: r = _one(db, s, b.id)
    else:
        if len(rows) >= MOST_SUPPLIERS: raise HTTPException(409, f"The list holds {MOST_SUPPLIERS} suppliers")
        r = SP(id="sup_" + secrets.token_hex(8), store_id=s.id, name=name); db.add(r)
    for x in b.sells:
        if x.item: PY._item(db, s, x.item)
        if x.sku: _sku(db, s, x.sku)
    _put(r, _given(b)); db.flush(); audit(db, u.handle, "shop.supplier", f"{s.id} {r.id}"); out = _out(r); db.commit(); return out

@router.delete("/shop/stores/{sid}/suppliers/{i}")
def remove(sid: str, i: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)): s = _store(db, u, sid, "manager"); r = _one(db, s, i); r.state = "gone"; audit(db, u.handle, "shop.supplier.remove", f"{s.id} {i}"); db.commit(); return {"ok": True}


# ---------------------------------------------------------------- how it went with one supplier, counted from the papers
def record(db: Session, r: F.Supplier) -> dict:
    """Only what the store wrote down itself. None where there is nothing to count: never a made-up mark."""
    ps = list(db.scalars(select(PA).where(PA.supplier_id == r.id, PA.kind.in_(("order", "goods", "fault"))).order_by(PA.at, PA.id))); last: dict[str, int] = {}
    for g in ps:
        if g.kind == "goods" and g.ref_id: last[g.ref_id] = g.at
    os = [p for p in ps if p.kind == "order"]; over = [o for o in os if o.state == "received"]; timed = [o for o in over if o.due_at and o.id in last]; ended = [o for o in os if o.state != "open"]; came = [o for o in ended if any(l["came"] for l in o.lines)]
    prices: dict[str, list] = {}
    for o in os:
        for l in o.lines:
            if l.get("cost") is not None and l["qty"]: prices.setdefault(l.get("item") or l["sku"], []).append((l.get("name") or l["sku"], l["cost"], o.at))
    moved = [{"name": v[-1][0], "first": v[0][1], "last": v[-1][1], "since": v[0][2]} for v in prices.values() if v[0][1] != v[-1][1]]; bad = [p for p in ps if p.kind == "fault"]
    return {"orders": len(os), "received": len(over), "cancelled": sum(o.state == "cancelled" for o in os), "withDay": len(timed), "onTime": sum(_day(last[o.id]) <= _day(o.due_at) for o in timed) if timed else None,
            "short": sum(any(l["came"] < l["qty"] for l in o.lines) for o in came) if came else None, "faults": len(bad), "faultsOpen": sum(p.state == "open" for p in bad), "prices": moved[:20]}

@router.get("/shop/stores/{sid}/suppliers/{i}")
def one(sid: str, i: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _store(db, u, sid, MONEY); r = _one(db, s, i, True); bills = list(db.scalars(select(PA).where(PA.supplier_id == r.id, PA.kind == "bill", PA.state == "open").order_by(PA.due_at.nulls_last(), PA.at))); paid = _paid(db, [b.id for b in bills])
    out = {**_out(r), "gone": r.state != "on", "record": record(db, r), "bills": [_paper(b, paid.get(b.id)) for b in bills], "open": sum(max(0, (b.amount or 0) - paid.get(b.id, 0)) for b in bills)}; db.commit(); return out


# ---------------------------------------------------------------- ordering and receiving
class Line(BaseModel): sku: str = Field("", max_length=60); item: str = Field("", max_length=40); qty: int = Field(ge=1, le=10**9); cost: int | None = Field(None, ge=0, le=10**10)
class OrderIn(BaseModel): supplier: str = Field(max_length=40); lines: list[Line] = Field(min_length=1, max_length=60); key: str = Field(pattern=KEY); due: int | None = Field(None, gt=0); note: str = Field("", max_length=300)

def _what(db: Session, s: S.ShopStore, x: Line) -> dict:
    if bool(x.sku) == bool(x.item): raise HTTPException(422, "Each line is one product or one ingredient")
    if x.sku:
        if x.qty > 100_000: raise HTTPException(422, "At most 100000 pieces in one line")
        i = _sku(db, s, x.sku); return {"sku": x.sku, "qty": x.qty, "cost": x.cost, "came": 0, "name": db.get(M.Product, i.product_id).title}
    r = PY._item(db, s, x.item); return {"sku": r.name, "item": r.id, "unit": r.unit, "qty": x.qty, "cost": x.cost, "came": 0, "name": r.name}      # sku: what an older phone shows and sends back

@router.post("/shop/stores/{sid}/supply-orders")
def order(sid: str, b: OrderIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    s = _store(db, u, sid, lock=True); key = f"order:{b.key}"
    if same := db.scalar(select(PA).where(PA.store_id == s.id, PA.key == key)): return _order(same)      # the same key again
    _one(db, s, b.supplier); ls = [_what(db, s, x) for x in b.lines]
    if len({x.item or x.sku for x in b.lines}) != len(b.lines): raise HTTPException(422, "The same SKU twice" if all(x.sku for x in b.lines) else "The same thing twice")
    if (db.scalar(select(func.count()).select_from(PA).where(PA.store_id == s.id, PA.kind == "order", PA.state == "open")) or 0) >= MOST_ORDERS: raise HTTPException(409, "Too many open orders. Close some first")
    o = PA(id="po_" + secrets.token_hex(5), store_id=s.id, supplier_id=b.supplier, kind="order", lines=ls, amount=_sum(ls), due_at=b.due, note=b.note.strip(), key=key, by_id=u.id); db.add(o); db.flush()
    audit(db, u.handle, "shop.supply.order", f"{s.id} {o.id}"); out = _order(o); db.commit(); return out

def _sum(ls: list[dict]) -> int | None:
    """What the order comes to at the prices written, None when a line has no price. cost: paise for one piece, or for one whole unit of an ingredient."""
    return None if any(l["cost"] is None for l in ls) else sum(PY.cost_of(l["cost"], l["qty"]) if l.get("item") else l["cost"] * l["qty"] for l in ls)

def _po(db: Session, s: S.ShopStore, poid: str) -> F.SupplierPaper:
    o = db.scalar(select(PA).where(PA.id == poid[:40], PA.store_id == s.id, PA.kind == "order").with_for_update().execution_options(populate_existing=True))
    if not o: raise HTTPException(404, "Not found")
    return o

class Came(BaseModel): sku: str = Field("", max_length=80); item: str = Field("", max_length=40); qty: int = Field(ge=1, le=10**9); endsOn: date | None = None
class ReceiveIn(BaseModel): lines: list[Came] = Field(min_length=1, max_length=60); key: str = Field(pattern=KEY)

@router.post("/shop/stores/{sid}/supply-orders/{poid}/receive")
def receive(sid: str, poid: str, b: ReceiveIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    s = _store(db, u, sid); o = _po(db, s, poid)
    if any(x.get("key") == b.key for x in o.steps or []): return _order(o)      # the same key again
    if o.state != "open": raise HTTPException(409, "This order is closed")
    ls = [dict(x) for x in o.lines]; by = {k: x for x in ls for k in (x.get("item"), x["sku"]) if k}; got = []
    for c in sorted(b.lines, key=lambda c: (bool((by.get(c.item or c.sku) or {}).get("item")), c.item or c.sku)):      # always in the same order, the shelf before the ingredients as for a cancelled order: two at once never wait for each other
        ln = by.get(c.item or c.sku)
        if not ln: raise HTTPException(422, f"{c.sku or c.item} is not in this order")
        if ln["came"] + c.qty > ln["qty"]:
            n = ln["qty"] - ln["came"]; raise HTTPException(409, f"Only {PY.amount(n, ln['unit']) if ln.get('item') else n} more of {ln.get('name') or c.sku} were ordered")
        if ln.get("item"): PY.change(db, s, PY._item(db, s, ln["item"], True), "in", c.qty, f"po:{poid}:{b.key}:{ln['item']}"[:80], u.id, cost=PY.cost_of(ln["cost"], c.qty), why="From a supplier", ends=c.endsOn, ref=poid)
        else: K.add(db, s, _sku(db, s, ln["sku"]).product_id, "", c.qty, "in", f"po:{poid}:{b.key}:{ln['sku']}", u.id, f"from supplier, {poid}")
        ln["came"] += c.qty; got.append({**{k: ln.get(k) for k in ("sku", "item", "unit", "name", "cost")}, "qty": c.qty, "ends": c.endsOn.isoformat() if c.endsOn else None})
    now = M.now_ms(); o.lines = ls; o.steps = [*(o.steps or []), {"to": "came", "key": b.key, "at": now, "by": u.id}]
    db.add(PA(store_id=s.id, supplier_id=o.supplier_id, kind="goods", ref_id=o.id, lines=got, amount=_sum(got), state="done", key=f"goods:{o.id}:{b.key}", by_id=u.id))
    if all(x["came"] >= x["qty"] for x in ls): o.state, o.state_at = "received", now
    db.flush(); audit(db, u.handle, "shop.supply.receive", f"{s.id} {poid}"); out = _order(o); db.commit(); return out

@router.post("/shop/stores/{sid}/supply-orders/{poid}/cancel")
def cancel(sid: str, poid: str, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    s = _store(db, u, sid, "manager"); o = _po(db, s, poid)
    if o.state != "open": raise HTTPException(409, "This order is closed")
    o.state, o.state_at = "cancelled", M.now_ms(); audit(db, u.handle, "shop.supply.cancel", f"{s.id} {poid}"); out = _order(o); db.commit(); return out


@router.get("/shop/stores/{sid}/supply/suggest")
def suggest(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What runs low by the store's own marks, next to who it last came from and how much was ordered then. How much to order is the store's to say: nothing is ordered here."""
    s = _store(db, u, sid); T = S.ShopStock; names = {r.id: r.name for r in _rows(db, s.id)}; last: dict[str, dict] = {}; coming: set[str] = set(); sells: dict[str, str] = {}
    for r in _rows(db, s.id):
        for x in r.sells or []:
            for k in (x.get("item"), x.get("sku")):
                if k: sells.setdefault(k, r.id)
    for o in db.scalars(select(PA).where(PA.store_id == s.id, PA.kind == "order").order_by(PA.at.desc(), PA.id).limit(300)):
        for l in o.lines:
            k = l.get("item") or l["sku"]
            if o.state == "open" and l["came"] < l["qty"]: coming.add(k)
            if o.state != "cancelled": last.setdefault(k, {"supplier": o.supplier_id, "qty": l["qty"], "cost": l["cost"]})
    rows = [{"item": x["id"], "sku": None, "unit": x["unit"], "name": x["name"], "left": x["qty"], "low": x["low"], "supplier": x["supplierId"]} for x in PY._all(db, s, low=True)] if B.on(db, u, PY.PART, s) else []
    rows += [{"item": None, "sku": sku, "unit": None, "name": t, "left": n, "low": lo, "supplier": None} for sku, t, n, lo in db.execute(select(S.ShopItem.sku, M.Product.title, T.on_hand - T.held, T.low_at).join(S.ShopItem, S.ShopItem.product_id == T.product_id).join(M.Product, M.Product.id == T.product_id)
        .where(T.store_id == s.id, T.variant_id == "", T.low_at.is_not(None), T.on_hand - T.held <= T.low_at, S.ShopItem.sku != "", S.ShopItem.state != "blocked").order_by(M.Product.title).limit(200))]
    by: dict[str | None, list] = {}
    for x in rows:
        k = x["item"] or x["sku"]; w = x.pop("supplier") or (last.get(k) or {}).get("supplier") or sells.get(k); w = w if w in names else None
        by.setdefault(w, []).append({**x, "lastQty": (last.get(k) or {}).get("qty"), "lastCost": (last.get(k) or {}).get("cost"), "coming": k in coming})
    db.commit(); return {"groups": [{"supplier": {"id": w, "name": names[w]} if w else None, "lines": ls} for w, ls in sorted(by.items(), key=lambda x: (x[0] is None, names.get(x[0], "").lower()))]}


# ---------------------------------------------------------------- bills, payments, faults: written down, nothing is paid here
HOW = {"cash": "Cash", "upi": "UPI", "bank": "Bank transfer", "cheque": "Cheque", "other": "Another way"}
FAULTS = {"short": "Less came", "damaged": "Damaged", "wrong": "The wrong goods", "old": "Too old", "late": "Too late", "price": "Another price than agreed", "other": "Something else"}

@router.post("/shop/stores/{sid}/supply/files")
def add_file(sid: str, file: UploadFile = File(...), u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """A photo or a PDF for the next bill or fault. Encrypted; only the store's stock and accounts people open it."""
    _store(db, u, sid, MONEY); n = PK.put(db, u, file); db.commit(); return {"file": n}

def _new(db: Session, s: S.ShopStore, u: M.User, kind: str, key: str, supplier: str, *, file: str | None = None, **k) -> tuple[F.SupplierPaper, bool]:
    """One paper; the same key gives the same one. The store's row is held by the caller."""
    if same := db.scalar(select(PA).where(PA.store_id == s.id, PA.key == f"{kind}:{key}")): return same, False
    r = _one(db, s, supplier, True); o = PA(id=M.nid("spp"), store_id=s.id, supplier_id=r.id, kind=kind, key=f"{kind}:{key}", by_id=u.id, **k); o.file_id = PK.attach(db, u, file, o.id); db.add(o); db.flush(); audit(db, u.handle, f"shop.supply.{kind}", f"{s.id} {o.id}"); return o, True

def _of_order(db: Session, s: S.ShopStore, supplier: str, i: str | None) -> str | None:
    if not i: return None
    o = db.get(PA, i)
    if not o or o.store_id != s.id or o.kind != "order" or o.supplier_id != supplier: raise HTTPException(404, "This order is not from this supplier")
    return o.id

class BillIn(BaseModel):
    supplier: str = Field(max_length=40); number: str = Field(min_length=1, max_length=40); day: date; amount: int = Field(gt=0, le=10**12); gst: int | None = Field(None, ge=0, le=10**12); order: str | None = Field(None, max_length=40); due: int | None = Field(None, gt=0)
    note: str = Field("", max_length=300); file: str | None = Field(None, pattern=r"^[a-f0-9]{32}$"); key: str = Field(pattern=KEY)
@router.post("/shop/stores/{sid}/supply/bills")
def bill(sid: str, b: BillIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = _store(db, u, sid, MONEY, lock=True); number = " ".join(b.number.split())
    if b.gst is not None and b.gst > b.amount: raise HTTPException(422, "GST can't be more than the whole bill")
    if db.scalar(select(PA.id).where(PA.store_id == s.id, PA.supplier_id == b.supplier, PA.kind == "bill", func.lower(PA.number) == number.lower(), PA.key != f"bill:{b.key}").limit(1)): raise HTTPException(409, f"Bill {number} of this supplier is written down already")
    o, _ = _new(db, s, u, "bill", b.key, b.supplier, file=b.file, ref_id=_of_order(db, s, b.supplier, b.order), number=number, amount=b.amount, due_at=b.due, note=b.note.strip(), lines=[{"gst": b.gst, "day": b.day.isoformat()}]); out = _paper(o, _paid(db, [o.id]).get(o.id)); db.commit(); return out

class PaidIn(BaseModel): supplier: str = Field(max_length=40); bill: str | None = Field(None, max_length=40); amount: int = Field(gt=0, le=10**12); how: Literal["cash", "upi", "bank", "cheque", "other"]; day: date; note: str = Field("", max_length=300); key: str = Field(pattern=KEY)
@router.post("/shop/stores/{sid}/supply/paid")
def paid(sid: str, b: PaidIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """The store writes down what it paid a supplier, outside of LoopVib. No money moves. With a bill: never more than is still open on it."""
    s = _store(db, u, sid, MONEY, lock=True)
    if same := db.scalar(select(PA).where(PA.store_id == s.id, PA.key == f"paid:{b.key}")): return _paper(same)
    x = db.get(PA, b.bill, with_for_update=True, populate_existing=True) if b.bill else None
    if b.bill and (not x or x.store_id != s.id or x.kind != "bill" or x.supplier_id != b.supplier): raise HTTPException(404, "This bill is not from this supplier")
    left = (x.amount or 0) - _paid(db, [x.id]).get(x.id, 0) if x else None
    if left is not None and b.amount > left: raise HTTPException(409, f"Only ₹{left / 100:.2f} is open on this bill")
    o, _ = _new(db, s, u, "paid", b.key, b.supplier, ref_id=x.id if x else None, amount=b.amount, state="done", note=b.note.strip(), lines=[{"how": b.how, "day": b.day.isoformat()}])
    if x and b.amount == left: x.state, x.state_at = "paid", M.now_ms()
    out = _paper(o); db.commit(); return out

class FaultIn(BaseModel): supplier: str = Field(max_length=40); what: Literal["short", "damaged", "wrong", "old", "late", "price", "other"]; order: str | None = Field(None, max_length=40); note: str = Field("", max_length=600); file: str | None = Field(None, pattern=r"^[a-f0-9]{32}$"); key: str = Field(pattern=KEY)
@router.post("/shop/stores/{sid}/supply/faults")
def fault(sid: str, b: FaultIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = _store(db, u, sid, lock=True)
    if b.what == "other" and len(b.note.strip()) < 3: raise HTTPException(422, "Write what was wrong")
    o, _ = _new(db, s, u, "fault", b.key, b.supplier, file=b.file, ref_id=_of_order(db, s, b.supplier, b.order), note=b.note.strip(), lines=[{"what": b.what}]); out = _paper(o); db.commit(); return out

def _mine(db: Session, s: S.ShopStore, i: str, lock: bool = False) -> F.SupplierPaper:
    o = db.get(PA, i[:40], with_for_update=lock, populate_existing=lock)
    if not o or o.store_id != s.id: raise HTTPException(404, "Not found")
    return o

class SettleIn(BaseModel): answer: str = Field(min_length=3, max_length=300)
@router.post("/shop/stores/{sid}/supply/papers/{i}/settle")
def settle(sid: str, i: str, b: SettleIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """A fault is over: what the supplier did about it."""
    s = _store(db, u, sid); o = _mine(db, s, i, True)
    if o.kind != "fault": raise HTTPException(409, "Only a fault is settled")
    if o.state == "open": o.state, o.state_at = "done", M.now_ms(); o.lines = [{**(o.lines or [{}])[0], "answer": b.answer.strip()}]; audit(db, u.handle, "shop.supply.settle", f"{s.id} {i}")
    out = _paper(o); db.commit(); return out


# ---------------------------------------------------------------- the whole history
KINDS = {"order": "Order", "goods": "Goods received", "bill": "Bill", "paid": "Payment noted", "fault": "Fault"}
def _history(s: S.ShopStore, kind: str = "", supplier: str = ""):
    q = select(PA, SP.name).join(SP, SP.id == PA.supplier_id).where(PA.store_id == s.id)
    if kind: q = q.where(PA.kind == kind)
    if supplier: q = q.where(PA.supplier_id == supplier)
    return q.order_by(PA.at.desc(), PA.id.desc())

@router.get("/shop/stores/{sid}/supply/papers")
def papers(sid: str, kind: Literal["", "order", "goods", "bill", "paid", "fault"] = "", supplier: str = Query("", max_length=40), cursor: str = Query("", max_length=8), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _store(db, u, sid, MONEY); off = int(cursor) if cursor.isdigit() else 0; rows = db.execute(_history(s, kind, supplier).offset(off).limit(31)).all(); paid_ = _paid(db, [o.id for o, _ in rows if o.kind == "bill"]); ends = {o.id: PK.ending(db, o.file_id) for o, _ in rows if o.file_id}
    out = {"items": [{**_paper(o, paid_.get(o.id)), "supplierName": n, "fileKind": ends.get(o.id)} for o, n in rows[:30]], "next": str(off + 30) if len(rows) > 30 else None}; db.commit(); return out

@router.get("/shop/stores/{sid}/supply/papers.csv")
def papers_file(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .csv_safe import sheet
    s = _store(db, u, sid, MONEY); rows = [["Date", "What", "Supplier", "Number", "Amount in rupees", "State", "Lines", "Note"]]
    for o, n in db.execute(_history(s).limit(10_000)): p = _paper(o); rows.append([_day(o.at).isoformat(), KINDS[o.kind], n, o.number or o.id, "" if o.amount is None else f"{o.amount / 100:.2f}", o.state, "; ".join(f"{l.get('name') or l['sku']} {PY.amount(l['qty'], l['unit']) if l.get('item') else l['qty']}" for l in p["lines"]) or FAULTS.get(p.get("what") or "", "") or HOW.get(p.get("how") or "", ""), o.note])
    db.commit(); return Response("\ufeff" + sheet(rows), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="suppliers.csv"', "Cache-Control": "no-store"})

@router.get("/shop/stores/{sid}/supply/papers/{i}/file")
def paper_file(sid: str, i: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _store(db, u, sid, MONEY); o = _mine(db, s, i)
    if not o.file_id: raise HTTPException(404, "This paper has no photo")
    out = PK.answer(db, o.file_id, o.id); db.commit(); return out

def erase(db: Session, uid: str) -> None:
    """The owner of a store leaves: suppliers, papers and their files go. Somebody who worked there: the papers stay without the name (routes_trust.DETACH)."""
    own = list(db.scalars(select(S.ShopStore.id).where(S.ShopStore.owner_id == uid))); no = {"synchronize_session": False}
    if not own: return
    for f in db.scalars(select(PA.file_id).where(PA.store_id.in_(own), PA.file_id.is_not(None))): PK.drop(db, f)
    db.flush(); db.execute(delete(PA).where(PA.store_id.in_(own)), execution_options=no); db.execute(delete(SP).where(SP.store_id.in_(own)), execution_options=no); db.execute(delete(M.KV).where(M.KV.ns == NS, M.KV.key.in_(own)), execution_options=no)


# ---------------------------------------------------------------- goods that come back
def _problem(db: Session, u: M.User, sid: str, pid: str, rid: str):
    s = B.store_of(db, u, sid, ("orders", "help")); B.need(db, u, "shopReturnPickup", s)
    p = db.get(S.ShopOrderPart, pid); r = db.get(S.ShopProblem, rid)
    if not p or p.store_id != s.id or not r or r.part_id != p.id: raise HTTPException(404, "Not found")
    if r.state != "agreed" or not r.line_id: raise HTTPException(409, "Agree to the return of one product first")
    return s, p, r

def return_of(db: Session, rid: str) -> dict | None:
    """For the order pages: how the product comes back and whether it came."""
    x = db.get(M.KV, (BACK, rid)); return x.value if x else None

class PickupIn(BaseModel): how: Literal["buyer_brings", "store_collects", "courier"]; when: int | None = Field(None, ge=0)

@router.post("/shop/stores/{sid}/orders/{pid}/problem/{rid}/pickup")
def pickup(sid: str, pid: str, rid: str, b: PickupIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    s, p, r = _problem(db, u, sid, pid, rid); x = db.get(M.KV, (BACK, rid), with_for_update=True)
    if x and x.value.get("came"): raise HTTPException(409, "The product is back already")
    v = {"how": b.how, "when": b.when, "at": M.now_ms(), "came": None}
    if x: x.value = v
    else: db.add(M.KV(ns=BACK, key=rid, value=v))
    o = db.get(S.ShopOrder, p.order_id); words = {"buyer_brings": "Please bring the product to the store", "store_collects": "The store will collect the product from you", "courier": "A courier will collect the product from you"}[b.how]
    B.tell(db, o.buyer_id, "Your return", f"{o.number}: {words}", "ShopOrder", o.id); audit(db, u.handle, "shop.return.pickup", f"{rid} {b.how}"); db.commit(); return v

class CameIn(BaseModel): fine: bool; note: str = Field("", max_length=200); key: str = Field(pattern=KEY)

@router.post("/shop/stores/{sid}/orders/{pid}/problem/{rid}/received")
def received(sid: str, pid: str, rid: str, b: CameIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    s, p, r = _problem(db, u, sid, pid, rid); x = db.get(M.KV, (BACK, rid), with_for_update=True)
    if x and x.value.get("came"): return x.value      # once
    ln = db.get(S.ShopOrderLine, r.line_id); it = db.get(S.ShopItem, ln.product_id) if ln else None
    if b.fine and it: K.add(db, s, it.product_id, ln.variant_id or "", ln.qty, "back", f"ret:{rid}", u.id, "returned by the buyer")
    v = {**(x.value if x else {"how": None, "when": None, "at": M.now_ms()}), "came": M.now_ms(), "fine": b.fine, "note": b.note.strip()}
    if x: x.value = v
    else: db.add(M.KV(ns=BACK, key=rid, value=v))
    o = db.get(S.ShopOrder, p.order_id); B.tell(db, o.buyer_id, "Your return", f"{o.number}: the store has the product back", "ShopOrder", o.id)
    audit(db, u.handle, "shop.return.came", f"{rid} {b.fine}"); db.commit(); return v
