"""What will you cook, and for how many (owner 27 Dec, package of 27 Dec "Grocery"; shopCookFor, OFF).
The dishes are My Day's recipes, so only what a named person has checked; the amounts are the recipe's own, counted for so many people. No dish, amount or price is made up here.
  GET  /shop/cook                                   the dishes
  GET  /shop/cook/{slug}?people=&storeId=           what goes into it, and the stores near the buyer's address (or that one store) that sell it
  POST /shop/cook/{slug}/cart {storeId, lines}      after the buyer chose: into the shop's own cart. Nothing is ordered or paid
Packs are counted only when both the recipe and the pack say grams, millilitres or pieces; else it is one pack and "sized" is false: the buyer looks at the size.
"exact" is false when only a part of the name fits (toor dal for moong dal): the page shows it, and never ticks it by itself."""
import math
import re
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, my_day as MD, shop_admin as SA, shop_base as B, shop_cart as C, shop_view as V
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit
from .rji_reel_cart import GROCERY
from .security import current_user

PART, PEOPLE, KM, STORES = "shopCookFor", 50, 15, 5; router = APIRouter(tags=["shop"]); I, ST = S.ShopItem, S.ShopStore
SA.PARTS.setdefault(PART, ("What will you cook", "A checked recipe for so many people: its ingredients from a store near you, chosen by the buyer, into the cart.", "Ways to buy"))
BASE["features"].setdefault(PART, False); META.setdefault(PART, ("core", "vibeloop13", "normal", [SA.MASTER, "myDay", "myDayRecipes"]))

# ---------------------------------------------------------------- words and amounts, without a database
_W = re.compile(r"[^\W\d_]+", re.U); _M = re.compile(r"(?:(\d{1,3})\s*[x×]\s*)?(\d+(?:\.\d+)?)\s*(kgs?|kilos?|gms?|grams?|g|ml|litres?|liters?|ltr|l|pcs|pieces?|nos)\b", re.I)
HOME = {"water"}      # nobody buys these for a dish
WIDE = {"leave", "leaf", "powder", "seed", "oil", "paste", "flour", "masala", "sauce", "atta"}      # says little alone: every word must fit
MIXED = {"atta", "rice", "masala", "oil"}      # words that stand together in the list and are still not the same thing (maida is not atta)
def one(w: str) -> str: return w[:-2] if w.endswith("oes") else w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w
def words(t: str) -> list[str]: return list(dict.fromkeys(one(w) for w in _W.findall(t.lower()) if len(w) > 2))
def same(w: str) -> set[str]:
    """The word, and its names in Hindi and Tamil."""
    c = next((GROCERY[k] for k in (w, w + "s") if k in GROCERY), None)
    return {w} | ({one(k) for k, v in GROCERY.items() if v == c} | {one(c)} if c and c not in MIXED and " " not in c else set())
def fits(name: str, product: str) -> float:
    """1: every word of the ingredient is in the product's name. Less: a part of it, with its last word. 0: something else."""
    a, b = words(name), set(words(product))
    if not a or not same(a[-1]) & b: return 0
    n = sum(1 for w in a if same(w) & b) / len(a); return n if n == 1 or a[-1] not in WIDE else 0

def base(qty: float | None, unit: str) -> tuple[str, float] | None:
    """Grams, millilitres or pieces. A cup or a spoon is not weighed here."""
    u = unit.strip().lower().rstrip(".")
    if not qty: return None
    if re.fullmatch(r"kgs?|kilos?", u): return "g", qty * 1000
    if re.fullmatch(r"g|gms?|grams?", u): return "g", qty
    if u == "ml": return "ml", qty
    if re.fullmatch(r"l|ltr|litres?|liters?", u): return "ml", qty * 1000
    return ("n", qty) if u in ("", "pcs", "piece", "pieces", "nos", "whole") else None
def size(*texts: str) -> tuple[str, float] | None:
    for t in texts:
        if m := _M.search(t or ""): return base(float(m[2]) * int(m[1] or 1), m[3])
    return None
def packs(want: tuple[str, float] | None, pack: tuple[str, float] | None) -> int | None:
    if not want or not pack or want[0] != pack[0] or pack[1] <= 0: return None
    return max(1, math.ceil(round(want[1] / pack[1], 4)))


# ---------------------------------------------------------------- the pages
def need(db: Session, u: M.User, s: ST | None = None) -> None: B.need(db, u, PART, s); MD.need(db, u, "recipes")
@router.get("/shop/cook")
def dishes(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u); return {"items": [MD.shown(x, False, full=False) for x in MD.checked_only(MD._all(db))], "most": PEOPLE}

def _pick(L: V.Look, row: tuple, name: str, want) -> dict | None:
    """One product for one ingredient: the size that costs least for what is needed. None: it can't be bought now."""
    i, p, s = row; fit = fits(name, p.title); sizes = L.sizes(p.id); out = []
    if not fit or i.age18 or L.wait(i, s) or not {"loopvib", "store"} & set(L.order_ways(i, s)): return None
    for v in sizes or [None]:
        price, left = L.price(i, p, v), L.left(i, v.id) if v else L.left(i)
        if price is None or left == 0: continue
        n = packs(want, size(v.name if v else "", i.unit, p.title)); top = min((x for x in (left, i.most_per_order, 99) if x), default=99); qty = min(n or 1, top)
        out.append((n is None, qty * price, {"productId": p.id, "variantId": v.id if v else None, "name": p.title, "size": (v.name if v else i.unit) or "", "price": price, "qty": qty, "most": top, "sized": n is not None, "short": bool(n and n > top), "exact": fit == 1, "picture": (i.pictures or [None])[0]}))
    return min(out, key=lambda x: x[:2])[2] | {"fit": fit} if out else None

@router.get("/shop/cook/{slug}")
def dish(slug: str, people: int = Query(4, ge=1, le=PEOPLE), storeId: str | None = Query(None, max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return _dish(db, u, slug, people, storeId)

def _dish(db: Session, u: M.User, slug: str, people: int, sid: str | None) -> dict:
    from .routes_shop import _look, kind_ids, store_json
    need(db, u); r = MD.shown(MD._one(db, slug), False, people); L, a = _look(db, u); at = C.point(a); parts = r["ingredients"]
    out = {**{k: r[k] for k in ("slug", "title", "diet", "minutes", "picture", "checkedBy")}, "people": people, "parts": [{**x, "home": bool(set(words(x["name"])[-1:]) & HOME)} for x in parts], "stores": [], "address": at.get("lat") is not None}
    where = [*V.visible(u), ST.state == "open", ST.owner_id != u.id, or_(I.kind_id.in_([*kind_ids(db, "grocery"), *kind_ids(db, "food")]), and_(I.kind_id.is_(None), ST.kind.op("~*")("grocery|supermarket|kirana|food")))]; near = []
    if sid: where.append(ST.id == sid)
    elif out["address"]:
        d = KM / 111; where += [ST.lat.between(at["lat"] - d, at["lat"] + d), ST.lng.between(at["lng"] - d * 1.2, at["lng"] + d * 1.2)]; near = [func.abs(ST.lat - at["lat"]) + func.abs(ST.lng - at["lng"])]
    else: return out
    if r["diet"] in ("veg", "jain"):
        from .shop_finding import mark
        where.append(func.coalesce(mark(), "veg").not_in(("nonveg", "egg")))      # what the store itself calls non-veg is never offered for a veg dish
    found: dict[int, list] = {}; rows: dict[str, tuple] = {}
    for n, x in enumerate(out["parts"]):
        w = words(x["name"])
        if not w or x["home"]: continue
        alt = "|".join(sorted(same(w[-1]))); found[n] = [tuple(t) for t in db.execute(V.base().where(*where, I.find.op("~")(rf"\m({alt})(s|es)?\M")).order_by(*near, I.product_id).limit(300))]; rows |= {t[1].id: t for t in found[n]}
    L.load(rows.values()); by: dict[str, dict[int, dict]] = {}; stores: dict[str, ST] = {}
    for n, ts in found.items():
        x = out["parts"][n]; want = base(x.get("qty"), x.get("unit") or "")
        for t in ts:
            s = t[2]
            if not L.on(PART, s) or not (c := _pick(L, t, x["name"], want)): continue
            stores[s.id] = s; old = by.setdefault(s.id, {}).get(n); key = lambda c: (-c["fit"], not c["sized"], c["short"], c["qty"] * c["price"])  # noqa: E731
            if not old or key(c) < key(old): by[s.id][n] = c
    for k, got in by.items():
        j = store_json(db, stores[k], at)
        if sid or (j["km"] is not None and j["km"] <= KM): out["stores"].append({"id": k, "name": stores[k].name, "open": j["open"], "km": j["km"], "found": sum(1 for c in got.values() if c["exact"]), "of": len(found), "lines": [{"part": n, **{q: v for q, v in c.items() if q != "fit"}} for n, c in sorted(got.items())]})
    out["stores"] = sorted(out["stores"], key=lambda s: (-s["found"], -len(s["lines"]), not s["open"], s["km"] or 0))[:STORES]; return out


class LineIn(BaseModel): productId: str = Field(min_length=3, max_length=40); variantId: str | None = Field(None, max_length=40); qty: int = Field(ge=1, le=99)
class CartIn(BaseModel): storeId: str = Field(min_length=3, max_length=40); lines: list[LineIn] = Field(min_length=1, max_length=40)
@router.post("/shop/cook/{slug}/cart")
def to_cart(slug: str, b: CartIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    """All or nothing. What is in the cart already counts, so a second tap adds nothing."""
    s = db.get(ST, b.storeId); need(db, u, s); MD._one(db, slug); want: dict[tuple, int] = {}
    for x in b.lines: k = (x.productId, x.variantId or ""); want[k] = min(99, want.get(k, 0) + x.qty)
    have = {(l["productId"], l["variantId"] or ""): l["qty"] for l in C.lines_of(db, u)}
    for (pid, v), n in want.items():
        i = db.get(I, pid)
        if not s or not i or i.store_id != s.id: raise HTTPException(404, "This isn't sold any more")
        if have.get((pid, v), 0) < n: C.put_line(db, u, pid, v, n)
    db.commit(); return {"added": len(want)}
