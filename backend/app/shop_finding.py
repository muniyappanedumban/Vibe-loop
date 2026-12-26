"""Finding food (owner 27 Dec, sections 4 to 7 and 23; shopFoodFind, OFF). It adds to the shop's own search and "Shops near me"; there is no second search:
  /shop/near    food, open, way=collect|table, cuisine, veg, q       places with food, and places where an order can be collected
  /shop/search  cuisine, veg                                         dishes
  GET /shop/cuisines · GET/PUT /shop/stores/{id}/cuisines            the list is the admin's (desk "cuisines"); a store chooses up to five
The food mark is what the store said about a dish (its menu, else its answer to "Vegetarian?"). A dish without a mark is never called vegetarian: it is left out.
OFF: the questions above are refused, the lists are as they were, and what a store chose is kept."""
import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import String, and_, case, cast, exists, func, or_, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_view as V
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import audit, current_user

PART, LIST, MOST = "shopFoodFind", ("shop", "cuisines"), 5; router = APIRouter(tags=["shop"]); WRITE = write_limit("shop"); I, ST = S.ShopItem, S.ShopStore; ID = r"^[a-z0-9-]{0,30}$"
SA.PARTS.setdefault(PART, ("Finding food", "Places with food near a person, by cuisine, veg, open now, and where an order can be collected.", "Ways to buy"))
BASE["features"].setdefault(PART, False); META.setdefault(PART, ("core", "vibeloop13", "normal", [SA.MASTER, "shopNear"]))
# Starting names only; the admin changes, hides and adds.
START = ("South Indian", "North Indian", "Tamil", "Kerala", "Andhra", "Bengali", "Gujarati", "Punjabi", "Biryani", "Tiffin", "Sweets", "Bakery", "Snacks", "Juice and tea", "Chinese")
def slug(name: str) -> str: return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:30]

def rows(db: Session) -> list[dict]:
    r = db.get(M.KV, LIST); v = (r.value or {}).get("items") if r else None
    return v if isinstance(v, list) else [{"id": slug(n), "name": n, "on": True} for n in START]
def names(db: Session) -> dict[str, str]: return {x["id"]: x["name"] for x in rows(db) if x["on"]}
def chosen(s: ST) -> list[str]: return (s.settings or {}).get("cuisines") or []
def shown(db: Session, u: M.User, s: ST, have: dict | None = None) -> dict:
    """What a buyer reads next to a store; nothing while the part is off."""
    if have is None: have = names(db) if B.on(db, u, PART, s) else {}
    return {"cuisines": x} if (x := [have[i] for i in chosen(s) if i in have]) else {}


# ---------------------------------------------------------------- the questions of a search, as SQL
def need(db: Session, u: M.User, *asked) -> None:
    if any(asked): B.need(db, u, PART)
def _has(col, x: str): return func.coalesce(cast(col, String), "").like(f'%"{x}"%')
def cooks(cuisine: str): return _has(ST.settings["cuisines"], cuisine)
def mark():
    """veg, egg, nonveg or nothing: the menu's mark, then the product's own, then the answer to the kind's question."""
    from .shop_more import NS
    menu = select(M.KV.value["veg"].as_string()).where(M.KV.ns == NS, M.KV.key == I.product_id).correlate(I).scalar_subquery()
    said = case((_has(I.details, "Vegetarian"), "veg"), (_has(I.details, "Egg"), "egg"), (_has(I.details, "Not vegetarian"), "nonveg"))
    return func.coalesce(menu, case((I.diet == "vegan", "veg"), else_=I.diet), said)
def is_veg(veg: str): return mark() == veg
def _sells(*w): return exists(select(I.product_id).join(M.Product, M.Product.id == I.product_id).where(I.store_id == ST.id, I.state == "live", M.Product.active.is_(True), *w).correlate(ST))
def food(db: Session):
    from .routes_shop import kind_ids
    return or_(ST.kind.op("~*")("food|restaurant|cafe|bakery|kitchen"), func.coalesce(cast(ST.settings["cuisines"], String), "null").not_in(("null", "[]")), _sells(I.kind_id.in_([*kind_ids(db, "food"), *kind_ids(db, "meals")])))

def near_where(db: Session, food_only: bool, way: str, cuisine: str, veg: str, q: str) -> list:
    from .routes_shop import words
    w = []
    if food_only: w.append(food(db))
    if way == "collect": w += [_has(ST.services, "collect"), or_(_has(ST.order_ways, "loopvib"), _has(ST.order_ways, "store"))]
    if way == "table": w.append(ST.settings["booking"]["on"].as_boolean().is_(True))
    if cuisine: w.append(cooks(cuisine))
    if veg: w.append(_sells(is_veg(veg)))
    if ws := words(q): w.append(or_(and_(*(ST.name.ilike(f"%{x}%", escape="\\") for x in ws)), _sells(*(I.find.like(f"%{x}%", escape="\\") for x in ws))))
    return w

def near_rows(db: Session, u: M.User, L: V.Look, got: list[tuple[ST, dict]], way: str, open_only: bool) -> list[dict]:
    """The stores that really fit: the admin's switch of each place, and the hours of the way that was asked for."""
    L.places([s for s, _ in got]); have = names(db); out = []
    for s, x in got:
        if not L.on(PART, s): continue
        is_open = x["open"]
        if way == "collect":
            ways = L.store_ways(s)
            if "collect" not in ways: continue
            is_open = ways["collect"] is None; x = {**x, "collect": {"open": is_open, "why": ways["collect"]}}
        if way == "table" and not L.on("shopBookings", s): continue
        if open_only and not is_open: continue
        out.append({**x, **shown(db, u, s, have)})
    return out


# ---------------------------------------------------------------- the store chooses
@router.get("/shop/cuisines")
def cuisines(u: M.User = Depends(current_user), db: Session = Depends(get_db)): B.need(db, u, PART); return {"items": [{"id": k, "name": n} for k, n in names(db).items()]}

def _mine(db: Session, s: ST) -> dict: have = names(db); return {"items": [{"id": k, "name": n} for k, n in have.items()], "mine": [x for x in chosen(s) if x in have], "most": MOST}
@router.get("/shop/stores/{sid}/cuisines")
def mine(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): s = B.store_of(db, u, sid[:40], "manager"); B.need(db, u, PART, s); return _mine(db, s)

class CuisinesIn(BaseModel): ids: list[str] = Field(max_length=MOST)
@router.put("/shop/stores/{sid}/cuisines")
def choose(sid: str, b: CuisinesIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid[:40], "manager", lock=True); B.need(db, u, PART, s); have = names(db); ids = list(dict.fromkeys(b.ids))
    if any(x not in have for x in ids): raise HTTPException(422, "This cuisine is not in the list any more. Open the page again")
    s.settings = {**(s.settings or {}), "cuisines": ids}; audit(db, u.handle, "shop.cuisines", s.id); db.commit(); return _mine(db, s)


# ---------------------------------------------------------------- the admin's list
@SA.desk("cuisines", "Cuisines", area="config", group="Plans and fees", by_place=False)
def desk(db: Session, a: M.User, q: SA.Ask) -> dict:
    all_ = [x for x in rows(db) if q.q.lower() in x["name"].lower()]; n = {x["id"]: db.scalar(select(func.count()).select_from(ST).where(ST.state.in_(("open", "paused")), cooks(x["id"]))) for x in all_}
    return {"head": ["Name", "Stores"], "rows": [{"id": x["id"], "cells": [x["name"], n[x["id"]]], "on": x["on"]} for x in all_], "next": None,
            "settings": [{"key": "add", "name": "Add a cuisine", "note": "Stores choose up to five. Buyers find food by them", "kind": "text", "value": ""}]}
def _name(v) -> str:
    n = re.sub(r"\s+", " ", str(v or "")).strip()
    if not 2 <= len(n) <= 30 or not slug(n): raise HTTPException(422, "A name of 2 to 30 letters")
    return n
def _lock(db: Session) -> tuple[M.KV, list[dict]]: first = rows(db); r = kv_lock(db, *LIST, {"items": first}); return r, [dict(x) for x in (r.value or {}).get("items") or first]
def _free(items: list[dict], name: str, but: str = "") -> None:
    if any(x["name"].lower() == name.lower() and x["id"] != but for x in items): raise HTTPException(409, "This name is there already")
@SA.save("cuisines")
def add(db: Session, a: M.User, v: dict) -> None:
    n = _name(v.get("add")); r, items = _lock(db); _free(items, n)
    if any(x["id"] == slug(n) for x in items): raise HTTPException(409, "This name is there already")
    if len(items) >= 60: raise HTTPException(409, "At most 60 cuisines")
    r.value = {"items": [*items, {"id": slug(n), "name": n, "on": True}]}
@SA.one("cuisines")
def one(db: Session, a: M.User, rid: str) -> dict | None:
    x = next((x for x in rows(db) if x["id"] == rid), None)
    return x and {"title": x["name"], "tags": [] if x["on"] else ["hidden"], "place": {}, "facts": [["Code", "", x["id"]]], "actions": [{"key": "change", "name": "Change", "fields": [{"key": "name", "name": "Name", "kind": "text", "value": x["name"]}]}, {"key": "hide" if x["on"] else "show", "name": "Hide it" if x["on"] else "Show it"}]}
@SA.act("cuisines")
def act(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    r, items = _lock(db); x = next(x for x in items if x["id"] == rid)
    if action == "change": n = _name(v.get("name")); _free(items, n, rid); x["name"] = n
    else: x["on"] = action == "show"
    r.value = {"items": items}; return {"said": "Saved" if action == "change" else "Shown" if x["on"] else "Hidden. What stores chose is kept"}
