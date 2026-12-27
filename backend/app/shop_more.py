"""What a dish or a special product can have beside sizes and price (owner, modules 39 and 40, 17 Dec 2026; release 23, all OFF). Kept for each product in KV shop_more; price, stock, orders and bills stay where they are.

  shopMenu      choices of a dish, free or with a price ("less spicy", "extra cheese"), and the hours it is made
  shopEditions  a special edition: the day it starts, how many were made, and (only a store of our own) for which groups of people
  our own store a mark staff set in the Sellers desk: the bill comes from our own company, LoopVib takes no fee from itself and asks itself for no plan

The choices of a cart are in the cart's row, so they go with the cart. In an order they are part of the line's name: the kitchen, the bill and the buyer read the same words.

  GET, PUT /shop/stores/{sid}/products/{pid}/more"""
import re
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from typing import Literal
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import current_user

NS, OWN = "shop_more", ("shop", "ownStores"); router = APIRouter(tags=["shop-more"]); WRITE = write_limit("shop"); TIME = r"^([01]\d|2[0-3]):[0-5]\d$"; NAMES = 70
PARTS = {"shopMenu": ("Choices and hours of a dish", "A store offers choices like less spicy or extra cheese, and says when a dish is made.", "Who sells"),
         "shopEditions": ("Special editions", "A product starts on a day and says how many were made.", "Who sells"),
         "shopCake": ("Cakes your way", "At a bakery or café: a line written on the cake and eggless, chosen in the cart. The store sees it on the order.", "Who sells")}
for _k, _v in PARTS.items(): SA.PARTS.setdefault(_k, _v); BASE["features"].setdefault(_k, False); META.setdefault(_k, ("core", "vibeloop-shop", "normal", [SA.MASTER]))


# ---------------------------------------------------------------- a store of our own
def own(db: Session) -> set[str]: r = db.get(M.KV, OWN); return set((r.value or {}).get("ids") or []) if r else set()
def set_own(db: Session, sid: str, on: bool) -> None:
    r = kv_lock(db, *OWN, {}); ids = set((r.value or {}).get("ids") or []); r.value = {"ids": sorted(ids | {sid} if on else ids - {sid})}; db.flush()


# ---------------------------------------------------------------- what a buyer sees
def rows(db: Session, ids) -> dict[str, dict]: return {r.key: r.value or {} for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_(ids)))} if ids else {}
def _t(x: str) -> str: h, m = int(x[:2]), x[3:]; return f"{h % 12 or 12}:{m} {'am' if h < 12 else 'pm'}"
def hours_text(h: dict) -> str: return f"{_t(h['from'])} to {_t(h['to'])}"

def wait(L, i: S.ShopItem, s: S.ShopStore) -> str | None:
    """Why this product can't be ordered at that time by this person, in words. None: it can."""
    m = L.more.get(i.product_id)
    if not m: return None
    at = L.when or L.now
    if L.on("shopMenu", s) and (h := m.get("hours")):
        n = datetime.fromtimestamp(at / 1000, B.IST).strftime("%H:%M"); a, b = h["from"], h["to"]
        if not (a <= n < b if a < b else n >= a or n < b): return f"Made from {hours_text(h)}"
    if L.on("shopEditions", s):
        if (m.get("from") or 0) > at: return f"On sale {L.clock(m['from'])}"
        if (g := m.get("only")) and s.id in L.own:
            from . import people_groups as G
            if not G.any_of(L.db, L.u.id, g): return "Only for some of our members"
    return None

def seen(L, i: S.ShopItem, s: S.ShopStore) -> dict:
    m = L.more.get(i.product_id) or {}; menu, ed = L.on("shopMenu", s), L.on("shopEditions", s)
    return {"choices": [{**c, "price": L.gross(i, c["price"])} for c in m.get("choices") or []] if menu else [], "hours": hours_text(m["hours"]) if menu and m.get("hours") else None,
            "section": m.get("section") if menu else None, "veg": m.get("veg") if menu else None, "pieces": m.get("pieces") if ed else None, "starts": m.get("from") if ed and (m.get("from") or 0) > L.now else None, **({"makeMin": m["makeMin"]} if m.get("makeMin") and L.on("shopDishTimes", s) else {})}

def picked(L, i: S.ShopItem, s: S.ShopStore, ids: list[str]) -> tuple[str, int, bool]:
    """(the words, the paise they add to one piece, whether all of them are still offered)"""
    if not ids: return "", 0, True
    have = {c["id"]: c for c in seen(L, i, s)["choices"]}; mine = [have[x] for x in ids if x in have]
    return ", ".join(c["name"] for c in mine), sum(c["price"] for c in mine), len(mine) == len(ids)

def key(pid: str, variant: str) -> str: return f"+{pid}:{variant}"
def keep(c: S.ShopCart, pid: str, variant: str, ids: list[str] | None) -> None:
    ways = {k: v for k, v in (c.ways or {}).items() if k != key(pid, variant)}
    if ids: ways[key(pid, variant)] = ",".join(ids)
    if ways != c.ways: c.ways = ways
def empty(c: S.ShopCart) -> None: c.ways = {k: v for k, v in (c.ways or {}).items() if not k.startswith(("+", "~"))}
# Café and bakery (vl6, 19 Dec): a cake's own words, kept with the cart like the choices of a dish; no new column.
CAKE_WRITE = 40
def cake_key(pid: str, variant: str) -> str: return f"~{pid}:{variant}"
def cake_of(ways: dict | None, pid: str, variant: str) -> dict | None:
    x = (ways or {}).get(cake_key(pid, variant)); return x if isinstance(x, dict) else None
def keep_cake(c: S.ShopCart, pid: str, variant: str, cake: dict | None) -> None:
    w = dict(c.ways or {}); k = cake_key(pid, variant)
    if cake and (cake.get("write") or cake.get("eggless") or cake.get("day")): w[k] = {"write": str(cake.get("write") or "").strip()[:CAKE_WRITE], "eggless": bool(cake.get("eggless")), **({"day": cake["day"]} if cake.get("day") else {})}
    else: w.pop(k, None)
    c.ways = w
def cake_words(cake: dict | None) -> str:
    if not cake: return ""
    return ", ".join(x for x in ("eggless" if cake.get("eggless") else "", f"on the cake: {cake['write']}" if cake.get("write") else "", f"for {cake['day']}" if cake.get("day") else "") if x)
def of_cart(ways: dict | None, pid: str, variant: str) -> list[str]: return [x for x in str((ways or {}).get(key(pid, variant)) or "").split(",") if x]

def named(title: str, words: str) -> str: return title[:120] if not words else f"{title[:118 - len(words) - 1]} ({words})"[:120]
def not_yet(db: Session, now: int) -> list[str]:
    """Products whose first day is still to come: "tell me" waits for it."""
    return list(db.scalars(select(M.KV.key).where(M.KV.ns == NS, M.KV.value["from"].as_float() > now)))


# ---------------------------------------------------------------- what the store fills in
class Choice(BaseModel): id: str = Field("", max_length=12); name: str = Field(min_length=1, max_length=24); price: int = Field(0, ge=0, le=10_000_000)
class Hours(BaseModel): from_: str = Field(alias="from", pattern=TIME); to: str = Field(pattern=TIME)
class MoreIn(BaseModel):
    choices: list[Choice] = Field(default_factory=list, max_length=20); hours: Hours | None = None
    section: str | None = Field(None, max_length=30); veg: Literal["veg", "egg", "nonveg"] | None = None      # restaurant menu (owner 19 Dec): where the dish sits, and its food mark
    from_: int | None = Field(None, alias="from", ge=0, le=4_102_444_800_000); pieces: int | None = Field(None, ge=1, le=1_000_000); only: list[str] = Field(default_factory=list, max_length=10)
    makeMin: int | None = Field(None, ge=1, le=1440)      # shopDishTimes: minutes to make it

def _json(db: Session, u: M.User, s: S.ShopStore, pid: str) -> dict:
    m = rows(db, [pid]).get(pid, {}); ours = s.id in own(db)
    return {"choices": m.get("choices") or [], "hours": m.get("hours"), "from": m.get("from"), "pieces": m.get("pieces"), "only": m.get("only") or [], "section": m.get("section"), "veg": m.get("veg"), "menu": B.on(db, u, "shopMenu", s), "editions": B.on(db, u, "shopEditions", s), "ours": ours, "makeMin": m.get("makeMin"), "times": B.on(db, u, "shopDishTimes", s)}

@router.get("/shop/stores/{sid}/products/{pid}/more")
def more(sid: str, pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_shop_store import _own
    s = B.store_of(db, u, sid, "products"); _own(db, s, pid, False); return _json(db, u, s, pid)

@router.put("/shop/stores/{sid}/products/{pid}/more")
def set_more(sid: str, pid: str, b: MoreIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """The whole of it. A part that is switched off keeps what it had and takes nothing new. New words are looked at like a new name."""
    from . import people_groups as G, routes_shop_store as R
    s = R._may_sell(db, u, sid); i, p = R._own(db, s, pid); r = kv_lock(db, NS, pid, {}); had = dict(r.value or {}); v = dict(had)
    if B.on(db, u, "shopMenu", s):
        names = [re.sub(r"\s+", " ", c.name.replace(",", " ")).strip() for c in b.choices]
        if not all(names) or len({n.lower() for n in names}) != len(names): raise HTTPException(422, "Give each choice its own name")
        if i.combo and names: raise HTTPException(409, "A combo has no choices")
        if b.hours and b.hours.from_ == b.hours.to: raise HTTPException(422, "The two times are the same")
        ids = {c["id"]: c for c in had.get("choices") or []}; used: set[str] = set(); out = []
        for n, c in zip(names, b.choices):
            cid = c.id if c.id in ids and c.id not in used else M.nid("c")[-8:]; used.add(cid); out.append({"id": cid, "name": n, "price": c.price})
        v |= {"choices": out, "hours": b.hours.model_dump(by_alias=True) if b.hours else None, "section": re.sub(r"\s+", " ", b.section or "").strip() or None, "veg": b.veg}
    elif b.choices or b.hours or b.section or b.veg: raise HTTPException(404, "Not available")
    if B.on(db, u, "shopEditions", s):
        if b.only and s.id not in own(db): raise HTTPException(403, "Only a store of our own can sell to a group")
        if bad := next((g for g in b.only if not G.narrow(g)), None): raise HTTPException(422, f"Unknown group, or one that everybody is in: {bad}"[:120])
        v |= {"from": b.from_, "pieces": b.pieces, "only": b.only}
    elif b.from_ or b.pieces or b.only: raise HTTPException(404, "Not available")
    if "makeMin" in b.model_fields_set:      # an older app doesn't send it: it stays as it is
        if B.on(db, u, "shopDishTimes", s): v["makeMin"] = b.makeMin
        elif b.makeMin: raise HTTPException(404, "Not available")
    r.value = v; words = {c["name"].lower() for c in v.get("choices") or []} - {c["name"].lower() for c in had.get("choices") or []}
    if words and i.state == "live": R._state(db, s, i, p, None, True)
    i.updated_at = M.now_ms(); db.flush(); out = {**_json(db, u, s, pid), "state": i.state}; db.commit(); return out
