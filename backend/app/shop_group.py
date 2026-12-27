"""Order together at a LoopVib store (owner 27 Dec, booking list C7; shopGroupCart, OFF). It is the list of a chat that own_people.py has already ("Order together"), here for a store of our own shop:
everyone adds real products, the starter takes the whole list into their own cart, chooses how it comes and pays. One payment by one person; who owes whom what is shared in Hush Tab, as for every other list.

The list lies where the others lie (KV owntogether, sealed) and goes with them. In the starter's cart it stands under ways["@group"]: products and numbers only, never who asked for them.
A product, its price, its stock and its age rule are asked of the shop each time (shop_view, shop_cart.build); nothing is counted here."""
from fastapi import HTTPException
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_more as MR, shop_view as V
from .config_resolver import BASE
from .feature_registry import META

PART, APP, KEY = "shopGroupCart", "loopvib", "@group"; MOST = 20
SA.PARTS.setdefault(PART, ("Order together from one store", "In a chat everyone adds products of one store to one list. One person takes it into the cart and pays.", "Ways to buy"))
BASE["features"].setdefault(PART, False); META.setdefault(PART, ("core", "vibeloop4", "normal", [SA.MASTER]))

def on(db: Session, u: M.User, s: S.ShopStore | None = None) -> bool: return B.on(db, u) and B.on(db, u, PART, s)
def store(db: Session, u: M.User, sid: str) -> S.ShopStore:
    s = db.get(S.ShopStore, sid)
    if not s or s.state not in ("open", "paused") or B.seller_gone(db, u, s) or not on(db, u, s): raise HTTPException(404, "This store isn't open for a list")
    return s

def priced(db: Session, u: M.User, sid: str, items: list[dict]) -> tuple[list[dict], int]:
    """Each product with its words and today's price, or why not. A dish with two different wishes is two lines."""
    L = V.Look(db, u); got = V.many(db, u, list({x["productId"] for x in items})); L.load(got); found = {r[0].product_id: r for r in got}; out = []
    for x in items:
        r = found.get(x["productId"])
        if not r or r[2].id != sid: raise HTTPException(409, "This isn't sold in this store any more")
        i, p, s = r; sizes = L.sizes(i.product_id); v = next((v for v in sizes if v.id == x.get("variantId")), None)
        if sizes and not v: raise HTTPException(400, "Choose a size first")
        if x.get("variantId") and not v: raise HTTPException(404, "That size isn't sold any more")
        if "loopvib" not in L.order_ways(i, s): raise HTTPException(409, "Buy this on the store's own page")
        from .shop_cart import adults_only
        if adults_only(db, i):
            from .adult import is_known_adult
            if not is_known_adult(u): raise HTTPException(403, "Only for people aged 18 or over")
        if why := L.wait(i, s): raise HTTPException(409, why)
        ids = list(dict.fromkeys(x.get("picks") or [])); words, more, there = MR.picked(L, i, s, ids); price = L.price(i, p, v, x["qty"])
        if not there: raise HTTPException(409, "A choice isn't offered any more. Choose again")
        if len(words) > MR.NAMES: raise HTTPException(409, "That is too much for one dish. Take fewer choices")
        if price is None: raise HTTPException(409, "The store hasn't set a price yet. Ask the store")
        out.append({"productId": i.product_id, "variantId": v.id if v else "", "qty": x["qty"], "picks": ids, "name": MR.named(p.title, words) + (f", {v.name}" if v else ""), "price": price + more})
    return out, sum(x["price"] * x["qty"] for x in out)

# ---------------------------------------------------------------- in the starter's cart
def in_cart(ways: dict | None) -> list[dict]:
    g = (ways or {}).get(KEY); return [{"id": f"group-{n}", "productId": x["productId"], "variantId": x.get("variantId") or "", "qty": x["qty"], "seen": x.get("price"), "picks": x.get("picks") or [], "cake": None, "group": True} for n, x in enumerate(g.get("items") or [])] if isinstance(g, dict) else []
def group_of(ways: dict | None) -> dict | None: g = (ways or {}).get(KEY); return {"chat": g["chat"], "store": g["store"]} if isinstance(g, dict) else None
def fill(db: Session, u: M.User, cid: str, order: str, sid: str, rows: list[list[dict]]) -> None:
    """The same product with the same wishes becomes one line. Only one list at a time: a second one takes the place of the first."""
    from . import shop_cart as C
    sums: dict = {}
    for x in (x for r in rows for x in r): k = (x["productId"], x["variantId"], tuple(sorted(x["picks"]))); sums[k] = {**{n: x[n] for n in ("productId", "variantId", "picks", "price")}, "qty": min(999, (sums.get(k) or {"qty": 0})["qty"] + x["qty"])}
    c = C.cart_of(db, u, True); c.ways = {**(c.ways or {}), KEY: {"chat": cid, "order": order, "store": sid, "items": list(sums.values())}}; c.at = M.now_ms(); db.flush()
def empty(db: Session, u: M.User, order: str | None = None) -> str | None:
    """Out of the cart again; which list it was."""
    from . import shop_cart as C
    c = C.cart_of(db, u, True); g = (c.ways or {}).get(KEY)
    if not isinstance(g, dict) or (order and g["order"] != order): return None
    c.ways = {k: v for k, v in c.ways.items() if k != KEY}; db.flush(); return g["order"]
def ordered(db: Session, u: M.User, c: S.ShopCart) -> None:
    """The order is made: the list of the chat says so and takes nothing more. The others read that it is ordered, not where it goes."""
    from . import own_people as OP
    g = (c.ways or {}).get(KEY)
    if not isinstance(g, dict): return
    c.ways = {k: v for k, v in c.ways.items() if k != KEY}; r = db.get(M.KV, (OP.TO, f"o:{g['chat']}:{u.id}"), with_for_update=True, populate_existing=True)
    if r and (r.value or {}).get("id") == g["order"]: r.value = {**r.value, "open": False, "done": M.now_ms()}
    db.flush()
