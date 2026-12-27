"""The shop, the store's side (SHOP_API.md section 6). Whoever works in a store sees only that store, with the right of their work (shop_base.store_of).
New stores, products and sizes need the switch; orders, stock and answers to buyers go on when it is OFF, so that nothing that was begun is left open."""
import hashlib, re, secrets
from typing import Literal
from urllib.parse import urlsplit
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_base as B, shop_checks as CK, shop_guides as G, shop_links as L, shop_needs as N, shop_orders as OR, shop_stock as K
from .crypto_store import decrypt
from .db import get_db
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["shop-store"]); I, ST, O, P, LN = S.ShopItem, S.ShopStore, S.ShopOrder, S.ShopOrderPart, S.ShopOrderLine
WRITE = write_limit("shop"); KEY = r"^[A-Za-z0-9_-]{8,60}$"; Price = Field(None, ge=1, le=10_000_000_00)
Service = Literal["quick", "standard", "courier", "collect"]; OrderWay = Literal["loopvib", "outside", "store"]
CHECKED = ("name", "kind", "address", "pin", "siteUrl", "appUrl"); OWN = ("days", "holidays", "busyMin", "cancelAfterYes", "print", "booking", "quickPins", "quickHours", "streetRun")      # what staff said yes to; the store's own settings

def link(url: str | None) -> str | None:
    """The store's own page or app: plain https. Our list of stores is asked when a buyer opens it (shop_links.opens), because a new store isn't open yet here."""
    if not url: return None
    try: u = urlsplit(url.strip()); ok = u.scheme == "https" and u.hostname and "." in u.hostname and not u.username and not u.password and u.port in (None, 443) and not re.fullmatch(r"[\d.]+", u.hostname)
    except ValueError: ok = False
    if not ok: raise HTTPException(422, "Use a full https address")
    return url.strip()

# ---------------------------------------------------------------- the store
class StoreIn(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=80); kind: str | None = Field(None, max_length=40); about: str | None = Field(None, max_length=600); logo: str | None = Field(None, max_length=200); banner: str | None = Field(None, max_length=200)
    address: str | None = Field(None, max_length=300); pin: str | None = Field(None, pattern=r"^[1-9][0-9]{5}$"); lat: float | None = Field(None, ge=-90, le=90); lng: float | None = Field(None, ge=-180, le=180); hours: dict | None = None
    services: list[Service] | None = Field(None, max_length=4); orderWays: list[OrderWay] | None = Field(None, max_length=3); siteUrl: str | None = Field(None, max_length=300); appUrl: str | None = Field(None, max_length=300)
    quickKm: int | None = Field(None, ge=1, le=30); selfDelivery: bool | None = None; parentId: str | None = Field(None, max_length=40); settings: dict | None = None

def store_json(db: Session, s: S.ShopStore, role: str) -> dict:
    return {"id": s.id, "name": s.name, "kind": s.kind, "about": s.about, "logo": s.logo, "banner": s.banner, "state": s.state, "reason": s.reason or None, **B.open_now(s), "pausedUntil": s.paused_until, "address": s.address, "pin": s.pin, "town": s.town, "district": s.district, "stateCode": s.state_code, "lat": s.lat, "lng": s.lng,
            "hours": s.hours, "services": s.services, "orderWays": s.order_ways, "siteUrl": s.site_url, "appUrl": s.app_url, "selfDelivery": s.self_delivery, "quickKm": s.quick_km, "parentId": s.parent_id, "settings": {k: v for k, v in B.choices(s).items() if k in OWN}, "role": role, "at": s.at}

def _set(db: Session, u: M.User, s: S.ShopStore, b: StoreIn) -> set[str]:
    d = b.model_dump(exclude_unset=True); changed = set()
    for k in ("name", "kind", "about", "address"):
        if d.get(k) is not None and (v := d[k].strip()) != getattr(s, k): setattr(s, k, v); changed.add(k)
    for k, c in (("siteUrl", "site_url"), ("appUrl", "app_url")):
        if k in d and (v := link(d[k])) != getattr(s, c): setattr(s, c, v); changed.add(k)
    for k in ("logo", "banner"):
        if k in d and d[k] != getattr(s, k): B.files(db, u, [d[k]] if d[k] else [], 1); setattr(s, k, d[k]); changed.add(k)
    if d.get("pin") and d["pin"] != s.pin:
        w = B.where_pin(db, d["pin"]); s.pin = d["pin"]; s.state_code, s.district, s.town = w.get("state_code", ""), w.get("district", ""), w.get("town", ""); changed.add("pin")
    if d.get("lat") is not None and d.get("lng") is not None and (d["lat"], d["lng"]) != (s.lat, s.lng): s.lat, s.lng = d["lat"], d["lng"]; changed.add("place")
    if d.get("hours") is not None: s.hours = B.check_hours(d["hours"])
    for k, c in (("services", "services"), ("orderWays", "order_ways")):
        if d.get(k) is not None: setattr(s, c, list(dict.fromkeys(d[k])))
    if "quickKm" in d: s.quick_km = d["quickKm"]
    if d.get("selfDelivery") is not None: s.self_delivery = d["selfDelivery"]
    if d.get("settings") is not None:
        if set(d["settings"]) - {"days", "cancelAfterYes", "busyMin", "holidays", "quickPins", "quickHours", "streetRun"} or len(str(d["settings"])) > 8000: raise HTTPException(422, "Unknown setting")
        n = d["settings"].get("days")
        if n is not None and (isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 30): raise HTTPException(422, "Days to deliver: 1 to 30")
        n = d["settings"].get("busyMin")
        if n is not None and (isinstance(n, bool) or not isinstance(n, int) or not 0 <= n <= 120): raise HTTPException(422, "Busy: 0 to 120 minutes")
        if not isinstance(d["settings"].get("streetRun", False), bool): raise HTTPException(422, "Yes or no")
        if d["settings"].get("holidays") is not None: B.check_holidays(d["settings"]["holidays"])
        from .shop_zones import check
        check(d["settings"]); s.settings = {**(s.settings or {}), **d["settings"]}
    if d.get("parentId"):
        B.need(db, u, "shopBranches"); m = db.get(ST, d["parentId"])
        if not m or m.owner_id != u.id or m.id == s.id or m.parent_id: raise HTTPException(404, "The main store was not found")
        s.parent_id = m.id
    return changed

def _adult(db: Session, u: M.User):
    from .adult import is_known_adult
    from .routes_trust import assert_not_restricted
    assert_not_restricted(u)
    if not is_known_adult(u): raise HTTPException(403, "A store is for people aged 18 or over")

@router.get("/shop/mine")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    rows = B.mine(db, u); return {"items": [store_json(db, s, r) for s, r in rows], "roles": {s.id: r for s, r in rows}}

@router.post("/shop/stores")
def new_store(b: StoreIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from .models_ads import Advertiser
    B.need(db, u); _adult(db, u)
    if not b.name: raise HTTPException(422, "Give the store a name")
    w = B.where_pin(db, b.pin) if b.pin else {}; CK.may_join(db, u, b.kind or "", w.get("state_code", ""), w.get("district", ""))
    db.get(M.User, u.id, with_for_update=True)
    if db.scalar(select(func.count()).select_from(ST).where(ST.owner_id == u.id, ST.state != "closed")) >= 20: raise HTTPException(409, "You can have 20 stores")
    s = ST(owner_id=u.id, name=b.name, advertiser_id=db.scalar(select(Advertiser.id).where(Advertiser.owner_id == u.id)), services=[], order_ways=["loopvib"], hours={}, settings={}); db.add(s); db.flush(); _set(db, u, s, b); out = store_json(db, s, "owner"); db.commit(); return out

class StorePatch(StoreIn): again: bool = False
@router.patch("/shop/stores/{sid}")
def patch_store(sid: str, b: StorePatch, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Name, kind, address and own pages were checked by staff: changing one of them in an open store sends it to them again (again=true says the person knows)."""
    s = B.store_of(db, u, sid, "manager", lock=True); was = s.state
    if was in ("blocked", "closed"): raise HTTPException(409, "This store can't be changed now")
    hit = _set(db, u, s, b) & set(CHECKED)
    if hit and was in ("open", "paused"):
        if not b.again: raise HTTPException(409, {"code": "check_again", "message": "Staff have to check this again. Until then the store is closed for new orders", "fields": sorted(hit)})
        s.state, s.sent_at = "waiting", M.now_ms()
    s.version += 1; out = store_json(db, s, B.role_in(db, u, s)); db.commit(); return out

READY = (("address", "Add the address"), ("pin", "Add the PIN code"), ("hours", "Add the opening hours"), ("services", "Choose how orders are brought"), ("order_ways", "Choose how people order"))
class PauseIn(BaseModel): until: int | None = None
BEFORE_OPEN: list = [CK._missing]      # f(db, store) -> why it can't open yet, or None (shop_pay.may_sell: a plan or a fee, when the admin asks for one; shop_checks: who we may call)
@router.get("/shop/stores/{sid}/papers")
def papers(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What this store needs, what is optional, and how each paper stands. Added in the Trust vault (POST /me/trust/docs)."""
    return N.look(db, B.store_of(db, u, sid, "owner"))

@router.put("/shop/stores/{sid}/papers/{paper}/read")
def read_paper(sid: str, paper: str, u: M.User = Depends(write_limit("photo_sticker")), db: Session = Depends(get_db)):
    """RAJI looks at the paper that is in the vault: {paper, says}."""
    out = N.read(db, B.store_of(db, u, sid, "owner"), paper); db.commit(); return out

def _do(do: str, sid: str, b: PauseIn | None, u: M.User, db: Session) -> dict:
    s = B.store_of(db, u, sid, "owner" if do in ("send", "close") else "manager", lock=True); now = M.now_ms()
    if do == "send":
        if s.state == "waiting": return store_json(db, s, "owner")
        if s.state not in ("draft", "refused"): raise HTTPException(409, "This store was checked already")
        B.need(db, u); _adult(db, u)
        if s.decided_at is None: CK.may_join(db, u, s.kind, s.state_code, s.district)      # a store staff sent back may go on
        if miss := next((say for f, say in READY if not getattr(s, f)), None): raise HTTPException(422, miss)
        r = N.look(db, s, [s.kind])
        if r["closed"]: raise HTTPException(409, "This kind of store isn't open on LoopVib yet")
        if lack := CK.lack(db, s, r["papers"]) or next((p for p in r["papers"] if not N.fine(p) and p["state"] in ("missing", "again", "ended")), None): raise HTTPException(409, {"code": "paper", "message": f"Add your {lack['name']} first", "paper": lack["paper"]})
        if why := next((w for f in BEFORE_OPEN if (w := f(db, s))), None): raise HTTPException(409, why)
        G.must_see(db, u, "store", "open", G.kinds_of(s))
        s.state, s.sent_at, s.reason = "open" if r["ok"] and r["by"] == "raji" else "waiting", now, ""      # RAJI alone: open at once, a person looks at it afterwards
        if s.state == "open":
            from .shop_desks import ON_STORE
            for f in ON_STORE: f(db, s, "yes")
    elif do == "pause":
        if s.state not in ("open", "paused"): raise HTTPException(409, "This store isn't open")
        if b and b.until:
            if not now < b.until <= now + 60 * B.DAY: raise HTTPException(422, "Choose a time in the next 60 days")
            s.state, s.paused_until = "open", b.until
        else: s.state, s.paused_until = "paused", None
    elif do == "open":
        if s.state not in ("open", "paused"): raise HTTPException(409, "Staff have to say yes first")
        s.state, s.paused_until = "open", None
    elif s.state != "closed":
        if db.scalar(select(func.count()).select_from(P).join(O, O.id == P.order_id).where(P.store_id == sid, P.state.not_in(S.OVER), O.way != "outside", O.pay_state.in_(("none", "paid")))): raise HTTPException(409, "Finish the open orders first")
        s.state = "closed"
        for i, p in db.execute(select(I, M.Product).join(M.Product, M.Product.id == I.product_id).where(I.store_id == sid)): i.state = "hidden" if i.state != "blocked" else i.state; p.active = False
    audit(db, u.handle, f"shop.store.{do}", sid); out = store_json(db, s, B.role_in(db, u, s)); db.commit(); return out

@router.post("/shop/stores/{sid}/send")
def send_store(sid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)): return _do("send", sid, None, u, db)
@router.post("/shop/stores/{sid}/pause")
def pause_store(sid: str, b: PauseIn | None = None, u: M.User = Depends(WRITE), db: Session = Depends(get_db)): return _do("pause", sid, b, u, db)
@router.post("/shop/stores/{sid}/open")
def open_store(sid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)): return _do("open", sid, None, u, db)
@router.post("/shop/stores/{sid}/close")
def close_store(sid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)): return _do("close", sid, None, u, db)

@router.get("/shop/stores/{sid}/staff")
def staff(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .leaving import gone_for
    s = B.store_of(db, u, sid, "owner"); return [{"id": w.id, "name": w.name, "handle": w.handle, "role": r.role, "at": r.at} for r, w in db.execute(select(S.ShopStaff, M.User).join(M.User, M.User.id == S.ShopStaff.user_id).where(S.ShopStaff.store_id == s.id).order_by(S.ShopStaff.at)) if not gone_for(u, w)]
class RoleIn(BaseModel): role: Literal["manager", "products", "orders", "accounts", "help", "stock"]
@router.put("/shop/stores/{sid}/staff/{uid}")
def put_staff(sid: str, uid: str, b: RoleIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from .leaving import gone_for
    from .v2common import are_friends
    s = B.store_of(db, u, sid, "owner", lock=True); w = db.get(M.User, uid); r = db.get(S.ShopStaff, (sid, uid))
    if uid == u.id: raise HTTPException(400, "You are the owner")
    if gone_for(u, w) or (not r and not are_friends(db, u.id, uid)): raise HTTPException(404, "Choose one of your friends on LoopVib")      # nobody is put into a store by a stranger
    if r: r.role = b.role
    else:
        if db.scalar(select(func.count()).select_from(S.ShopStaff).where(S.ShopStaff.store_id == sid)) >= 50: raise HTTPException(409, "At most 50 people")
        from .shop_plan_limits import take
        if not take(db, s, "staff"): raise HTTPException(409, "Your plan has no more places for people in the store")
        db.add(S.ShopStaff(store_id=sid, user_id=uid, role=b.role)); B.tell(db, uid, "You work in a store now", s.name, "ShopStoreHome", sid)
    audit(db, u.handle, "shop.staff", f"{sid} {uid} {b.role}"); db.commit(); return {"ok": True}
@router.delete("/shop/stores/{sid}/staff/{uid}")
def drop_staff(sid: str, uid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """The owner takes somebody off; everybody may take themselves off."""
    if uid != u.id: B.store_of(db, u, sid, "owner")
    if r := db.get(S.ShopStaff, (sid, uid)): db.delete(r); audit(db, u.handle, "shop.staff_off", f"{sid} {uid}"); db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- products
class Detail(BaseModel): name: str = Field(min_length=1, max_length=40); value: str = Field(min_length=1, max_length=200)
class Inside(BaseModel): productId: str = Field(max_length=40); variantId: str | None = Field(None, max_length=40); qty: int = Field(ge=1, le=99)
class Step(BaseModel): model_config = {"populate_by_name": True}; from_: int = Field(alias="from", ge=2, le=100_000); price: int = Field(ge=1, le=10_000_000_00)
class ProductIn(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=120); about: str | None = Field(None, max_length=4000); price: int | None = Price; was: int | None = Price; kindId: str | None = Field(None, max_length=60); pictures: list[str] | None = Field(None, max_length=10); videos: list[str] | None = Field(None, max_length=3)
    unit: str | None = Field(None, max_length=30); brand: str | None = Field(None, max_length=60); sku: str | None = Field(None, max_length=60); barcode: str | None = Field(None, pattern=r"^\d{0,14}$"); grams: int | None = Field(None, ge=0, le=1_000_000); gstBps: int | None = Field(None, ge=0, le=4000); gstIncluded: bool | None = None; hsn: str | None = Field(None, pattern=r"^\d{0,8}$")
    details: list[Detail] | None = Field(None, max_length=30); services: list[Service] | None = Field(None, max_length=4); orderWays: list[OrderWay] | None = Field(None, max_length=3); url: str | None = Field(None, max_length=600); returnDays: int | None = Field(None, ge=0, le=365); noReturn: bool | None = None; age18: bool | None = None
    combo: list[Inside] | None = Field(None, max_length=20); bulk: list[Step] | None = Field(None, max_length=8); mostPerOrder: int | None = Field(None, ge=1, le=999); offeredLater: bool | None = None; state: Literal["draft", "live", "hidden"] | None = None; sure: bool = False      # sure: yes to "the price jumps" (shop_checks)
class ProductNew(ProductIn): name: str = Field(min_length=2, max_length=120); stock: int | None = Field(None, ge=0, le=1_000_000); lowAt: int | None = Field(None, ge=0, le=1_000_000); key: str = Field(pattern=KEY)
PLAIN = {"brand": "brand", "sku": "sku", "barcode": "barcode", "hsn": "hsn", "unit": "unit", "grams": "grams", "gstBps": "gst_bps", "gstIncluded": "gst_included", "services": "services", "orderWays": "order_ways", "returnDays": "return_days", "noReturn": "no_return", "age18": "age18", "mostPerOrder": "most_per_order", "offeredLater": "offered_later", "was": "was"}
NEVER_NULL = {"brand": "", "sku": "", "barcode": "", "hsn": "", "unit": "", "gstIncluded": True, "noReturn": False, "age18": False, "offeredLater": False}

def product_json(db: Session, i: S.ShopItem, p: M.Product, stock: dict, sizes: list[S.ShopVariant]) -> dict:
    st = stock.get((p.id, "")); return {"id": p.id, "storeId": i.store_id, "state": i.state, "reason": i.reason or None, "name": p.title, "about": p.desc, "price": p.price or None, "was": i.was, "kindId": i.kind_id, "pictures": i.pictures, "videos": i.videos, **{k: getattr(i, c) for k, c in PLAIN.items() if k != "was"}, "details": i.details, "url": i.url, "combo": i.combo, "bulk": i.bulk,
        "stock": st.on_hand - st.held if st else None, "onHand": st.on_hand if st else None, "lowAt": st.low_at if st else None, "sold": i.sold, "at": i.at, "updatedAt": i.updated_at, "variants": [{"id": v.id, "name": v.name, "options": v.options, "price": v.price, "was": v.was, "sku": v.sku, "barcode": v.barcode, "picture": v.picture, "active": v.active, "stock": K.free_of(stock.get((p.id, v.id)))} for v in sizes]}
def _jsons(db: Session, rows) -> list[dict]:
    ids = [p.id for _, p in rows]; stock = K.rows(db, [(i, "") for i in ids]); vs: dict = {}
    for v in db.scalars(select(S.ShopVariant).where(S.ShopVariant.product_id.in_(ids)).order_by(S.ShopVariant.pos)) if ids else (): vs.setdefault(v.product_id, []).append(v)
    return [product_json(db, i, p, stock, vs.get(p.id, [])) for i, p in rows]

def find_words(db: Session, s: S.ShopStore, i: S.ShopItem, p: M.Product) -> str:
    k = db.get(S.ShopKind, i.kind_id) if i.kind_id else None; return " ".join(x for x in (p.title, i.brand, k.name if k else "", i.sku, i.barcode, s.name) if x).lower()[:600]

def _fill(db: Session, u: M.User, s: S.ShopStore, i: S.ShopItem, p: M.Product, b: ProductIn, new: bool) -> bool:
    """Writes the fields; True when staff have to look at it (again): name, pictures, kind or link. Price, stock and the rest are the store's own."""
    d = b.model_dump(exclude_unset=True, by_alias=True); look = new; old = p.price
    if d.get("name") and d["name"].strip() != p.title: p.title = d["name"].strip(); look = True
    if d.get("about") is not None: p.desc = d["about"].strip()
    if "price" in d:
        if not new: CK.jumped(db, s, p.id, p.title, old, d["price"], b.sure)
        p.price = d["price"] or 0
        if not new: from .shop_prices import noted; noted(db, p, old)   # gap part 11: price history and alerts (OFF)
    if "kindId" in d and d["kindId"] != i.kind_id:
        if d["kindId"] and not ((k := db.get(S.ShopKind, d["kindId"])) and k.active): raise HTTPException(422, "Choose a kind from the list")
        i.kind_id = d["kindId"]; look = True
    for k in ("pictures", "videos"):
        if d.get(k) is not None and d[k] != getattr(i, k): setattr(i, k, B.files(db, u, d[k], 10 if k == "pictures" else 3, getattr(i, k) or [])); look = True
    p.preview_url = (i.pictures or [None])[0]
    if "url" in d and d["url"] != i.url:
        if d["url"]: B.need(db, u, "shopLinks", s)
        i.url, i.source_host = L.accept(db, u, s, d["url"]) if d["url"] else (None, ""); i.url_seen_at = None; look = True
    if ("age18" in d and i.age18 and not d["age18"]) or (d.get("brand") or "").strip().lower() not in ("", i.brand.lower()): look = True      # the 18+ mark taken off, or another brand: staff look again
    for k, c in PLAIN.items():
        if k in d: setattr(i, c, NEVER_NULL[k] if d[k] is None and k in NEVER_NULL else d[k])
    if d.get("details") is not None: i.details = d["details"]
    if d.get("bulk") is not None: i.bulk = sorted(d["bulk"], key=lambda x: x["from"])
    if d.get("combo") is not None:
        ids = {c["productId"] for c in d["combo"]}; mine = {x.product_id: x for x in db.scalars(select(I).where(I.product_id.in_(ids), I.store_id == s.id))} if ids else {}
        if ids: B.need(db, u, "shopCombos", s)
        if set(mine) != ids or p.id in ids or any(x.combo for x in mine.values()): raise HTTPException(422, "A combo is made of your own single products")
        for c in d["combo"]:
            sizes = set(db.scalars(select(S.ShopVariant.id).where(S.ShopVariant.product_id == c["productId"], S.ShopVariant.active.is_(True))))
            if (sizes or c.get("variantId")) and c.get("variantId") not in sizes: raise HTTPException(422, "Choose a size for every product in the combo")
        i.combo = d["combo"]
    if any(x.age18 for x in db.scalars(select(I).where(I.product_id.in_([c["productId"] for c in i.combo or []])))): i.age18 = True      # one thing for adults inside makes the whole set for adults
    if i.was is not None and p.price and i.was < p.price: raise HTTPException(422, "The price is above the printed price (MRP)")
    if (new or p.price != old) and p.price: db.add(S.ShopPrice(product_id=p.id, variant_id="", price=p.price))
    i.find = find_words(db, s, i, p); i.updated_at = M.now_ms(); return look

GONE = "The store's page is gone"      # vibeloop3's daily look writes it and takes it away
def _state(db: Session, s: S.ShopStore, i: S.ShopItem, p: M.Product, want: str | None, look: bool) -> None:
    if i.state == "blocked": raise HTTPException(409, "Staff have blocked this product")
    if want == "live" and i.reason == GONE and not look: raise HTTPException(409, "The page this product opens is gone. Change its link, or wait until it is back")
    if want == "draft" or (want == "hidden" and i.state == "live"): i.state = want      # hidden is only for what staff have seen: a draft that could hide would come back live without their yes
    ok = not B.rule(db, "checkProducts", s); seen = i.reason == "" and i.state in ("live", "hidden")
    if look and i.state in ("live", "hidden", "waiting", "refused"): i.state = ("live" if ok else "waiting") if i.state != "hidden" or want == "live" else ("hidden" if ok else "draft"); i.reason = ""
    elif want == "live": i.state = "live" if ok or seen else "waiting"; i.reason = ""
    if i.state == "live" and (why := N.stop(db, s, i.kind_id) or (None if N.brand_ok(db, s, i, p.title) else "Brand check")): i.state, i.reason = "waiting", why
    p.active = i.state == "live"

def _new(db: Session, u: M.User, s: S.ShopStore, b: ProductNew) -> tuple[S.ShopItem, M.Product]:
    pid = "prd_" + hashlib.sha256(f"{s.id}:{b.key}".encode()).hexdigest()[:24]
    if i := db.get(I, pid): return i, db.get(M.Product, pid)      # the same tap again
    if b.barcode and db.scalar(select(I.product_id).where(I.store_id == s.id, I.barcode == b.barcode).limit(1)): raise HTTPException(409, "You have a product with this barcode already")
    p = M.Product(id=pid, creator_id=s.owner_id, title=b.name.strip(), desc="", price=0, kind="physical", active=False); db.add(p); db.flush()
    i = I(product_id=pid, store_id=s.id, state="waiting", pictures=[], videos=[], details=[], combo=[], bulk=[]); db.add(i); db.flush(); _fill(db, u, s, i, p, b, True); _state(db, s, i, p, b.state, b.state not in ("draft", "hidden"))
    if b.state in ("draft", "hidden"): i.state, p.active = "draft", False
    if b.stock is not None: K.add(db, s, pid, "", b.stock, "fixed", f"new:{pid}", u.id).low_at = b.lowAt
    db.flush(); return i, p

def _own(db: Session, s: S.ShopStore, pid: str, lock: bool = True) -> tuple[S.ShopItem, M.Product]:
    i = db.get(I, pid, with_for_update=True, populate_existing=True) if lock else db.get(I, pid)
    if not i or i.store_id != s.id: raise HTTPException(404, "Product not found")
    return i, db.get(M.Product, pid)
def _may_sell(db: Session, u: M.User, sid: str) -> S.ShopStore:
    s = B.store_of(db, u, sid, "products"); B.need(db, u)
    if s.state in ("blocked", "closed"): raise HTTPException(409, "This store can't be changed now")
    return s

@router.get("/shop/stores/{sid}/products")
def products(sid: str, state: str = Query("", max_length=10), q: str = Query("", max_length=80), cursor: str = Query("", max_length=6), limit: int = Query(50, ge=1, le=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid); off = int(cursor) if cursor.isdigit() else 0; w = [I.store_id == s.id, *([I.state == state] if state else []), *(I.find.contains(x, autoescape=True) for x in q.lower().split()[:8])]
    rows = [tuple(r) for r in db.execute(select(I, M.Product).join(M.Product, M.Product.id == I.product_id).where(*w).order_by(I.at.desc(), I.product_id).offset(off).limit(limit + 1))]
    return {"items": _jsons(db, rows[:limit]), "total": db.scalar(select(func.count()).select_from(I).where(*w)), "next": str(off + limit) if len(rows) > limit else None}

@router.post("/shop/stores/{sid}/products")
def add_product(sid: str, b: ProductNew, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = _may_sell(db, u, sid); G.must_see(db, u, "store", "first", G.kinds_of(s)); r = _new(db, u, s, b); out = _jsons(db, [r])[0]; db.commit(); return out

class ManyIn(BaseModel): items: list[dict] = Field(min_length=1, max_length=200); key: str = Field(pattern=r"^[A-Za-z0-9_-]{8,40}$")
@router.post("/shop/stores/{sid}/products/many")
def add_many(sid: str, b: ManyIn, u: M.User = Depends(write_limit("shop_many")), db: Session = Depends(get_db)):
    """Each row answers for itself, in the order sent. The same key again changes nothing that is there."""
    s = _may_sell(db, u, sid); G.must_see(db, u, "store", "first", G.kinds_of(s)); out = []
    for n, row in enumerate(b.items):
        try:
            x = ProductNew.model_validate({**row, "key": f"{b.key}-{n}"})
            with db.begin_nested(): i, _ = _new(db, u, s, x)
            out.append({"ok": True, "id": i.product_id, "state": i.state})
        except ValidationError as e: f = e.errors()[0]; out.append({"ok": False, "why": f"{'.'.join(map(str, f['loc']))}: {f['msg']}"[:200]})
        except HTTPException as e: out.append({"ok": False, "why": e.detail if isinstance(e.detail, str) else e.detail.get("message", "Not possible")})
    db.commit(); return {"items": out}

@router.patch("/shop/stores/{sid}/products/{pid}")
def patch_product(sid: str, pid: str, b: ProductIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = _may_sell(db, u, sid); i, p = _own(db, s, pid); look = _fill(db, u, s, i, p, b, False); _state(db, s, i, p, b.state, look); db.flush(); out = _jsons(db, [(i, p)])[0]; db.commit(); return out

class VarIn(BaseModel): id: str | None = Field(None, max_length=40); name: str = Field(min_length=1, max_length=60); options: dict[str, str] = Field(default_factory=dict, max_length=5); price: int | None = Price; was: int | None = Price; sku: str = Field("", max_length=60); barcode: str = Field("", pattern=r"^\d{0,14}$"); picture: str | None = Field(None, max_length=200); stock: int | None = Field(None, ge=0, le=1_000_000)
class VarsIn(BaseModel): variants: list[VarIn] = Field(max_length=60); sure: bool = False
@router.put("/shop/stores/{sid}/products/{pid}/variants")
def put_variants(sid: str, pid: str, b: VarsIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """The whole list. One that isn't in it any more is switched off, not deleted: old orders still name it."""
    s = _may_sell(db, u, sid); i, p = _own(db, s, pid); have = {v.id: v for v in db.scalars(select(S.ShopVariant).where(S.ShopVariant.product_id == pid))}
    if len({x.name.strip().lower() for x in b.variants}) != len(b.variants): raise HTTPException(422, "Two sizes have the same name")
    if i.combo: raise HTTPException(409, "A combo has no sizes")
    keep = set(); look = False
    for n, x in enumerate(b.variants):
        if x.id and x.id not in have: raise HTTPException(404, "That size is not in this product")
        if x.was is not None and x.price and x.was < x.price: raise HTTPException(422, "The price is above the printed price (MRP)")
        v = have.get(x.id) or next((v for v in have.values() if v.name.lower() == x.name.strip().lower() and v.id not in keep), None) or S.ShopVariant(id=M.nid("svr"), product_id=pid, name=""); old = v.price
        if x.price != old and old: CK.jumped(db, s, pid, f"{p.title}, {x.name.strip()}", old, x.price, b.sure, v.id)
        if x.picture and x.picture != v.picture: B.files(db, u, [x.picture], 1); look = True
        v.name, v.options, v.price, v.was, v.sku, v.barcode, v.picture, v.pos, v.active = x.name.strip(), x.options, x.price, x.was, x.sku, x.barcode, x.picture, n, True; db.add(v); db.flush(); keep.add(v.id)
        if x.price and x.price != old: db.add(S.ShopPrice(product_id=pid, variant_id=v.id, price=x.price))
        if x.stock is not None: K.add(db, s, pid, v.id, x.stock, "fixed", f"v:{secrets.token_hex(8)}", u.id)
    for k, v in have.items():
        if k not in keep: v.active = False
    if look: _state(db, s, i, p, None, True)      # a new picture is looked at, also on a size
    i.updated_at = M.now_ms(); db.flush(); out = _jsons(db, [(i, p)])[0]; db.commit(); return out


# ---------------------------------------------------------------- stock
@router.get("/shop/stores/{sid}/stock")
def stock(sid: str, low: bool = False, q: str = Query("", max_length=80), cursor: str = Query("", max_length=6), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, ("stock", "products", "orders")); T = S.ShopStock; off = int(cursor) if cursor.isdigit() else 0
    w = [T.store_id == s.id, *([T.low_at.isnot(None), T.on_hand - T.held <= T.low_at] if low else []), *(I.find.contains(x, autoescape=True) for x in q.lower().split()[:8])]
    rows = db.execute(select(T, M.Product.title, S.ShopVariant.name).join(I, I.product_id == T.product_id).join(M.Product, M.Product.id == T.product_id).outerjoin(S.ShopVariant, S.ShopVariant.id == T.variant_id).where(*w).order_by(M.Product.title, T.id).offset(off).limit(101)).all()
    return {"items": [{"productId": r.product_id, "variantId": r.variant_id or None, "name": n + (f", {v}" if v else ""), "onHand": r.on_hand, "held": r.held, "free": r.on_hand - r.held, "damaged": r.damaged, "lowAt": r.low_at} for r, n, v in rows[:100]], "next": str(off + 100) if len(rows) > 100 else None}

class StockIn(BaseModel): productId: str = Field(max_length=40); variantId: str | None = Field(None, max_length=40); kind: Literal["in", "out", "fixed", "damaged", "back", "moved"]; qty: int = Field(ge=0, le=1_000_000); key: str = Field(pattern=KEY); note: str = Field("", max_length=200); lowAt: int | None = Field(None, ge=0, le=1_000_000)
def change_stock(db: Session, s: S.ShopStore, b: StockIn, by: str) -> dict:
    _own(db, s, b.productId, False)
    if b.variantId and not db.scalar(select(S.ShopVariant.id).where(S.ShopVariant.id == b.variantId, S.ShopVariant.product_id == b.productId)): raise HTTPException(404, "That size is not in this product")
    r = K.add(db, s, b.productId, b.variantId or "", b.qty, b.kind, b.key, by, b.note)
    if "lowAt" in b.model_fields_set: r.low_at = b.lowAt
    db.flush(); return {"productId": r.product_id, "variantId": r.variant_id or None, "onHand": r.on_hand, "held": r.held, "free": r.on_hand - r.held, "damaged": r.damaged, "lowAt": r.low_at}
@router.post("/shop/stores/{sid}/stock")
def post_stock(sid: str, b: StockIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)): out = change_stock(db, B.store_of(db, u, sid, "stock"), b, u.id); db.commit(); return out
# vibeloop8 UX (shopQuickStock, OFF): sold out or back, with one tap in the list of products. Off: the shelf count goes to what is being bought now, and the count before is kept;
# back: that count again. One that wasn't counted, or was sold out by orders, needs a number: nothing is guessed.
from . import shop_admin as _SA  # noqa: E402
from .config_resolver import BASE as _BASE  # noqa: E402
from .feature_registry import META as _META  # noqa: E402
_SA.PARTS.setdefault("shopQuickStock", ("Sold out with one tap", "In the list of products a store marks one sold out or back in stock with one tap; the count before is kept.", "Who sells"))
_BASE["features"].setdefault("shopQuickStock", False); _META.setdefault("shopQuickStock", ("core", "vibeloop8", "normal", [_SA.MASTER]))
class InStockIn(BaseModel): on: bool; qty: int | None = Field(None, ge=1, le=1_000_000); key: str = Field(pattern=KEY)
@router.put("/shop/stores/{sid}/products/{pid}/in-stock")
def in_stock(sid: str, pid: str, b: InStockIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    s = B.store_of(db, u, sid, "stock")
    if not B.on(db, u, "shopQuickStock", s): raise HTTPException(404, "Not available")
    i, p = _own(db, s, pid, False); vs = [v.id for v in db.scalars(select(S.ShopVariant).where(S.ShopVariant.product_id == pid, S.ShopVariant.active.is_(True)).order_by(S.ShopVariant.id))] or [""]
    rs = K.rows(db, [(pid, v) for v in vs]); r = kv_lock(db, "shop_instock", pid, {}); kept = dict(r.value or {})
    if not b.on:
        if not kept: r.value = {v or "_": K.free_of(rs.get((pid, v))) for v in vs}      # None: it wasn't counted
        for v in vs: x = rs.get((pid, v)); K.add(db, s, pid, v, x.held if x else 0, "fixed", f"{b.key}:{v or '_'}", u.id, "Sold out")
    else:
        if any(not kept.get(v or "_") for v in vs) and not b.qty: raise HTTPException(422, "How many do you have?")
        for v in vs: x = rs.get((pid, v)); K.add(db, s, pid, v, (x.held if x else 0) + (kept.get(v or "_") or b.qty), "fixed", f"{b.key}:{v or '_'}", u.id, "Back in stock")
        r.value = {}
    db.flush(); out = _jsons(db, [(i, p)])[0]; db.commit(); return out

@router.get("/shop/stores/{sid}/stock/{pid}")
def stock_lines(sid: str, pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, "stock"); T = S.ShopStockMove
    return [{"kind": m.kind, "qty": m.qty, "note": m.note, "variantId": v or None, "at": m.at} for m, v in db.execute(select(T, S.ShopStock.variant_id).join(S.ShopStock, S.ShopStock.id == T.stock_id).where(S.ShopStock.store_id == s.id, S.ShopStock.product_id == pid).order_by(T.at.desc(), T.id).limit(200))]


# ---------------------------------------------------------------- orders of the store
SEEN = (O.pay_state.in_(("none", "paid", "back_part", "back_all")), O.way != "outside")      # unpaid ones and "I bought it outside" are not the store's
def next_of(o: O, p: P, s: S.ShopStore) -> list[str]:
    out = [to for (f, to), who in OR.MOVES.items() if f == p.state and "S" in who]
    if p.state == "packed": out = ["delivered"] if p.service == "collect" else ["picked_up"] if p.service == "courier" or s.self_delivery or o.way == "store" else []      # LoopVib's driver picks it up
    if p.state == "picked_up" and not (p.service == "courier" or s.self_delivery or o.way == "store"): out = []
    return out

def part_json(db: Session, o: O, p: P, s: S.ShopStore, me: M.User, full: bool = False) -> dict:
    """The store's view. Name, address and phone only while the part is open, and the phone only when the store itself brings it or the buyer asked for a call."""
    from .shop_pay import told
    from .leaving import gone_for
    b = db.get(M.User, o.buyer_id); ls = list(db.scalars(select(LN).where(LN.part_id == p.id).order_by(LN.id))); off = p.state in S.OVER; a = B.unseal(o.address) if not off and full else {}
    who = None if gone_for(me, b) else {"id": b.id, "name": b.name} if not off else {"id": b.id, "name": b.name.split(" ")[0]}; calls = s.self_delivery or o.call_on_arrival or p.service == "courier"; pl = o.place or {}
    out = {"id": p.id, "orderId": o.id, "number": o.number, "at": p.at, "way": o.way, "payWay": o.pay_way, "payState": o.pay_state, "state": p.state, "stateAt": p.state_at, "service": p.service, "answerBy": p.answer_by, "laterAt": o.later_at, "total": p.total or 0, "buyer": who, "town": pl.get("town") or None if p.service != "collect" else None,
           "lines": [{"id": l.id, "productId": l.product_id, "name": l.name, "variant": l.variant or None, "picture": l.picture, "qty": l.qty, "price": l.price, "combo": l.combo} for l in ls], "next": next_of(o, p, s), "collectCash": OR.store_total(o, p, OR.parts_of(db, o)[0].id == p.id) if o.pay_way == "cash" and not off else None, "missing": dict((p.quote or {}).get("missing") or {}), "ifMissing": (p.quote or {}).get("ifMissing"), "cashBy": "store" if p.service in ("collect", "courier") or s.self_delivery or o.way == "store" else "driver"}      # who brings it takes the cash
    from .shop_order_split import packets_of
    out |= packets_of(db, p)
    if st := (p.quote or {}).get("street"): from .shop_street import tag; out["street"] = tag(db, p.store_id, st["run"])      # what is brought in one trip
    if B.on(db, me, "shopCancelAsk", s) and (v := OR.asked(db, p.id)): out["cancelAsk"] = OR.ask_json(v)
    if full:
        from .shop_order_times import for_store
        out |= for_store(db, me, o, p, s)
        out |= {"address": {"name": a.get("name", ""), "text": a.get("text", ""), "pin": pl.get("pin", ""), "phone": a.get("phone") if calls else None, "lat": pl.get("lat"), "lng": pl.get("lng")} if a else None, "callOnArrival": o.call_on_arrival, "ifMissing": (p.quote or {}).get("ifMissing"), "steps": [{"state": x["to"], "at": x["at"], "why": x.get("why")} for x in p.steps or []],
                "photos": [{"step": x.step, "url": B.shown(db, me, x.media_url), "at": x.at} for x in db.scalars(select(S.ShopProof).where(S.ShopProof.part_id == p.id, S.ShopProof.gone_at.is_(None)).order_by(S.ShopProof.at))],
                "problems": [{"id": r.id, "what": r.what, "text": r.text, "media": [B.shown(db, me, m) for m in r.media], "want": r.want, "state": r.state, "answer": r.answer or None, "lineId": r.line_id, "at": r.at, **told(db, r), "comesBack": _back(db, r.id)} for r in db.scalars(select(S.ShopProblem).where(S.ShopProblem.part_id == p.id).order_by(S.ShopProblem.at))]}
    return out

@router.get("/shop/stores/{sid}/orders")
def orders(sid: str, state: str = Query("", max_length=12), q: str = Query("", max_length=60), cursor: str = Query("", max_length=20), limit: int = Query(30, ge=1, le=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """state: one of the part states, "problem", or nothing for all. The newest first."""
    s = B.store_of(db, u, sid, ("orders", "help", "accounts")); w = [P.store_id == s.id, *SEEN]
    if state == "problem": w.append(select(S.ShopProblem.id).where(S.ShopProblem.part_id == P.id, S.ShopProblem.state.in_(("open", "staff"))).exists())
    elif state: w.append(P.state == state)
    if cursor.isdigit(): w.append(P.at < int(cursor))
    for x in q.split()[:5]: w.append(or_(O.number.icontains(x, autoescape=True), select(LN.id).where(LN.part_id == P.id, LN.name.icontains(x, autoescape=True)).exists()))
    rows = db.execute(select(P, O).join(O, O.id == P.order_id).where(*w).order_by(P.at.desc(), P.id).limit(limit + 1)).all(); counts = dict(db.execute(select(P.state, func.count()).join(O, O.id == P.order_id).where(P.store_id == s.id, *SEEN).group_by(P.state)).all())
    counts["problem"] = db.scalar(select(func.count(func.distinct(S.ShopProblem.part_id))).join(P, P.id == S.ShopProblem.part_id).join(O, O.id == P.order_id).where(P.store_id == s.id, *SEEN, S.ShopProblem.state.in_(("open", "staff"))))
    return {"items": [part_json(db, o, p, s, u) for p, o in rows[:limit]], "counts": counts, "next": str(rows[limit - 1][0].at) if len(rows) > limit else None}

def _part(db: Session, s: S.ShopStore, pid: str, lock: bool = False) -> tuple[P, O]:
    p = db.get(P, pid, with_for_update=True, populate_existing=True) if lock else db.get(P, pid); o = db.get(O, p.order_id) if p else None
    if not p or p.store_id != s.id or o.way == "outside" or o.pay_state in ("waiting", "failed"): raise HTTPException(404, "Not found")
    return p, o
@router.get("/shop/stores/{sid}/orders/{pid}")
def one_order(sid: str, pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, ("orders", "help")); p, o = _part(db, s, pid); return part_json(db, o, p, s, u, True)

class CancelAnswerIn(BaseModel): yes: bool; why: str = Field("", max_length=300)
@router.post("/shop/stores/{sid}/cancel-ask/{pid}")
def answer_cancel(sid: str, pid: str, b: CancelAnswerIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """shopCancelAsk (OFF): the store says yes (the part is cancelled and the money goes back) or no (with why)."""
    s = B.store_of(db, u, sid, "orders"); p, o = _part(db, s, pid, True); OR.answer_cancel(db, s, o, p, u, b.yes, b.why); out = part_json(db, o, p, s, u, True); db.commit(); return out

STEP = {"accept": "accepted", "refuse": "refused", "packed": "packed", "picked_up": "picked_up", "delivered": "delivered", "came_back": "came_back", "cancel": "cancelled"}
class StepIn(BaseModel): why: str = Field("", max_length=300); code: str | None = Field(None, pattern=r"^\d{4,6}$"); media: list[str] = Field(default_factory=list, max_length=6); key: str = Field("", max_length=60)
@router.post("/shop/stores/{sid}/orders/{pid}/{step}")
def step(sid: str, pid: str, step: Literal["accept", "refuse", "packed", "picked_up", "delivered", "came_back", "cancel"], b: StepIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, "orders"); p, o = _part(db, s, pid, True); to = STEP[step]
    if p.state == to: return part_json(db, o, p, s, u, True)      # the same tap again
    if to not in next_of(o, p, s) and to != "cancelled": raise HTTPException(409, "This can't be done now. Open the order again to see what can")
    if to == "packed" and (v := OR.asked(db, p.id)) and v["state"] == "asked": raise HTTPException(409, "The buyer asked to cancel. Say yes or no first")
    if to == "packed" and not b.media: raise HTTPException(422, "Add a photo of the packed order")
    if to == "packed":
        from .shop_quick import waiting
        if waiting(p): raise HTTPException(409, "Wait for the buyer's answer about the swap")
    if to == "delivered":
        from .shop_order_times import needs
        sealed = p.collect_code if p.service == "collect" else p.door_code; n = needs(p)
        if not (n["collect"] if p.service == "collect" else n["door"]):      # the admin's rule when it was ordered: no code, so a photo
            if not b.media: raise HTTPException(422, "Add a photo")
        elif p.service == "collect" or b.code or not b.media:      # collecting always needs the code; at the door the code or a photo
            if p.code_tries >= B.rule(db, "codeTries", s): raise HTTPException(409, "Too many wrong codes. Ask LoopVib staff")
            if not b.code or not sealed or not secrets.compare_digest(b.code, decrypt(sealed)): p.code_tries += 1; db.commit(); raise HTTPException(400, "That is not the buyer's code")
    if b.media: OR.proof(db, p.id, to, b.media, u)
    OR.move(db, p.id, to, u.id, "S", b.why, b.key); out = part_json(db, o, p, s, u, True); db.commit(); return out

class AnswerIn(BaseModel): text: str = Field(min_length=2, max_length=1000); agree: bool
@router.post("/shop/stores/{sid}/orders/{pid}/problem/{rid}/answer")
def answer(sid: str, pid: str, rid: str, b: AnswerIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Yes: the money goes back or a new one is sent, as the buyer asked (vibeloop5 and the store do it from there). No: the buyer may ask LoopVib's staff."""
    s = B.store_of(db, u, sid, ("orders", "help")); p, o = _part(db, s, pid, True); r = db.get(S.ShopProblem, rid)
    if not r or r.part_id != p.id: raise HTTPException(404, "Not found")
    if r.state not in ("open", "staff"): raise HTTPException(409, "This was answered already")
    if r.state == "staff" and not b.agree: raise HTTPException(409, "Our staff are looking at it now")
    r.state, r.answer = "agreed" if b.agree else "refused", b.text.strip(); audit(db, u.handle, "shop.problem", f"{rid} {r.state}"); B.tell(db, o.buyer_id, "The store answered your report", f"{o.number}: {b.text.strip()}", "ShopOrder", o.id)
    for f in ON_PROBLEM: f(db, o, p, r)
    db.flush(); out = part_json(db, o, p, s, u, True); db.commit(); return out
def _back(db: Session, rid: str):
    from .shop_supply import return_of
    return return_of(db, rid)

ON_PROBLEM: list = []      # vibeloop5: f(db, order, part, problem) after a yes or no, in the same transaction
