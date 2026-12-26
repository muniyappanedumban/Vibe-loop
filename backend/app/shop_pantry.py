"""What a store cooks and works with (owner 27 Dec, audit 37; shopPantry, OFF): ingredients with a unit, batches with an end date, a low notice, waste with its reason and cost, a count
by hand, and what one dish needs. Stock of products that are sold as they are stays in shop_stock.py.
Quantities are whole thousandths of the unit (1.5 kg = 1500), money is paise per one unit. Nothing here promises an exact number: a buyer only ever sees "Sold out", never how much is left, and
the store sees when it last counted.
The store chooses (settings["pantry"]["mode"]): "hand" (nothing happens by itself) or "linked": an accepted order uses the ingredients once, a cancelled one gives them back once, and a dish
turns itself off while one of its counted ingredients isn't enough for one more.
  GET    /shop/stores/{sid}/pantry?q=&low=                 the list, the choice, what ends soon                                        (stock)
  PUT    /shop/stores/{sid}/pantry/settings                {mode, endDays, countDays}                                                  (manager)
  POST   /shop/stores/{sid}/pantry                         {name, unit, qty?, low?, price?, supplierId?, key}                          (stock)
  GET    /shop/stores/{sid}/pantry/waste?days=             what was thrown away: by reason, by ingredient, what it cost                (stock, accounts)
  GET    /shop/stores/{sid}/pantry/dishes · PUT .../dishes/{pid} {parts: [{itemId, qty}]}     what one dish needs                      (stock, products)
  GET · PATCH · DELETE /shop/stores/{sid}/pantry/{iid}     one ingredient with its batches and every change
  POST   /shop/stores/{sid}/pantry/{iid}/moves             {kind: in|wasted|counted, qty, cost?, why?, note?, endsOn?, key}            (stock)"""
from datetime import date, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from . import models as M, models_food as F, models_shop as S, shop_admin as SA, shop_base as B, shop_orders as OR
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import insert_once, kv_lock
from .ratelimit import write_limit
from .security import audit, current_user
from .shop_money import half_up

PART, DAY_NS, MOST = "shopPantry", "shoppantryday", 500
SA.PARTS.setdefault(PART, ("Ingredients", "A store keeps its ingredients, their end dates and waste. By the store's choice a dish turns itself off when one runs out.", "Who sells"))
BASE["features"].setdefault(PART, False); META.setdefault(PART, ("core", "vibeloop15", "normal", [SA.MASTER]))
router = APIRouter(tags=["shop-pantry"]); WRITE = write_limit("shop"); I, MV, PT = F.PantryItem, F.PantryMove, F.PantryPart
UNITS = ("kg", "g", "l", "ml", "piece", "pack"); KEY = r"^[A-Za-z0-9_-]{8,40}$"
WHY = {"spoiled": "Spoiled", "ended": "Past its date", "burnt": "Burnt or cooked wrong", "dropped": "Dropped or spilt", "returned": "Came back from a customer", "other": "Something else"}
TOP = 10 ** 12


def _need(db: Session, u: M.User, sid: str, role: str | tuple = "stock", lock: bool = False) -> S.ShopStore:
    s = B.store_of(db, u, sid[:40], role, lock=lock); B.need(db, u, PART, s); return s

def choice(s: S.ShopStore) -> dict:
    v = (s.settings or {}).get("pantry") or {}; return {"mode": "linked" if v.get("mode") == "linked" else "hand", "endDays": v.get("endDays"), "countDays": v.get("countDays")}

def today() -> date: return datetime.fromtimestamp(M.now_ms() / 1000, B.IST).date()

def amount(n: int, unit: str) -> str:
    """1500 kg-thousandths -> "1.5 kg"."""
    t = f"{n / 1000:.3f}".rstrip("0").rstrip("."); return f"{t} {unit}"

def cost_of(price: int | None, qty: int) -> int | None: return None if price is None else half_up(price * qty, 1000)

def _item(db: Session, s: S.ShopStore, iid: str, lock: bool = False) -> F.PantryItem:
    r = db.get(I, iid[:40], with_for_update=lock, populate_existing=lock)
    if not r or r.store_id != s.id or r.state != "on": raise HTTPException(404, "Not on your list any more")
    return r

def _supplier(db: Session, s: S.ShopStore, x: str | None) -> str | None:
    if not x: return None
    r = db.get(F.Supplier, x)
    if not r or r.store_id != s.id or r.state != "on": raise HTTPException(404, "Add this supplier first")
    return r.id


# ---------------------------------------------------------------- changes
def _low(db: Session, s: S.ShopStore, r: F.PantryItem) -> None:
    """Told once when it passes the store's own mark; again only after it was above it."""
    if r.low is None or r.qty > r.low: r.told_at = None; return
    if r.told_at or r.counted_at is None: return
    r.told_at = M.now_ms()
    for uid in B.people_of(db, s, "stock"): B.tell(db, uid, "An ingredient runs low", f"{r.name}: {amount(r.qty, r.unit)} left, as far as it was counted", "ShopStorePantry", s.id)

def change(db: Session, s: S.ShopStore, r: F.PantryItem, kind: str, qty: int, key: str, by: str | None, *, cost: int | None = None, why: str = "", ends: date | None = None, ref: str = "") -> bool:
    """One line in the book and the new number. The caller holds the item's row. qty with its sign; "counted": the number itself. False: this key was there already."""
    diff = qty - r.qty if kind == "counted" else qty; now = M.now_ms()
    if not insert_once(db, MV, id=M.nid("pmv"), store_id=s.id, item_id=r.id, kind=kind, qty=diff, left=r.qty + diff, cost=cost, why=why[:120], ends_on=ends, ref=ref[:60], key=key[:80], by_id=by, at=now): return False
    if kind == "in" and cost is not None and qty:      # what one unit costs now: the old stock and the new one together
        old = r.qty if r.price is not None else 0; r.price = half_up((cost_of(r.price, old) or 0) * 1000 + cost * 1000, old + qty)
    r.qty += diff
    if kind == "counted": r.counted_at = now
    elif kind == "in" and r.counted_at is None and r.qty == qty: r.counted_at = now      # the first goods on an empty shelf are a count too
    db.flush(); _low(db, s, r); return True


# ---------------------------------------------------------------- batches
def batches(ins: list[tuple[date, int]], left: int) -> list[dict]:
    """What is still there of each delivery with an end date, when what ends first is used first. ins: (end date, quantity), any order. Goods without a date are not in it: nothing is said about them."""
    out = []
    for ends, q in sorted(ins, reverse=True):
        if left <= 0: break
        n = min(q, left); left -= n
        if out and out[-1]["ends"] == ends: out[-1]["qty"] += n
        else: out.append({"ends": ends, "qty": n})
    return out[::-1]

def _ins(db: Session, ids: list[str]) -> dict[str, list]:
    """The deliveries that can still be on the shelf: since the item last was at zero is more than enough; 400 days at most."""
    got: dict[str, list] = {}
    if ids:
        for i, e, q in db.execute(select(MV.item_id, MV.ends_on, MV.qty).where(MV.item_id.in_(ids), MV.kind == "in", MV.ends_on.is_not(None), MV.at > M.now_ms() - 400 * B.DAY)): got.setdefault(i, []).append((e, q))
    return got


# ---------------------------------------------------------------- shapes
def view(r: F.PantryItem, ins: list, v: dict) -> dict:
    b = batches(ins, r.qty); day = today(); old = r.counted_at is None or bool(v["countDays"] and r.counted_at < M.now_ms() - v["countDays"] * B.DAY)
    return {"id": r.id, "name": r.name, "unit": r.unit, "qty": r.qty, "low": r.low, "price": r.price, "supplierId": r.supplier_id, "countedAt": r.counted_at, "countAgain": old, "isLow": r.low is not None and r.qty <= r.low,
            "batches": [{"ends": x["ends"].isoformat(), "qty": x["qty"], "over": x["ends"] < day, "soon": v["endDays"] is not None and x["ends"] <= day + timedelta(days=v["endDays"])} for x in b]}

def _all(db: Session, s: S.ShopStore, q: str = "", low: bool = False) -> list[dict]:
    w = [I.store_id == s.id, I.state == "on"]
    if q: w.append(I.name.icontains(q, autoescape=True))
    if low: w += [I.low.is_not(None), I.qty <= I.low]
    rows = list(db.scalars(select(I).where(*w).order_by(func.lower(I.name)).limit(MOST))); ins = _ins(db, [r.id for r in rows]); v = choice(s); return [view(r, ins.get(r.id, []), v) for r in rows]


@router.get("/shop/stores/{sid}/pantry")
def listed(sid: str, q: str = Query("", max_length=60), low: bool = False, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _need(db, u, sid, ("stock", "products", "orders")); return {"items": _all(db, s, q.strip(), low), **choice(s), "units": UNITS, "reasons": [{"id": k, "name": n} for k, n in WHY.items()], "mayChoose": B.role_in(db, u, s) in ("owner", "manager")}


class SettingsIn(BaseModel): mode: Literal["hand", "linked"]; endDays: int | None = Field(None, ge=0, le=365); countDays: int | None = Field(None, ge=1, le=365)
@router.put("/shop/stores/{sid}/pantry/settings")
def put_settings(sid: str, b: SettingsIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = _need(db, u, sid, "manager", lock=True); s.settings = {**(s.settings or {}), "pantry": b.model_dump()}; audit(db, u.handle, "shop.pantry.settings", f"{s.id} {b.mode}"); db.commit(); return choice(s)


class NewIn(BaseModel):
    name: str = Field(min_length=2, max_length=80); unit: Literal["kg", "g", "l", "ml", "piece", "pack"]; qty: int | None = Field(None, ge=0, le=TOP); low: int | None = Field(None, ge=0, le=TOP); price: int | None = Field(None, ge=0, le=10**10)
    supplierId: str | None = Field(None, max_length=40); key: str = Field(pattern=KEY)
@router.post("/shop/stores/{sid}/pantry")
def new(sid: str, b: NewIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = _need(db, u, sid, lock=True); key = f"new:{b.key}"; name = " ".join(b.name.split())
    if old := db.scalar(select(MV).where(MV.store_id == s.id, MV.key == key)): return view(db.get(I, old.item_id), [], choice(s))      # the same key again
    if len(name) < 2: raise HTTPException(422, "Give it a name")
    if (db.scalar(select(func.count()).select_from(I).where(I.store_id == s.id, I.state == "on")) or 0) >= MOST: raise HTTPException(409, f"The list holds {MOST} ingredients")
    r = I(store_id=s.id, name=name, unit=b.unit, qty=0, low=b.low, price=b.price, supplier_id=_supplier(db, s, b.supplierId))
    try:
        with db.begin_nested(): db.add(r); db.flush()
    except IntegrityError: raise HTTPException(409, f"{name} is on your list already") from None
    change(db, s, r, "counted" if b.qty is not None else "new", b.qty or 0, key, u.id); audit(db, u.handle, "shop.pantry.new", r.id); db.commit(); return view(r, [], choice(s))


# ---------------------------------------------------------------- waste
@router.get("/shop/stores/{sid}/pantry/waste")
def waste(sid: str, days: int = Query(30, ge=1, le=366), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What it cost is only added up where a price was written; how many lines have none is said."""
    s = _need(db, u, sid, ("stock", "accounts")); w = (MV.store_id == s.id, MV.kind == "wasted", MV.at >= M.now_ms() - days * B.DAY); word = func.split_part(MV.why, ":", 1)
    why = [{"id": k, "name": WHY.get(k, k), "times": n, "cost": int(c or 0) if n > no else None} for k, n, c, no in db.execute(select(word, func.count(), func.sum(MV.cost), func.count().filter(MV.cost.is_(None))).where(*w).group_by(word).order_by(func.count().desc()))]
    items = [{"id": i, "name": n, "qty": -int(q), "unit": un, "cost": None if c is None else int(c)} for i, n, un, q, c in db.execute(select(I.id, I.name, I.unit, func.sum(MV.qty), func.sum(MV.cost)).join(I, I.id == MV.item_id).where(*w).group_by(I.id, I.name, I.unit).order_by(func.sum(MV.cost).desc().nulls_last(), I.name).limit(100))]
    total, none = db.execute(select(func.sum(MV.cost), func.count().filter(MV.cost.is_(None))).where(*w)).one(); return {"days": days, "cost": None if total is None else int(total), "withoutPrice": none, "why": why, "items": items}


# ---------------------------------------------------------------- what a dish needs
def _dishes(db: Session, s: S.ShopStore, only: str | None = None) -> list[dict]:
    q = select(S.ShopItem.product_id, M.Product.title, S.ShopItem.state).join(M.Product, M.Product.id == S.ShopItem.product_id).where(S.ShopItem.store_id == s.id, S.ShopItem.state.in_(("live", "hidden", "waiting")))
    rows = db.execute((q.where(S.ShopItem.product_id == only) if only else q).order_by(M.Product.title).limit(1000)).all(); parts: dict[str, list] = {}
    for p, i in db.execute(select(PT, I).join(I, I.id == PT.item_id).where(PT.store_id == s.id, PT.product_id.in_([r[0] for r in rows])).order_by(I.name)): parts.setdefault(p.product_id, []).append((p, i))
    linked = choice(s)["mode"] == "linked"
    return [{"id": pid, "name": t, "state": st, "parts": [{"itemId": i.id, "name": i.name, "unit": i.unit, "qty": p.qty, "short": i.counted_at is not None and i.qty < p.qty} for p, i in parts.get(pid, [])], "off": linked and any(i.counted_at is not None and i.qty < p.qty for p, i in parts.get(pid, []))} for pid, t, st in rows]

@router.get("/shop/stores/{sid}/pantry/dishes")
def dishes(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): s = _need(db, u, sid, ("stock", "products", "orders")); return {"items": _dishes(db, s), **choice(s)}

class PartIn(BaseModel): itemId: str = Field(max_length=40); qty: int = Field(gt=0, le=10**9)
class PartsIn(BaseModel): parts: list[PartIn] = Field(max_length=40)
@router.put("/shop/stores/{sid}/pantry/dishes/{pid}")
def put_dish(sid: str, pid: str, b: PartsIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = _need(db, u, sid, ("stock", "products"), lock=True); i = db.get(S.ShopItem, pid[:40])
    if not i or i.store_id != s.id: raise HTTPException(404, "Not found")
    if i.combo: raise HTTPException(409, "A combo follows the dishes inside it. Write down what each of those needs")
    if len({x.itemId for x in b.parts}) != len(b.parts): raise HTTPException(422, "The same ingredient twice")
    for x in b.parts: _item(db, s, x.itemId)
    db.execute(delete(PT).where(PT.product_id == i.product_id)); db.add_all([PT(store_id=s.id, product_id=i.product_id, item_id=x.itemId, qty=x.qty) for x in b.parts]); audit(db, u.handle, "shop.pantry.dish", f"{s.id} {pid} {len(b.parts)}"); db.commit(); return _dishes(db, s, i.product_id)[0]


# ---------------------------------------------------------------- one ingredient
@router.get("/shop/stores/{sid}/pantry/{iid}")
def one(sid: str, iid: str, cursor: str = Query("", max_length=8), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _need(db, u, sid, ("stock", "products", "orders")); r = _item(db, s, iid); off = int(cursor) if cursor.isdigit() else 0
    ms = list(db.scalars(select(MV).where(MV.item_id == r.id).order_by(MV.at.desc(), MV.id.desc()).offset(off).limit(31)))
    used = [{"id": p, "name": t, "qty": q} for p, t, q in db.execute(select(PT.product_id, M.Product.title, PT.qty).join(M.Product, M.Product.id == PT.product_id).where(PT.item_id == r.id).order_by(M.Product.title))]
    return {**view(r, _ins(db, [r.id]).get(r.id, []), choice(s)), "dishes": used, "moves": [{"kind": m.kind, "qty": m.qty, "left": m.left, "cost": m.cost, "why": m.why, "ends": m.ends_on.isoformat() if m.ends_on else None, "at": m.at} for m in ms[:30]], "next": str(off + 30) if len(ms) > 30 else None}

class ItemPatch(BaseModel): name: str | None = Field(None, min_length=2, max_length=80); low: int | None = Field(None, ge=0, le=TOP); price: int | None = Field(None, ge=0, le=10**10); supplierId: str | None = Field(None, max_length=40)
@router.patch("/shop/stores/{sid}/pantry/{iid}")
def patch(sid: str, iid: str, b: ItemPatch, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = _need(db, u, sid); r = _item(db, s, iid, True); f = b.model_fields_set
    if "low" in f: r.low = b.low; r.told_at = None
    if "price" in f: r.price = b.price
    if "supplierId" in f: r.supplier_id = _supplier(db, s, b.supplierId)
    if b.name:
        try:
            with db.begin_nested(): r.name = " ".join(b.name.split()); db.flush()
        except IntegrityError: raise HTTPException(409, "This name is on your list already") from None
    _low(db, s, r); audit(db, u.handle, "shop.pantry.change", f"{r.id} {','.join(sorted(f))}"); db.commit(); return view(r, _ins(db, [r.id]).get(r.id, []), choice(s))

@router.delete("/shop/stores/{sid}/pantry/{iid}")
def remove(sid: str, iid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Off the list; what was written in its book stays."""
    s = _need(db, u, sid, "manager", lock=True); r = _item(db, s, iid, True)
    if n := list(db.scalars(select(M.Product.title).join(PT, PT.product_id == M.Product.id).where(PT.item_id == r.id).order_by(M.Product.title).limit(3))): raise HTTPException(409, f"Take it out of these dishes first: {', '.join(n)}")
    r.state = "gone"; audit(db, u.handle, "shop.pantry.remove", r.id); db.commit(); return {"ok": True}

class MoveIn(BaseModel):
    kind: Literal["in", "wasted", "counted"]; qty: int = Field(ge=0, le=TOP); cost: int | None = Field(None, ge=0, le=10**11); why: Literal["spoiled", "ended", "burnt", "dropped", "returned", "other"] | None = None
    note: str = Field("", max_length=100); endsOn: date | None = None; key: str = Field(pattern=KEY)
@router.post("/shop/stores/{sid}/pantry/{iid}/moves")
def move(sid: str, iid: str, b: MoveIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """in: goods came (cost: what all of it cost). wasted: thrown away, with a reason. counted: what is on the shelf now."""
    s = _need(db, u, sid); r = _item(db, s, iid, True); key = f"m:{b.key}"; v = choice(s)
    if db.scalar(select(MV.id).where(MV.store_id == s.id, MV.key == key)): return view(r, _ins(db, [r.id]).get(r.id, []), v)
    if b.kind != "counted" and not b.qty: raise HTTPException(422, "How much?")
    if b.kind == "wasted":
        if not b.why: raise HTTPException(422, "Why was it thrown away?")
        if b.qty > r.qty: raise HTTPException(409, f"Your list says {amount(r.qty, r.unit)}. Count it first")
    note = " ".join(b.note.split()); why = f"{b.why}{': ' + note if note else ''}" if b.kind == "wasted" else note
    change(db, s, r, b.kind, -b.qty if b.kind == "wasted" else b.qty, key, u.id, cost=cost_of(r.price, b.qty) if b.kind == "wasted" else b.cost if b.kind == "in" else None, why=why, ends=b.endsOn if b.kind == "in" else None)
    audit(db, u.handle, f"shop.pantry.{b.kind}", f"{r.id} {b.qty}"); db.commit(); return view(r, _ins(db, [r.id]).get(r.id, []), v)


# ---------------------------------------------------------------- orders
def _use(db: Session, p: S.ShopOrderPart, s: S.ShopStore) -> None:
    need: dict[str, int] = {}; many: dict[str, int] = {}
    for l in db.scalars(select(S.ShopOrderLine).where(S.ShopOrderLine.part_id == p.id)):
        for pid, q in [(c["productId"], c["qty"] * l.qty) for c in l.combo] if l.combo else [(l.product_id, l.qty)]: many[pid] = many.get(pid, 0) + q
    for x in db.scalars(select(PT).where(PT.product_id.in_(many), PT.store_id == s.id)): need[x.item_id] = need.get(x.item_id, 0) + x.qty * many[x.product_id]
    if not need: return
    short = []
    for r in db.scalars(select(I).where(I.id.in_(need), I.state == "on").order_by(I.id).with_for_update().execution_options(populate_existing=True)).all():      # always in the same order: two orders never wait for each other
        n = min(need[r.id], r.qty)      # never below nothing: what the list didn't have is said to the store
        if change(db, s, r, "used", -n, f"use:{p.id}:{r.id}", None, cost=cost_of(r.price, n), ref=p.id) and n < need[r.id] and r.counted_at is not None: short.append(r.name)
    if short:
        for uid in B.people_of(db, s, "stock"): B.tell(db, uid, "Count your ingredients", f"An order needs more than your list says: {', '.join(short)[:200]}", "ShopStorePantry", s.id)

def _back(db: Session, p: S.ShopOrderPart, s: S.ShopStore, frm: str) -> None:
    """Whatever this order used, once; also when the part was switched off meanwhile."""
    used = {m.item_id: m for m in db.scalars(select(MV).where(MV.store_id == s.id, MV.ref == p.id, MV.kind == "used"))}
    for r in db.scalars(select(I).where(I.id.in_(used)).order_by(I.id).with_for_update().execution_options(populate_existing=True)).all() if used else ():
        m = used[r.id]
        if m.qty: change(db, s, r, "back", -m.qty, f"back:{m.id}", None, why="" if frm in ("placed", "accepted") else "Cancelled after packing. If it was used, write it as waste", ref=p.id)

def on_move(db: Session, o: S.ShopOrder, p: S.ShopOrderPart, frm: str, to: str) -> None:
    if to not in ("accepted", "refused", "cancelled") or o.way == "outside": return
    s = db.get(S.ShopStore, p.store_id)
    if to != "accepted": _back(db, p, s, frm)
    elif frm == "placed" and choice(s)["mode"] == "linked" and SA.live(db, PART) and SA.open_at(db, PART, s.state_code or None, s.district or None, s.id): _use(db, p, s)
OR.ON_MOVE.append(on_move)


# ---------------------------------------------------------------- what a buyer can order
def makes(db: Session, ids) -> dict[str, int]:
    """product -> how many the counted ingredients are enough for. Only products with a list of what they need; an ingredient nobody ever counted says nothing."""
    ids = list(ids)
    return {p: int(n) for p, n in db.execute(select(PT.product_id, func.min(func.div(I.qty, PT.qty))).join(I, I.id == PT.item_id).where(PT.product_id.in_(ids), I.state == "on", I.counted_at.is_not(None)).group_by(PT.product_id))} if ids else {}

def room(look, i: S.ShopItem, parts: list[tuple[str, str, int]]) -> int | None:
    """For shop_view.Look: how many of this can still be made, None = nothing is known or the store does it by hand. Asked once for a page."""
    s = getattr(look, "_fstore", {}).get(i.product_id) or look.db.get(S.ShopStore, i.store_id)
    if not s or choice(s)["mode"] != "linked" or not look.on(PART, s): return None
    have = look.__dict__.setdefault("_makes", {})
    if {p for p, _, _ in parts} - set(have):
        want = {*(p for p, _, _ in parts), *(p for p, x in getattr(look, "_fstore", {}).items() if choice(x)["mode"] == "linked")} - set(have); got = makes(look.db, want); have |= {p: got.get(p) for p in want}
    ns = [have[p] // q for p, _, q in parts if have.get(p) is not None]; return min(ns) if ns else None


# ---------------------------------------------------------------- the clock and leaving
def sweep(db: Session) -> int:
    """Once in a morning: what ends within the days the store chose, and what is past its date. The store that chose no days hears nothing."""
    from .config_resolver import resolve
    if not 8 <= datetime.fromtimestamp(M.now_ms() / 1000, B.IST).hour < 12 or resolve(db, None, narrow=False)["features"].get(PART) is not True: return 0
    day, n = today(), 0
    for sid in list(db.scalars(select(MV.store_id).where(MV.ends_on.is_not(None), MV.ends_on >= day - timedelta(days=30), MV.ends_on <= day + timedelta(days=365)).distinct())):
        s = db.get(S.ShopStore, sid); v = choice(s)
        if v["endDays"] is None or s.state not in ("open", "paused") or not SA.open_at(db, PART, s.state_code or None, s.district or None, s.id): continue
        r = kv_lock(db, DAY_NS, sid, {})
        if (r.value or {}).get("day") == day.isoformat(): db.rollback(); continue
        r.value = {"day": day.isoformat()}; soon = [f"{x['name']} {amount(b['qty'], x['unit'])} ({b['ends']})" for x in _all(db, s) for b in x["batches"] if b["soon"] or b["over"]]
        if soon:
            n += 1
            for uid in B.people_of(db, s, "stock"): B.tell(db, uid, "Ingredients that end soon", ", ".join(soon[:5]) + (f" and {len(soon) - 5} more" if len(soon) > 5 else ""), "ShopStorePantry", s.id)
        db.commit()
    return n

def erase(db: Session, uid: str) -> None:
    """The owner of a store leaves: its lists go. Somebody who worked there: the lines stay without the name (routes_trust.DETACH)."""
    own = select(S.ShopStore.id).where(S.ShopStore.owner_id == uid); no = {"synchronize_session": False}
    db.execute(delete(PT).where(PT.store_id.in_(own)), execution_options=no); db.execute(delete(MV).where(MV.store_id.in_(own)), execution_options=no); db.execute(delete(I).where(I.store_id.in_(own)), execution_options=no)
    db.execute(delete(M.KV).where(M.KV.ns == DAY_NS, M.KV.key.in_(own)), execution_options=no)
