"""The shop, the buyer's side (features.shop and its parts, all OFF). Addresses and shapes: .coord/SHOP_API.md section 5. Reviews, compare and price history: vibeloop8's shop_reviews; the bill: vibeloop5.
My orders, cancel, report a problem and my addresses never ask a switch: an order that was begun is always finished, also when the shop is OFF."""
import re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_cart as C, shop_desks as SD, shop_finding as FF, shop_links as L, shop_orders as OR, shop_view as V
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["shop"]); I, ST, O, P, LN = S.ShopItem, S.ShopStore, S.ShopOrder, S.ShopOrderPart, S.ShopOrderLine
WRITE = write_limit("shop"); KEY = r"^[A-Za-z0-9_-]{8,60}$"; ID = Field(max_length=40)

def words(q: str) -> list[str]: return [re.sub(r"([\\%_])", r"\\\1", w) for w in q.lower().split()[:8]]
def kind_ids(db: Session, root: str) -> list[str]:
    out, new = [root], [root]
    for _ in range(4):
        new = list(db.scalars(select(S.ShopKind.id).where(S.ShopKind.parent_id.in_(new), S.ShopKind.active.is_(True))))
        if not new: break
        out += new
    return out
def _look(db: Session, u: M.User) -> tuple[V.Look, S.ShopAddress | None]:
    c = db.get(S.ShopCart, u.id); a = C.address_of(db, u, c.address_id if c else None); return V.Look(db, u, C.point(a)), a
def _cards(db: Session, L: V.Look, rows) -> list[dict]: rows = [tuple(r) for r in rows]; L.load(rows); return [L.card(*r) for r in rows]


# ---------------------------------------------------------------- looking
def kinds_json(db: Session) -> list[dict]:
    n = dict(db.execute(select(I.kind_id, func.count()).where(I.state == "live").group_by(I.kind_id)).all()); rows = list(db.scalars(select(S.ShopKind).where(S.ShopKind.active.is_(True)).order_by(S.ShopKind.pos, S.ShopKind.name)))
    kids: dict = {}
    for k in rows: kids.setdefault(k.parent_id, []).append(k)
    def total(k): return n.get(k.id, 0) + sum(total(c) for c in kids.get(k.id, []))
    return [{"id": k.id, "name": k.name, "icon": k.icon, "count": total(k), "children": [{"id": c.id, "name": c.name} for c in kids.get(k.id, [])]} for k in kids.get(None, [])]

def _code_no(db: Session, u: M.User, code: str) -> str | None:
    """Why a real code can't be kept in the cart at all (shopCodeWhy, OFF: the old answers). What depends on the cart is said there."""
    from .code_desk import why_not
    from .realtime import feature
    if feature(db, u, "shopCodeWhy") is not True: return None
    w = why_not(db, u.id, code, [{"goods": 10**12, "where": {}}], {}, M.now_ms()); return w["text"] if w and w["why"] in ("ended", "begin", "paused", "other", "who", "used", "up") else None

def offers_json(db: Session, u: M.User, L: V.Look) -> list[dict]:
    if not L.on("shopOffers"): return []
    from .code_desk import not_for
    rows = [o for o in B.offers(db) if (o["left"] is None or o["left"] > 0) and u.id in ((o.get("scope") or {}).get("person") or [u.id])]; gone = B.used_up(db, u.id, rows); shut = not_for(db, u.id, rows); out = []
    from .walk_unlock import locked, on as _walk_on      # next phase #24: an arrive offer is listed shut, with "come to the store" (switch ON only)
    wait = (locked(db, u.id, [o for o in rows if o["id"] not in gone]) - not_for(db, u.id, [{**o, "arrive": None} for o in rows])) if _walk_on(db, u) else set()
    live = ({o["id"] for o in rows} - gone - shut) | wait
    for o in db.scalars(select(S.ShopOffer).where(S.ShopOffer.id.in_(live)).order_by(S.ShopOffer.at.desc()).limit(50)):
        s = db.get(ST, o.store_id) if o.store_id else None
        if s and (s.state != "open" or B.seller_gone(db, u, s)): continue
        out.append({"id": o.id, "code": o.code, "name": o.name, "text": o.text, "until": o.until_at, "store": {"id": s.id, "name": s.name} if s else None, **({"arrive": True, "lat": s.lat, "lng": s.lng} if o.id in wait and s else {})})
    return out

def _by(sort: str, db: Session) -> tuple:
    """best: what the admin set under What buyers see first (starts at most sold)."""
    if sort == "best": sort = SD.shown(db)["sort"]
    return {"cheap": (M.Product.price == 0, M.Product.price), "dear": (M.Product.price.desc(),), "new": (I.at.desc(),), "stars": ((I.stars_n == 0), (I.stars_sum * 100 / func.greatest(I.stars_n, 1)).desc())}.get(sort, (I.sold.desc(), I.at.desc()))

@router.get("/shop/home")
def home(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    B.need(db, u); L, a = _look(db, u); q = V.base().where(*V.visible(u)); near = []
    if a and a.lat is not None: near = db.execute(q.where(ST.lat.between(a.lat - .1, a.lat + .1), ST.lng.between(a.lng - .1, a.lng + .1)).order_by(I.sold.desc(), I.at.desc()).limit(12)).all()
    elif a and a.district: near = db.execute(q.where(ST.district == a.district).order_by(I.sold.desc(), I.at.desc()).limit(12)).all()
    by = _by("best", db); picks = db.execute(q.order_by(*by, I.product_id).limit(24)).all(); on_way = select(func.count(func.distinct(O.id))).join(P, P.order_id == O.id).where(O.buyer_id == u.id, O.way != "outside", O.pay_state.not_in(("waiting", "failed")), P.state.not_in(S.OVER))
    return {"address": C.address_json(a) if a else None, "kinds": kinds_json(db), "near": _cards(db, L, near), "picks": _cards(db, L, picks), **({"chosen": _cards(db, L, V.many(db, u, SD.shown(db)["ids"]))} if B.on(db, u, "shopPicks") else {}), "offers": offers_json(db, u, L),
            "counts": {"cart": db.scalar(select(func.coalesce(func.sum(S.ShopCartLine.qty), 0)).where(S.ShopCartLine.user_id == u.id)), "coming": db.scalar(on_way), "shops": db.scalar(select(func.count(func.distinct(P.store_id))).join(O, O.id == P.order_id).where(O.buyer_id == u.id, O.way != "outside"))}}

@router.get("/shop/kinds")
def kinds(u: M.User = Depends(current_user), db: Session = Depends(get_db)): B.need(db, u); return kinds_json(db)

@router.get("/shop/search")
def search(q: str = Query("", max_length=80), kind: str = Query("", max_length=60), sort: Literal["best", "trending", "cheap", "dear", "new", "stars"] = "best", min: int | None = Query(None, ge=0, le=10**10), max: int | None = Query(None, ge=0, le=10**10), reach: Literal["", "today", "tomorrow", "week"] = "",
           shop: Literal["", "small", "brand", "creator"] = "", store: str = Query("", max_length=40), km: int | None = Query(None, ge=1, le=100), stock: bool = False, stars: int | None = Query(None, ge=1, le=5), cuisine: str = Query("", pattern=FF.ID), veg: Literal["", "veg", "egg", "nonveg"] = "", cursor: str = Query("", max_length=6), limit: int = Query(24, ge=1, le=60), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    B.need(db, u); L, a = _look(db, u); w = [*V.visible(u), *(I.find.like(f"%{x}%", escape="\\") for x in words(q))]; off = int(cursor) if cursor.isdigit() else 0
    if kind: w.append(I.kind_id.in_(kind_ids(db, kind)))
    if store: w.append(I.store_id == store)
    if min is not None: w.append(M.Product.price >= min)
    if max is not None: w += [M.Product.price <= max, M.Product.price > 0]
    if stars: w += [I.stars_n > 0, I.stars_sum >= I.stars_n * stars]
    if shop == "brand": w.append(ST.brand_id.isnot(None))
    if shop == "small": w += [ST.brand_id.is_(None), ST.advertiser_id.isnot(None)]
    if shop == "creator": w.append(ST.advertiser_id.is_(None))
    FF.need(db, u, cuisine, veg)      # finding food (shopFoodFind, OFF)
    if cuisine: w.append(FF.cooks(cuisine))
    if veg: w.append(FF.is_veg(veg))
    if stock: w.append(~select(S.ShopStock.id).where(S.ShopStock.product_id == I.product_id, S.ShopStock.variant_id == "", S.ShopStock.on_hand <= S.ShopStock.held).exists())
    d = None
    if a and a.lat is not None and (km or reach == "today"): d = km or 10; w += [ST.lat.between(a.lat - d / 111, a.lat + d / 111), ST.lng.between(a.lng - d / 95, a.lng + d / 95)]
    if reach in ("tomorrow", "week"): w.append(ST.settings["days"].as_integer() <= (1 if reach == "tomorrow" else 7))
    by = _by(sort, db)
    rows = [tuple(r) for r in db.execute(V.base().where(*w).order_by(*by, I.product_id).offset(off).limit(limit + 1))]; cards = _cards(db, L, rows[:limit]); total, shops = db.execute(select(func.count(), func.count(func.distinct(I.store_id))).select_from(I).join(M.Product, M.Product.id == I.product_id).join(ST, ST.id == I.store_id).join(M.User, M.User.id == ST.owner_id).where(*w)).one()
    if reach == "today": cards = [c for c in cards if c["way"] == "quick"]      # only what is really true right now
    return {"items": cards, "total": total, "shops": shops, "next": str(off + limit) if len(rows) > limit and off + limit < 3000 else None}

def store_json(db: Session, s: S.ShopStore, at: dict | None = None) -> dict:
    o = B.open_now(s); return {"id": s.id, "name": s.name, **o, "km": B.km((at or {}).get("lat"), (at or {}).get("lng"), s.lat, s.lng), "lat": s.lat, "lng": s.lng, "checked": True, "kind": s.kind or None, "logo": s.logo, "banner": s.banner, "about": s.about, "address": s.address, "town": s.town, "hours": s.hours}

@router.get("/shop/near")
def near(lat: float | None = Query(None, ge=-90, le=90), lng: float | None = Query(None, ge=-180, le=180), km: int = Query(5, ge=1, le=50), food: bool = False, open: bool = False, way: Literal["", "collect", "table"] = "", cuisine: str = Query("", pattern=FF.ID), veg: Literal["", "veg", "egg", "nonveg"] = "", q: str = Query("", max_length=80), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Stores around a point. The point is used for this answer only: not kept, not logged. food, open, way, cuisine, veg and q: finding food (shop_finding, OFF)."""
    B.need(db, u); L, a = _look(db, u); more = (food, open, way, cuisine, veg, q.strip()); FF.need(db, u, *more); at = {"lat": lat, "lng": lng} if lat is not None and lng is not None else C.point(a)
    if at.get("lat") is None: return {"items": [], "map": None}
    d = km / 111; rows = db.scalars(select(ST).join(M.User, M.User.id == ST.owner_id).where(*V.visible(u)[2:], ST.lat.between(at["lat"] - d, at["lat"] + d), ST.lng.between(at["lng"] - d * 1.2, at["lng"] + d * 1.2), *(FF.near_where(db, food, way, cuisine, veg, q) if any(more) else ())).limit(300))
    got = [(s, x) for s in rows if (x := store_json(db, s, at))["km"] is not None and x["km"] <= km]
    return {"items": sorted(FF.near_rows(db, u, L, got, way, open) if any(more) else (x for _, x in got), key=lambda x: x["km"])[:100], "map": None}

@router.get("/shop/stores/{sid}")
def store(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    B.need(db, u); s = db.get(ST, sid)
    if not s or s.state not in ("open", "paused") or B.seller_gone(db, u, s): raise HTTPException(404, "Not found")
    from .shop_days import shown
    from .shop_place import shown as place
    return {**store_json(db, s, C.point(_look(db, u)[1])), **place(db, u, s, V.Look(db, u)), **({"special": x} if (x := shown(db, s)) else {}), **FF.shown(db, u, s), "ways": V.Look(db, u, C.point(_look(db, u)[1])).ways(None, s), "products": db.scalar(select(func.count()).select_from(I).where(I.store_id == sid, I.state == "live")), "chat": s.owner_id, "orderWays": s.order_ways, **({"siteUrl": s.site_url, "appUrl": s.app_url} if "outside" in (s.order_ways or []) and B.on(db, u, "shopLinks", s) else {"siteUrl": None, "appUrl": None})}

class ChatIn(BaseModel): about: str | None = Field(None, max_length=40)
@router.post("/shop/stores/{sid}/chat")
def chat(sid: str, b: ChatIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    """The 1:1 chat with the store. Nothing is written into it here. Somebody who bought there can always open it."""
    from .routes_chat import open_dm
    s = db.get(ST, sid); bought = bool(s) and db.scalar(select(P.id).join(O, O.id == P.order_id).where(O.buyer_id == u.id, P.store_id == sid).limit(1)) is not None
    if not bought: B.need(db, u)
    if not s or (s.state not in ("open", "paused") and not bought) or B.seller_gone(db, u, s): raise HTTPException(404, "Not found")
    if s.owner_id == u.id: raise HTTPException(400, "This is your own store")
    c = open_dm(db, u, db.get(M.User, s.owner_id))
    from .lead_doors import note as _door; _door(db, s.owner_id, u.id, "store", c.id)      # leadDoors (OFF): the chat was opened from the store's page
    db.commit(); return {"convId": c.id, "about": b.about}

@router.get("/shop/products/{pid}")
def product(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    B.need(db, u); r = V.one(db, u, pid)
    if not r: raise HTTPException(404, "This isn't sold any more")
    return _look(db, u)[0].load([r]).full(*r)

def _page(db: Session, i: S.ShopItem, s: S.ShopStore) -> dict:
    """{"url", "host", "name"}: the product's page, else the store's own. 404 when staff took that store off the list."""
    from types import SimpleNamespace
    return L.opens(db, i if i.url else SimpleNamespace(url=s.site_url or s.app_url))

@router.post("/shop/products/{pid}/open")
def open_outside(pid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """The other store's own page or app. We only open it; who bought there is not known to us."""
    B.need(db, u); r = V.one(db, u, pid)
    if not r or "outside" not in V.Look(db, u).order_ways(r[0], r[2]): raise HTTPException(404, "Not found")
    return _page(db, r[0], r[2])


# ---------------------------------------------------------------- cart
@router.get("/shop/cart")
def cart(way: Literal["loopvib", "store"] = "loopvib", later: int | None = Query(None, ge=0), pay: str | None = Query(None, max_length=12), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """later: the time the order is for, so that the hours and prices of that time count (shopLater)."""
    B.need(db, u); out = C.view(db, u, order_way=way, when=later if later and later > M.now_ms() and B.on(db, u, "shopLater") else None, pay=pay)[0]; db.commit(); return out

class LineIn(BaseModel): productId: str = ID; variantId: str | None = Field(None, max_length=40); qty: int = Field(ge=0, le=999); picks: list[str] | None = Field(None, max_length=20); cake: dict[str, str | bool] | None = Field(None, max_length=3)
@router.put("/shop/cart/lines")
def cart_line(b: LineIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    B.need(db, u); C.put_line(db, u, b.productId, b.variantId or "", b.qty, b.picks, b.cake); out = C.view(db, u)[0]; db.commit(); return out

class CartIn(BaseModel):
    addressId: str | None = Field(None, max_length=40); callOnArrival: bool | None = None; ways: dict[str, Literal["quick", "standard", "courier", "collect"]] | None = Field(None, max_length=50); offer: str | None = Field(None, max_length=24); usePoints: bool | None = None
@router.put("/shop/cart")
def put_cart(b: CartIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    B.need(db, u); c = C.cart_of(db, u, True); d = b.model_fields_set
    if b.addressId:
        a = db.get(S.ShopAddress, b.addressId)
        if not a or a.user_id != u.id: raise HTTPException(404, "Address not found")
        c.address_id = a.id
    if b.callOnArrival is not None: c.call_on_arrival = b.callOnArrival
    if b.ways is not None: c.ways = {**(c.ways or {}), **b.ways}
    if b.usePoints is not None: c.use_points = b.usePoints
    if "offer" in d:
        code = (b.offer or "").strip().upper() or None
        if code and not any(o["code"] == code for o in offers_json(db, u, V.Look(db, u))) and (said := _code_no(db, u, code)): raise HTTPException(409, said)
        if code and not any(o["code"] == code for o in offers_json(db, u, V.Look(db, u))): raise HTTPException(409, "You have already used this code") if B.used_up(db, u.id, [o for o in B.offers(db) if o["code"] == code]) else HTTPException(404, "This code doesn't work")
        c.offer = code
    db.flush(); out = C.view(db, u, c)[0]; db.commit(); return out

QUICK = "shopQuickCheckout"
SA.PARTS.setdefault(QUICK, ("Quick checkout", "Somebody who ordered before goes from the cart to one page: address, way and payment as last time, and one button.", "Ways to buy"))
BASE["features"].setdefault(QUICK, False); META.setdefault(QUICK, ("core", "vibeloop4", "normal", [SA.MASTER]))
@router.get("/shop/quick")
def quick(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """As last time, when all of it is still possible: {ready, payWay}. It chooses nothing new and orders nothing; the order is made and checked by POST /shop/orders as always."""
    B.need(db, u, QUICK); no = {"ready": False, "payWay": None}; last = db.scalar(select(O).where(O.buyer_id == u.id, O.way == "loopvib", O.pay_state.in_(("none", "paid", "back_part"))).order_by(O.at.desc()).limit(1))
    js, q, parts, a = C.view(db, u)
    if not last or q is None or any(p["json"].get("limit") or p["json"]["noReturn"] or p.get("big") for p in parts.values()) or (not a and any(p["way"] != "collect" for p in parts.values())): return no
    stores = [p["store"] for p in parts.values()]; way = next((w for w in OR.pay_ways(db, u, stores, q["total"]) if w["id"] == last.pay_way and w["open"]), None); return {"ready": True, "payWay": way["id"]} if way else no

@router.delete("/shop/cart/group")
def group_out(u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """The list of a chat out of the cart again; the list itself stays in its chat."""
    B.need(db, u); C.SG.empty(db, u); out = C.view(db, u)[0]; db.commit(); return out

@router.get("/shop/pay-ways")
def pay_ways(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    B.need(db, u); c = C.cart_of(db, u); ids = {s for s in db.scalars(select(I.store_id).join(S.ShopCartLine, S.ShopCartLine.product_id == I.product_id).where(S.ShopCartLine.user_id == u.id))} | ({g["store"]} if (g := C.SG.group_of(c.ways)) else set()); js = C.view(db, u, c)[0] if c else None; return OR.pay_ways(db, u, [db.get(ST, i) for i in ids], js["total"] if js else 0)

class CheckIn(BaseModel): payWay: str = Field(max_length=12)
@router.post("/shop/checkout")
def checkout(b: CheckIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Opens the pay page: the pieces are kept for this person for some minutes (admin: holdMin)."""
    import secrets
    from . import shop_stock as K
    from .routes_trust import assert_not_restricted
    from .shop_cases import must_buy
    B.need(db, u); assert_not_restricted(u); must_buy(db, u); C.cart_of(db, u, True); js, q, parts, _ = C.view(db, u, pay=b.payWay)
    if not js["parts"]: raise HTTPException(400, "Your cart is empty")
    if q is None: raise OR._reply("sold_out", "Something in your cart changed. Please look again", js)
    if any(p["json"].get("limit") for p in parts.values()): raise OR._reply("limit", "This order is outside the limits of the shop. Please look again", js)
    if not any(w["id"] == b.payWay and w["open"] for w in OR.pay_ways(db, u, [p["store"] for p in parts.values()], q["total"])): raise HTTPException(409, {"code": "pay_closed", "message": "This way to pay isn't open", "cart": js})
    for k in list(db.scalars(select(S.ShopHold.key).where(S.ShopHold.user_id == u.id, S.ShopHold.state == "held", ~select(O.id).where(O.buyer_id == u.id, O.pay_state == "waiting").exists()).distinct())): K.free(db, k)      # an older pay page of the same cart
    key = "pay-" + secrets.token_hex(12); look = V.Look(db, u); want = [x for p in parts.values() for l in p["lines"] for x in look.parts_of(l["item"], l["qty"], l["variant"].id if l["variant"] else "")]
    until = K.hold(db, u, K.key_of(u.id, key), want, B.setting(db, "holdMin")); db.commit(); return {"key": key, "until": until, "cart": js}

@router.get("/shop/stores/{sid}/slots")
def store_slots(sid: str, way: Literal["", "quick", "standard", "courier", "collect"] = "", u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """The next delivery slots of a store (shopSlots, OFF)."""
    s = db.get(S.ShopStore, sid)
    if not s or not (B.on(db, u, "shopSlots", s) or B.on(db, u, "shopIfMissing", s)): raise HTTPException(404, "Not available")
    return {"slots": OR.slots(db, s, way=way, lead=OR._CK.lead(db, u, s)) if B.on(db, u, "shopSlots", s) else [], "ifMissing": [k for k in OR.IF_MISSING if OR.miss_ok(db, u, s, k)]}

class OrderIn(BaseModel):
    key: str = Field(pattern=KEY); payWay: str = Field(max_length=12); mark: str = Field(max_length=64); noReturnOk: bool = False; laterAt: int | None = None; way: Literal["loopvib", "store"] = "loopvib"; ifMissing: Literal["similar", "call", "remove"] | None = None; cancelOk: bool = False      # cancelOk: this app shows the rules for cancelling
    fromChat: str | None = Field(None, max_length=40)      # shopInHush: the 1:1 chat with the store it was placed from
@router.post("/shop/orders")
def order(b: OrderIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from .routes_trust import assert_not_restricted
    c = C.cart_of(db, u, True)      # one order at a time for one person: the same tap twice gives one order
    if o := db.scalar(select(O).where(O.buyer_id == u.id, O.key == b.key)): return OR.order_json(db, o, u)
    B.need(db, u); assert_not_restricted(u); lines = C.lines_of(db, u)
    o = OR.make(db, u, key=b.key, lines=lines, ways=c.ways or {}, addr=C.address_of(db, u, c.address_id), offer=c.offer, pay_way=b.payWay, mark=b.mark, no_return_ok=b.noReturnOk, order_way=b.way, later_at=b.laterAt, call=c.call_on_arrival, if_missing=b.ifMissing, cancel_ok=b.cancelOk)
    from sqlalchemy import delete
    db.execute(delete(S.ShopCartLine).where(S.ShopCartLine.id.in_([x["id"] for x in lines]))); c.offer = None; C.MR.empty(c); C.SG.ordered(db, u, c)
    if b.fromChat:
        from . import shop_hush as SH; SH.placed(db, u, o, b.fromChat)
    pay = OR.PAY[b.payWay](db, u, o) if b.payWay in OR.PAY and b.way == "loopvib" else None; out = OR.order_json(db, o, u); db.commit(); return {**out, "pay": pay}


# ---------------------------------------------------------------- addresses
class AddressIn(BaseModel):
    label: str = Field("Home", min_length=1, max_length=30); name: str = Field(min_length=1, max_length=80); phone: str = Field(pattern=r"^\+?[0-9 ]{10,15}$"); text: str = Field(min_length=5, max_length=300); pin: str = Field(pattern=r"^[1-9][0-9]{5}$"); lat: float | None = Field(None, ge=-90, le=90); lng: float | None = Field(None, ge=-180, le=180)
@router.get("/shop/addresses")
def addresses(u: M.User = Depends(current_user), db: Session = Depends(get_db)): return [C.address_json(a) for a in db.scalars(select(S.ShopAddress).where(S.ShopAddress.user_id == u.id).order_by(S.ShopAddress.at.desc()))]
@router.get("/shop/addresses/reach")
def address_reach(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """shopAddressReach (OFF): for each saved address, whether the stores in the cart deliver there, from the stores' own area and the admin's limits. Nothing is saved."""
    if not B.on(db, u, "shopAddressReach"): raise HTTPException(404, "Not available")
    c = C.cart_of(db, u); ls = C.lines_of(db, u); out = []
    for a in db.scalars(select(S.ShopAddress).where(S.ShopAddress.user_id == u.id).order_by(S.ShopAddress.at.desc()).limit(20)) if ls else []:
        js = C.build(db, u, ls, c.ways or {}, a, c.offer)[0]; out.append({"id": a.id, "stores": [{"id": p["store"]["id"], "name": p["store"]["name"], "reach": p.get("reach")} for p in js["parts"]]})
    db.rollback(); return {"items": out}
@router.post("/shop/addresses")
def add_address(b: AddressIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    B.need(db, u)
    if db.scalar(select(func.count()).select_from(S.ShopAddress).where(S.ShopAddress.user_id == u.id)) >= 20: raise HTTPException(409, "You can keep 20 addresses. Delete one first")
    from .geo_india import GeoPin
    w = B.where_pin(db, b.pin); g = db.get(GeoPin, b.pin); lat, lng = (b.lat, b.lng) if b.lat is not None and b.lng is not None else (g.lat, g.lng) if g else (None, None)
    a = S.ShopAddress(user_id=u.id, label=b.label.strip(), body=B.seal({"name": b.name.strip(), "phone": b.phone.strip(), "text": b.text.strip()}), pin=b.pin, lat=lat, lng=lng, **w); db.add(a); db.flush(); C.cart_of(db, u).address_id = a.id; out = C.address_json(a); db.commit(); return out
@router.delete("/shop/addresses/{aid}")
def drop_address(aid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    a = db.get(S.ShopAddress, aid)
    if not a or a.user_id != u.id: raise HTTPException(404, "Address not found")
    db.delete(a)
    if (c := db.get(S.ShopCart, u.id)) and c.address_id == aid: c.address_id = None
    for r in db.scalars(select(S.ShopRepeat).where(S.ShopRepeat.user_id == u.id, S.ShopRepeat.address_id == aid, S.ShopRepeat.state == "on")): r.state = "paused"      # never sent to another address by itself
    db.commit(); return {"ok": True}


# ---------------------------------------------------------------- my orders (never asks a switch)
def _mine(db: Session, u: M.User, oid: str) -> O:
    o = db.get(O, oid)
    if not o or o.buyer_id != u.id: raise HTTPException(404, "Not found")
    return o
def _part(db: Session, u: M.User, oid: str, pid: str) -> tuple[O, P]:
    o = _mine(db, u, oid); p = db.get(P, pid)
    if not p or p.order_id != o.id: raise HTTPException(404, "Not found")
    return o, p

def _chat_orders(db: Session, u: M.User) -> list[dict]:
    from sqlalchemy import cast
    from sqlalchemy.dialects.postgresql import JSONB
    rows = [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == "bizorder", cast(M.KV.value, JSONB).contains({"buyer": u.id})).limit(300)) if r.value.get("kind", "order") == "order"]
    from .leaving import gone_for
    who = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({v["shop"] for v in rows})))} if rows else {}
    return [OR.chat_order(v, "A shop that left" if gone_for(u, who.get(v["shop"])) else who[v["shop"]].name) for v in rows]

@router.get("/shop/orders")
def orders(show: Literal["all", "coming", "done", "returned"] = "all", q: str = Query("", max_length=60), cursor: str = Query("", max_length=20), limit: int = Query(20, ge=1, le=50), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    w = [O.buyer_id == u.id, O.pay_state != "failed"]; before = int(cursor) if cursor.isdigit() else None; has = lambda *c: select(P.id).where(P.order_id == O.id, *c).exists()  # noqa: E731
    if before: w.append(O.at < before)
    if show == "coming": w += [O.way != "outside", has(P.state.not_in(S.OVER))]
    if show == "done": w.append(or_(O.way == "outside", ~has(P.state.not_in(S.OVER))))
    if show == "returned": w.append(or_(has(P.state.in_(("refused", "cancelled", "came_back"))), select(S.ShopProblem.id).join(P, P.id == S.ShopProblem.part_id).where(P.order_id == O.id).exists()))
    for x in words(q): w.append(or_(O.number.ilike(f"%{x}%", escape="\\"), select(LN.id).join(P, P.id == LN.part_id).where(P.order_id == O.id, LN.name.ilike(f"%{x}%", escape="\\")).exists()))
    out = OR.orders_json(db, list(db.scalars(select(O).where(*w).order_by(O.at.desc()).limit(limit + 1))), u); over = {"coming": lambda s: s not in S.OVER, "done": lambda s: s in S.OVER, "returned": lambda s: s in ("refused", "cancelled")}.get(show, lambda s: True)
    out += [c for c in _chat_orders(db, u) if (not before or c["at"] < before) and over(c["parts"][0]["state"]) and all(x in (c["number"] + " ".join(l["name"] for l in c["parts"][0]["lines"])).lower() for x in q.lower().split())]; out.sort(key=lambda x: -x["at"])
    return {"items": out[:limit], "next": str(out[limit - 1]["at"]) if len(out) > limit else None}

class OutsideIn(BaseModel): productId: str = ID
@router.post("/shop/orders/outside")
def outside(b: OutsideIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """"I bought it": the person's own note. The store isn't told and no sum is claimed."""
    B.need(db, u); r = V.one(db, u, b.productId)
    if not r: raise HTTPException(404, "Not found")
    i, p, s = r; key = f"out-{p.id}-{M.now_ms() // B.DAY}"
    if o := db.scalar(select(O).where(O.buyer_id == u.id, O.key == key)): return OR.order_json(db, o, u)
    if "outside" not in V.Look(db, u).order_ways(i, s): raise HTTPException(404, "Not found")
    o = O(number=OR._number(), buyer_id=u.id, key=key, way="outside", url=_page(db, i, s)["url"], costs=[], place={}); db.add(o); db.flush(); x = P(order_id=o.id, store_id=s.id, seller_id=s.owner_id, service="standard", quote={}, steps=[{"to": "placed", "at": M.now_ms(), "who": "B", "by": u.id}]); db.add(x); db.flush()
    db.add(LN(part_id=x.id, product_id=p.id, name=p.title[:120], picture=(i.pictures or [None])[0], qty=1, price=p.price, combo=[])); db.flush(); out = OR.order_json(db, o, u); db.commit(); return out

@router.get("/shop/orders/{oid}")
def one_order(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if oid.startswith("biz-"):
        if c := next((c for c in _chat_orders(db, u) if c["id"] == oid), None): return c
        raise HTTPException(404, "Not found")
    return OR.order_json(db, _mine(db, u, oid), u)

class WhyIn(BaseModel): why: str = Field("", max_length=300)
@router.post("/shop/orders/{oid}/parts/{pid}/cancel")
def cancel(oid: str, pid: str, b: WhyIn | None = None, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    o, p = _part(db, u, oid, pid); OR.move(db, p.id, "cancelled", u.id, "B", b.why if b else ""); out = OR.order_json(db, o, u); db.commit(); return out

@router.post("/shop/orders/{oid}/parts/{pid}/cancel-ask")
def ask_cancel(oid: str, pid: str, b: WhyIn | None = None, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """shopCancelAsk (OFF): after the store said yes, the buyer asks it to cancel. The order says so until the store answers."""
    o, p = _part(db, u, oid, pid); OR.ask_cancel(db, o, p.id, u, b.why if b else ""); out = OR.order_json(db, o, u); db.commit(); return out

class ProblemIn(BaseModel): what: Literal["damaged", "wrong", "missing", "spoilt", "other", "unwanted", "size"]; text: str = Field("", max_length=1000); media: list[str] = Field(default_factory=list, max_length=6); want: Literal["money", "new"]; lineId: str | None = Field(None, max_length=40)
@router.post("/shop/orders/{oid}/parts/{pid}/problem")
def problem(oid: str, pid: str, b: ProblemIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Always possible after delivery for the days the admin set, also for a product without return."""
    o, _ = _part(db, u, oid, pid); p = db.scalar(select(P).where(P.id == pid).with_for_update().execution_options(populate_existing=True))
    if o.way == "outside": raise HTTPException(409, "Ask the store where you bought it")
    if p.state != "delivered": raise HTTPException(409, "You can report it once it has come")
    if b.what in ("unwanted", "size"):      # a return without a fault (owner 19 Dec, shopReturns OFF): one product, that has a return, within its days
        st = db.get(ST, p.store_id)
        if not B.on(db, u, "shopReturns", st): raise HTTPException(404, "Not available")
        ln = db.scalar(select(LN).where(LN.id == b.lineId, LN.part_id == pid)) if b.lineId else None
        if not ln: raise HTTPException(422, "Choose the product to return")
        it = db.get(S.ShopItem, ln.product_id) if getattr(ln, "product_id", None) else None
        if ln.no_return or (it and it.no_return): raise HTTPException(409, "This product has no return")
        if M.now_ms() > p.state_at + ((it.return_days if it and it.return_days else None) or B.rule(db, "returnDays", st) or 0) * B.DAY: raise HTTPException(409, "The days to return it have passed")
    elif M.now_ms() > p.state_at + (p.report_days or B.rule(db, "reportDays", db.get(ST, p.store_id))) * B.DAY: raise HTTPException(409, "The time to report has passed. Write to the store or to Help")
    if db.scalar(select(S.ShopProblem.id).where(S.ShopProblem.part_id == pid, S.ShopProblem.state.in_(("open", "staff"))).limit(1)): raise HTTPException(409, "You told the store already. It has to answer first")
    if b.lineId and not db.scalar(select(LN.id).where(LN.id == b.lineId, LN.part_id == pid)): raise HTTPException(404, "That product is not in this order")
    db.add(S.ShopProblem(part_id=pid, line_id=b.lineId, buyer_id=u.id, what=b.what, text=b.text.strip(), media=B.private_files(db, u, b.media, 6, pid), want=b.want)); s = db.get(ST, p.store_id)
    for uid in B.people_of(db, s, "orders", "help"): B.tell(db, uid, "A buyer reports a problem", o.number, "ShopStoreOrders", s.id)
    db.flush(); out = OR.order_json(db, o, u); db.commit(); return out

@router.post("/shop/orders/{oid}/parts/{pid}/problem/staff")
def to_staff(oid: str, pid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """The store said no, or nothing for two days: a person of LoopVib looks at it."""
    o, _ = _part(db, u, oid, pid); r = db.scalar(select(S.ShopProblem).where(S.ShopProblem.part_id == pid).order_by(S.ShopProblem.at.desc()).limit(1).with_for_update())
    if not r: raise HTTPException(404, "Not found")
    if r.state != "staff":
        if r.state != "refused" and not (r.state == "open" and M.now_ms() > r.at + 2 * B.DAY): raise HTTPException(409, "The store has two days to answer first")
        r.state = "staff"
    db.flush(); out = OR.order_json(db, o, u); db.commit(); return out


# ---------------------------------------------------------------- offers, points, wishes, my shops, the same again
@router.get("/shop/offers")
def offers(u: M.User = Depends(current_user), db: Session = Depends(get_db)): B.need(db, u, "shopOffers"); return offers_json(db, u, V.Look(db, u))

@router.get("/shop/points")
def points(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    B.need(db, u, "shopRewards"); now = M.now_ms(); T = S.ShopPointLine; rows = list(db.scalars(select(T).where(T.user_id == u.id).order_by(T.at.desc()).limit(100))); live = or_(T.ends_at.is_(None), T.ends_at > now)
    return {"points": max(0, db.scalar(select(func.coalesce(func.sum(T.points), 0)).where(T.user_id == u.id, live))), "worth": None, "endsAt": db.scalar(select(func.min(T.ends_at)).where(T.user_id == u.id, T.ends_at > now, T.points > 0)), "lines": [{"id": r.id, "name": r.name, "points": r.points, "at": r.at} for r in rows]}

@router.get("/shop/wishes")
def wishes(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    B.need(db, u, "shopWishes"); return _cards(db, _look(db, u)[0], V.many(db, u, list(db.scalars(select(S.ShopWish.product_id).where(S.ShopWish.user_id == u.id).order_by(S.ShopWish.at.desc()).limit(200)))))
@router.put("/shop/wishes/{pid}")
def wish(pid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from .kvutil import insert_once
    B.need(db, u, "shopWishes")
    if not V.one(db, u, pid): raise HTTPException(404, "Not found")
    if db.scalar(select(func.count()).select_from(S.ShopWish).where(S.ShopWish.user_id == u.id)) >= 200: raise HTTPException(409, "Your wish list is full")
    insert_once(db, S.ShopWish, user_id=u.id, product_id=pid, at=M.now_ms()); db.commit(); return {"ok": True}
@router.delete("/shop/wishes/{pid}")
def unwish(pid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    if r := db.get(S.ShopWish, (u.id, pid)): db.delete(r); db.commit()
    return {"ok": True}

@router.get("/shop/my-shops")
def my_shops(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    B.need(db, u); at = C.point(_look(db, u)[1]); ids = select(P.store_id).join(O, O.id == P.order_id).where(O.buyer_id == u.id, O.way != "outside")
    return [store_json(db, s, at) for s in db.scalars(select(ST).join(M.User, M.User.id == ST.owner_id).where(ST.id.in_(ids), *V.visible(u)[2:]).order_by(ST.name).limit(100))]

def _tell(db: Session, u: M.User, s: S.ShopStore | None, pid: str = "", variant: str = "") -> dict:
    from .kvutil import insert_once
    if not s or s.state not in ("open", "paused") or B.seller_gone(db, u, s): raise HTTPException(404, "Not found")
    if db.scalar(select(func.count()).select_from(S.ShopTell).where(S.ShopTell.user_id == u.id)) >= 100: raise HTTPException(409, "You asked for 100 things already")
    now = M.now_ms(); insert_once(db, S.ShopTell, id=M.nid("stl"), user_id=u.id, store_id=s.id, product_id=pid, variant_id=variant, until=max(now, C.MR.rows(db, [pid]).get(pid, {}).get("from") or 0) + B.rule(db, "backInStockDays", s) * B.DAY, at=now); db.commit(); return {"ok": True}
@router.put("/shop/products/{pid}/tell")
def tell_product(pid: str, variant: str = Query("", max_length=40), u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """"Tell me when it is back": one notification, then it is over."""
    B.need(db, u, "shopBack"); r = V.one(db, u, pid)
    if variant and not db.scalar(select(S.ShopVariant.id).where(S.ShopVariant.id == variant, S.ShopVariant.product_id == pid)): raise HTTPException(404, "Not found")
    return _tell(db, u, r[2] if r else None, pid, variant)
@router.put("/shop/stores/{sid}/tell")
def tell_store(sid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)): B.need(db, u, "shopBack"); return _tell(db, u, db.get(ST, sid))
def _tell_no(db: Session, *w) -> dict: from sqlalchemy import delete; db.execute(delete(S.ShopTell).where(*w)); db.commit(); return {"ok": True}
@router.delete("/shop/products/{pid}/tell")
def tell_product_no(pid: str, variant: str = Query("", max_length=40), u: M.User = Depends(WRITE), db: Session = Depends(get_db)): return _tell_no(db, S.ShopTell.user_id == u.id, S.ShopTell.product_id == pid, *([S.ShopTell.variant_id == variant] if variant else []))
@router.delete("/shop/stores/{sid}/tell")
def tell_store_no(sid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)): return _tell_no(db, S.ShopTell.user_id == u.id, S.ShopTell.store_id == sid, S.ShopTell.product_id == "")

class RepeatLine(BaseModel): productId: str = ID; variantId: str | None = Field(None, max_length=40); qty: int = Field(ge=1, le=99)
class RepeatIn(BaseModel):
    lines: list[RepeatLine] = Field(min_length=1, max_length=20); every: Literal["day", "week"]; days: list[int] = Field(default_factory=list, max_length=7); minute: int = Field(420, ge=0, le=1439); addressId: str = ID; service: Literal["quick", "standard", "collect"] = "standard"
class RepeatPatch(BaseModel): state: Literal["on", "paused"] | None = None; pricesOk: bool = False; addressId: str | None = Field(None, max_length=40)
def _repeat(db: Session, r: S.ShopRepeat) -> dict:
    names = dict(db.execute(select(M.Product.id, M.Product.title).where(M.Product.id.in_([x["productId"] for x in r.lines]))).all()); return {"id": r.id, "lines": [{**x, "name": names.get(x["productId"], "")} for x in r.lines], "every": r.every, "days": r.days, "minute": r.minute, "addressId": r.address_id, "service": r.service, "nextAt": r.next_at if r.state == "on" else None, "state": r.state}
def _prices(db: Session, u: M.User, lines: list[dict]) -> list[dict]:
    rows = V.many(db, u, [x["productId"] for x in lines]); L = V.Look(db, u).load(rows); by = {r[0].product_id: r for r in rows}; out = []
    for x in lines:
        r = by.get(x["productId"]); v = next((v for v in L.sizes(x["productId"]) if v.id == x.get("variantId")), None); price = L.price(r[0], r[1], v, x["qty"]) if r else None
        if not r or price is None or (L.sizes(x["productId"]) and not v) or r[2].owner_id == u.id: raise HTTPException(409, "Something in this list can't be bought now")
        out.append({"productId": x["productId"], "variantId": x.get("variantId"), "qty": x["qty"], "price": price})
    return out

@router.get("/shop/repeats")
def repeats(u: M.User = Depends(current_user), db: Session = Depends(get_db)): return [_repeat(db, r) for r in db.scalars(select(S.ShopRepeat).where(S.ShopRepeat.user_id == u.id, S.ShopRepeat.state != "ended").order_by(S.ShopRepeat.at))]
@router.post("/shop/repeats")
def add_repeat(b: RepeatIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Each time a new order is made with that day's price, paid on delivery. Dearer than today: we ask first."""
    from .routes_trust import assert_not_restricted
    B.need(db, u, "shopRepeat"); assert_not_restricted(u); a = db.get(S.ShopAddress, b.addressId); days = sorted({d for d in b.days if 0 <= d <= 6})
    if not a or a.user_id != u.id: raise HTTPException(404, "Address not found")
    if b.every == "week" and not days: raise HTTPException(422, "Choose a day of the week")
    if db.scalar(select(func.count()).select_from(S.ShopRepeat).where(S.ShopRepeat.user_id == u.id, S.ShopRepeat.state != "ended")) >= 10: raise HTTPException(409, "You can have 10 of these")
    r = S.ShopRepeat(user_id=u.id, lines=_prices(db, u, [x.model_dump() for x in b.lines]), every=b.every, days=days, minute=b.minute, address_id=a.id, service=b.service, next_at=OR.next_time(b.every, days, b.minute, M.now_ms())); db.add(r); db.flush(); out = _repeat(db, r); db.commit(); return out
def _my_repeat(db: Session, u: M.User, rid: str) -> S.ShopRepeat:
    r = db.scalar(select(S.ShopRepeat).where(S.ShopRepeat.id == rid, S.ShopRepeat.user_id == u.id, S.ShopRepeat.state != "ended").with_for_update())
    if not r: raise HTTPException(404, "Not found")
    return r
@router.patch("/shop/repeats/{rid}")
def patch_repeat(rid: str, b: RepeatPatch, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    r = _my_repeat(db, u, rid)
    if b.addressId: r.address_id = b.addressId
    if (a := db.get(S.ShopAddress, r.address_id or "")) is None or a.user_id != u.id:
        if b.addressId or b.state == "on": raise HTTPException(409, "Choose one of your addresses first")
    if b.state == "on":
        B.need(db, u, "shopRepeat"); now = _prices(db, u, r.lines); old = {(x["productId"], x.get("variantId")): x["price"] for x in r.lines}
        if not b.pricesOk and (up := [x for x in now if x["price"] > old[(x["productId"], x["variantId"])]]): raise HTTPException(409, {"code": "changed", "message": "The price changed. Say yes to the new one first", "lines": up})
        r.lines, r.state, r.next_at = now, "on", OR.next_time(r.every, r.days or [], r.minute, M.now_ms())
    elif b.state == "paused": r.state = "paused"
    out = _repeat(db, r); db.commit(); return out
@router.delete("/shop/repeats/{rid}")
def end_repeat(rid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)): _my_repeat(db, u, rid).state = "ended"; db.commit(); return {"ok": True}
