"""A test store (owner's list of 27 Dec, section 4: "Restricted test mode"; storeTrial, OFF). Staff open it for a store that isn't open yet; the store's own people and the persons staff named try
the way of an order, from "new" to "delivered".

A test order is no order. It is one row in KV (shoptrial), never in shop_orders: so it can't hold stock, ask for money, reach a delivery person, a bill, the books, points or a report, and nobody else
can see it. The store itself stays closed (shop_view.visible asks for "open"). When the store opens, or the days are over, the test and its orders go away.
settings.trial of the store: {until, people: [user ids], at}."""
import hashlib
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_view as V
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import current_user

PART, NS = "storeTrial", "shoptrial"; router = APIRouter(tags=["shop"]); WRITE = write_limit("shop"); ST, I = S.ShopStore, S.ShopItem
SA.PARTS.setdefault(PART, ("Test store", "Staff let a store that isn't open yet try test orders with people they name. No money, no stock, no report.", "Who sells"))
BASE["features"].setdefault(PART, False); META.setdefault(PART, ("core", "vibeloop14", "normal", [SA.MASTER]))
BEFORE = ("draft", "waiting", "refused"); PEOPLE, MOST, LONG = 10, 60, 60      # named persons, test orders of one store, days
NEXT = {"placed": ("accepted", "refused"), "accepted": ("packed", "cancelled"), "packed": ("picked_up", "delivered"), "picked_up": ("delivered",)}
STEP = {"accept": "accepted", "refuse": "refused", "packed": "packed", "picked_up": "picked_up", "delivered": "delivered", "cancel": "cancelled"}

def trial(s: S.ShopStore) -> dict | None:
    """The test that runs now, or None."""
    t = B.choices(s).get("trial"); return t if isinstance(t, dict) and s.state in BEFORE and t.get("until", 0) > M.now_ms() else None
def stop(db: Session, s: S.ShopStore) -> None:
    if "trial" in (s.settings or {}): s.settings = {k: v for k, v in s.settings.items() if k != "trial"}
    db.execute(delete(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"{s.id}:", autoescape=True)), execution_options={"synchronize_session": False})


# ---------------------------------------------------------------- staff
def buttons(db: Session, s: S.ShopStore) -> list[dict]:
    if not SA.live(db, PART) or s.state not in BEFORE: return []
    from .shop_paper_rules import _f
    t = trial(s); return [{"key": "trial", "name": "Change the test" if t else "Let it try test orders", "fields": [_f("days", "For how many days", "number", True, f"1 to {LONG}", 7), _f("people", "Who may order, besides the store's own people", note=f"Names with @ and a comma, at most {PEOPLE}", value=", ".join(_names(db, t["people"])) if t else None)]}, *([{"key": "trial_end", "name": "End the test"}] if t else [])]
def _names(db: Session, ids: list[str]) -> list[str]: return list(db.scalars(select(M.User.handle).where(M.User.id.in_(ids)).order_by(M.User.handle))) if ids else []
def facts(db: Session, s: S.ShopStore) -> list[list]:
    t = trial(s) if SA.live(db, PART) else None
    if not t: return []
    n = db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"{s.id}:", autoescape=True))); return [["Test until", "Test orders only, no money", {"at": t["until"]}], ["Test orders so far", "", n], ["Who may order besides the store", "", ", ".join(_names(db, t["people"])) or "nobody"]]

def act(db: Session, s: S.ShopStore, action: str, v: dict) -> dict:
    if s.state not in BEFORE: raise HTTPException(409, "Only a store that isn't open can be tested")
    if action == "trial_end": stop(db, s); B.tell(db, s.owner_id, "The test of your store ended", s.name, "ShopStoreHome", s.id); return {"said": "The test ended, its orders are gone"}
    d = v.get("days")
    if isinstance(d, bool) or not isinstance(d, int) or not 1 <= d <= LONG: raise HTTPException(422, f"Days: 1 to {LONG}")
    want = list(dict.fromkeys("@" + x.strip().lstrip("@").lower() for x in str(v.get("people") or "").split(",") if x.strip().lstrip("@")))
    if len(want) > PEOPLE: raise HTTPException(422, f"At most {PEOPLE} people")
    got = {u.handle.lower(): u.id for u in db.scalars(select(M.User).where(func.lower(M.User.handle).in_(want), M.User.suspended.is_(False), M.User.settings["deletedAt"].as_string().is_(None)))} if want else {}
    if bad := [x for x in want if x not in got]: raise HTTPException(422, f"Nobody is called {bad[0][:40]}")
    new = [i for i in got.values() if i not in (B.choices(s).get("trial") or {}).get("people", [])]; now = M.now_ms(); s.settings = {**(s.settings or {}), "trial": {"until": now + d * B.DAY, "people": list(got.values()), "at": now}}
    B.tell(db, s.owner_id, "You can test your store", f"{s.name}: try test orders for {d} days. No money moves.", "ShopTrial", s.id)
    for i in new:
        if i != s.owner_id: B.tell(db, i, "You can test a store", f"{s.name}: test orders only. No money moves and nothing is delivered.", "ShopTrial", s.id)
    return {"said": "The test runs. The store stays closed for everybody else"}

def on_store(db: Session, s: S.ShopStore, action: str) -> None:
    if action in ("yes", "free") and s.state == "open": stop(db, s)      # from now on real orders only
def sweep(db: Session) -> None:
    """Tests that are over: their orders go."""
    until = ST.settings["trial"]["until"].as_string()
    for i in list(db.scalars(select(ST.id).where(until.is_not(None)).limit(500))):
        s = db.get(ST, i, with_for_update=True, populate_existing=True)
        if s and not trial(s): stop(db, s)
        db.commit()
def left(db: Session, uid: str) -> None:
    """Somebody who may test leaves (shop_erase). Their own test orders go with erase_extra; a store of theirs loses its test here."""
    for s in db.scalars(select(ST).where(ST.settings["trial"]["people"].as_string().contains(uid, autoescape=True)).with_for_update()): t = s.settings["trial"]; s.settings = {**s.settings, "trial": {**t, "people": [x for x in t["people"] if x != uid]}}
    for i in db.scalars(select(ST.id).where(ST.owner_id == uid)): db.execute(delete(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"{i}:", autoescape=True)), execution_options={"synchronize_session": False})


# ---------------------------------------------------------------- the store's people and the testers
def _store(db: Session, u: M.User, sid: str, lock: bool = False) -> tuple[S.ShopStore, dict, bool]:
    """The same 404 for a store that isn't there, isn't tested, or isn't this person's to test."""
    s = db.get(ST, sid, with_for_update=True, populate_existing=True) if lock else db.get(ST, sid); t = trial(s) if s else None; works = bool(t and B.role_in(db, u, s) in ("owner", "manager", "orders"))
    if not t or not B.on(db, u, PART, s) or not (works or (u.id in t["people"] and not B.seller_gone(db, u, s))): raise HTTPException(404, "Not found")
    return s, t, works
def _rows(db: Session, sid: str) -> list[M.KV]: return sorted(db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"{sid}:", autoescape=True))), key=lambda r: -r.value["at"])
def _json(r: M.KV, u: M.User, works: bool, names: dict) -> dict:
    v = r.value; can = [k for k, to in STEP.items() if works and to in _next(v) and to != "cancelled"] + (["cancel"] if v["by"] == u.id and v["state"] in ("placed", "accepted") else [])
    return {"id": r.key.split(":")[1], "number": v["number"], "state": v["state"], "way": v["way"], "lines": v["lines"], "total": v["total"], "note": v["note"], "at": v["at"], "steps": v["steps"], "who": names.get(v["by"], ""), "mine": v["by"] == u.id, "next": can, "test": True}
def _next(v: dict) -> tuple:
    to = NEXT.get(v["state"], ()); return tuple(x for x in to if v["state"] != "packed" or x == ("delivered" if v["way"] == "collect" else "picked_up"))
def _who(db: Session, rows: list[M.KV]) -> dict: return dict(db.execute(select(M.User.id, M.User.name).where(M.User.id.in_({r.value["by"] for r in rows}))).all()) if rows else {}

@router.get("/shop/trials")
def trials(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The test stores this person may use."""
    B.need(db, u, PART); out = []
    for s in db.scalars(select(ST).where(ST.settings["trial"]["until"].as_string().is_not(None), ST.state.in_(BEFORE)).order_by(ST.name, ST.id).limit(500)):
        t = trial(s)
        if t and (B.role_in(db, u, s) in ("owner", "manager", "orders") or (u.id in t["people"] and not B.seller_gone(db, u, s))) and B.on(db, u, PART, s): out.append({"id": s.id, "name": s.name, "logo": s.logo, "until": t["until"]})
    return {"items": out}

@router.get("/shop/trials/{sid}")
def one(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s, t, works = _store(db, u, sid); rows = db.execute(V.base().where(I.store_id == sid, I.state.in_(("draft", "waiting", "live"))).order_by(I.at.desc(), I.product_id).limit(100)).all(); L = V.Look(db, u).load(rows); have = [r for r in _rows(db, sid) if works or r.value["by"] == u.id]; who = _who(db, have)
    items = [{"id": p.id, "name": p.title, "picture": (i.pictures or [None])[0], "price": L.price(i, p), "sizes": [{"id": v.id, "name": v.name, "price": L.price(i, p, v)} for v in L.sizes(p.id)]} for i, p, _ in rows if not i.age18 or _adult(u)]
    return {"id": s.id, "name": s.name, "logo": s.logo, "until": t["until"], "works": works, "ways": [{"id": w, "name": B.NAMES[w]} for w in s.services or [] if w in B.NAMES], "products": items, "orders": [_json(r, u, works, who) for r in have]}
def _adult(u: M.User) -> bool:
    from .adult import is_known_adult
    return is_known_adult(u)

class Line(BaseModel): productId: str = Field(max_length=40); variantId: str | None = Field(None, max_length=40); qty: int = Field(ge=1, le=99)
class OrderIn(BaseModel): key: str = Field(pattern=r"^[A-Za-z0-9_-]{8,60}$"); way: str = Field(max_length=12); lines: list[Line] = Field(min_length=1, max_length=20); note: str = Field("", max_length=200)

@router.post("/shop/trials/{sid}/orders")
def order(sid: str, b: OrderIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """The prices of the products as a buyer would see them. No fee, no tax bill, no payment: nothing is sold here."""
    s, _, works = _store(db, u, sid, lock=True); key = f"{sid}:tst_{hashlib.sha256(f'{u.id}:{b.key}'.encode()).hexdigest()[:20]}"
    if r := db.get(M.KV, (NS, key)): return _json(r, u, works, {u.id: u.name})      # the same tap again
    if b.way not in (s.services or []): raise HTTPException(422, "Choose how you get it")
    all_ = _rows(db, sid)
    if len(all_) >= MOST: raise HTTPException(409, f"A test has at most {MOST} orders. Ask LoopVib to start it again")
    ids = {x.productId for x in b.lines}; rows = db.execute(V.base().where(I.store_id == sid, I.product_id.in_(ids), I.state.in_(("draft", "waiting", "live")))).all(); L = V.Look(db, u).load(rows); at = {p.id: (i, p) for i, p, _ in rows}; lines = []
    for x in b.lines:
        i, p = at.get(x.productId, (None, None))
        if not i or (i.age18 and not _adult(u)): raise HTTPException(404, "This product isn't in the test")
        z = L.sizes(p.id); v = next((v for v in z if v.id == x.variantId), None)
        if (z or x.variantId) and not v: raise HTTPException(422, f"Choose a size: {p.title}")
        price = L.price(i, p, v, x.qty)
        if price is None: raise HTTPException(422, f"No price yet: {p.title}")
        lines.append({"productId": p.id, "name": p.title, "size": v.name if v else "", "qty": x.qty, "price": price})
    now = M.now_ms(); n = max((r.value["n"] for r in all_), default=0) + 1; r = kv_lock(db, NS, key); r.value = {"by": u.id, "n": n, "number": f"TEST-{n}", "state": "placed", "way": b.way, "lines": lines, "total": sum(x["price"] * x["qty"] for x in lines), "note": b.note.strip(), "at": now, "steps": [{"state": "placed", "at": now}]}
    for i in B.people_of(db, s, "orders"):
        if i != u.id: B.tell(db, i, "Test order", f"{s.name}, TEST-{n}. No money, nothing to deliver.", "ShopTrial", sid)
    db.flush(); out = _json(r, u, works, {u.id: u.name}); db.commit(); return out

@router.post("/shop/trials/{sid}/orders/{oid}/{step}")
def step(sid: str, oid: str, step: Literal["accept", "refuse", "packed", "picked_up", "delivered", "cancel"], u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s, _, works = _store(db, u, sid, lock=True); r = db.get(M.KV, (NS, f"{sid}:{oid[:40]}"), with_for_update=True, populate_existing=True); to = STEP[step]
    if not r or not (works or r.value["by"] == u.id): raise HTTPException(404, "Not found")
    v = r.value; who = _who(db, [r])
    if v["state"] == to: return _json(r, u, works, who)
    if step not in _json(r, u, works, who)["next"]: raise HTTPException(409, "This can't be done now")
    now = M.now_ms(); r.value = {**v, "state": to, "steps": [*v["steps"], {"state": to, "at": now}]}
    if v["by"] != u.id: B.tell(db, v["by"], "Test order", f"{s.name}, {v['number']}: {to.replace('_', ' ')}", "ShopTrial", sid)
    db.flush(); out = _json(r, u, works, who); db.commit(); return out
