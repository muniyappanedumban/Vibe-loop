"""The 29 parts from vl8's preview ideas (owner yes 21 Dec via vibeloop1). Every part starts OFF. Each one is its own switch, and works per person
and per state, district or store, through the switches that are already there:
shop, Vibe Store and home parts use SA.on (shop master, then the part, then open_at for the store's place); Lift parts use lift.on and lift.open_at.
No money moves in any of them. Numbers are admin settings (B.NUMBERS), never hard-coded. Each answer may carry "raji": a plain hint worked out
from the person's own data with simple rules, with no paid model. Ideas that already existed were left out (each is named in .coord/vl8_ideas_preview.md).

Shop      shopKhata   a store's own written credit book for a buyer (amounts are notes only)  GET|POST /shop/stores/{sid}/khata · GET /shop/stores/{sid}/khata/mine
          shopBottles bottles or cans a buyer still has to bring back                         GET|POST /shop/stores/{sid}/bottles · GET …/bottles/mine
          shopPool    neighbours on one PIN join the store's next delivery run (counts only)  GET|POST /shop/stores/{sid}/pool
          shopListMatch typed or photo-read list lines -> the store's live products           POST /shop/stores/{sid}/match
          shopStory   a 24-hour offer line on the store page                                  GET|PUT /shop/stores/{sid}/story
Vibe      storeTryHome ask for a home trial; the store says yes or no                         POST|GET /shop/stores/{sid}/try · POST …/try/{tid}/answer
          sizePassport one saved set of sizes                                                 GET|PUT /shop/me/sizes
          wishShare   a read-only link to the person's wish list                              POST /shop/me/wishes/share · GET /shop/wishes/{token}
          storeLive   a store's next live hour, shown on its page                             GET|PUT /shop/stores/{sid}/live-hour
          passportQuest this week's stores bought from, against the admin's target            GET /shop/me/quest
          shopLooks   saved looks made of products                                            GET|POST /shop/me/looks · DELETE /shop/me/looks/{lid}
          storeLevel  bronze, silver or gold from real finished orders and real stars         GET /shop/stores/{sid}/badge
          makerCorner handmade stores by state                                                PUT /shop/stores/{sid}/maker · GET /shop/makers?state=
Lift      liftCommute a saved weekly route                                                    GET|PUT /lift/me/commute
          liftLuggage, liftPets, liftSpot  notes on a lift: bag size, a pet, a photo of the pick-up spot  POST /lift/orders/{oid}/notes  (shown in the order)
          liftCheck   "Are you OK?" when a started lift has not moved for the admin's minutes POST /lift/orders/{oid}/check
          liftQueue   a fair queue of drivers at places the admin names                       GET /lift/queues · POST /lift/queues/{qid}/{join|leave}
          liftGreen   shared lifts and the admin's grams of CO2 saved for each one            GET /lift/me/green
Home      homeDays    a customer marks the days a regular helper came                         GET|POST /home/helpers/{sid}/days
          homeLeave   a helper asks for a day off; customers who booked them answer           GET|POST /home/helpers/{sid}/leave · POST …/leave/{lid}/answer
          homeMenu    a weekly menu for the cook                                              GET|PUT /home/helpers/{sid}/menu
          homeNeeds   the cook asks for groceries; the customer approves into their list      GET|POST /home/helpers/{sid}/needs · POST …/needs/approve
          homeSkills  skills a helper names; staff mark them seen                             GET|PUT /home/helpers/{sid}/skills · PUT /admin/home/skills/{sid}
          homeChecklist tasks for one visit; the helper ticks them                            GET|PUT /home/bookings/{bid}/checklist · POST …/checklist/{i}
          homeCard    a helper's ID card made from what LoopVib already checked               GET /home/helpers/{sid}/card
          homeGifts   a customer's own note of festival gifts given (no money moves)          GET|POST /home/helpers/{sid}/gifts
          homeCareLog a visit diary the helper writes for the family                          GET /home/bookings/{bid}/diary · POST …/diary/new
"""
import copy
import re
import secrets
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from . import lift as F, models as M, models_lift as L, models_shop as S, shop_admin as SA, shop_base as B
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .leaving import gone_for
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["more-parts"]); WRITE = write_limit("shop"); IST = timezone(timedelta(hours=5, minutes=30))
SHOP = {"shopKhata": ("Credit book", "A store writes what a buyer owes and what was settled. Notes only, no money moves.", "Ways to buy"),
        "shopBottles": ("Bottle returns", "A store notes bottles or cans to bring back; the buyer sees them.", "Ways to buy"),
        "shopPool": ("Street delivery run", "Neighbours on one PIN join the store's next run. Only counts are shown.", "Ways to deliver"),
        "shopListMatch": ("List to cart", "A typed or photo-read list finds the store's products.", "Ways to buy"),
        "shopStory": ("Store offer of the day", "A store shows one offer line for 24 hours.", "Extras"),
        "storeTryHome": ("Try at home", "A buyer asks to try clothes or shoes at home; the store says yes or no.", "Vibe Store"),
        "sizePassport": ("My sizes", "One saved set of sizes for every store.", "Vibe Store"),
        "wishShare": ("Share my wish list", "Family opens a read-only link to the wish list.", "Vibe Store"),
        "storeLive": ("Store live hour", "A store shows when it goes live next.", "Vibe Store"),
        "passportQuest": ("Weekly store quest", "Buy from the admin's number of stores this week for a Passport stamp.", "Vibe Store"),
        "shopLooks": ("My looks", "Products from different stores saved as one look.", "Vibe Store"),
        "storeLevel": ("Store levels", "Bronze, silver or gold from real orders and stars.", "Vibe Store"),
        "makerCorner": ("Handmade corner", "Handmade stores, by state.", "Vibe Store"),
        "homeDays": ("Helper days", "A customer marks the days a regular helper came.", "Home services"),
        "homeLeave": ("Helper leave", "A helper asks for a day off; customers answer.", "Home services"),
        "homeMenu": ("Menu for the cook", "A weekly menu the cook sees.", "Home services"),
        "homeNeeds": ("Cook's grocery list", "The cook asks; the customer approves.", "Home services"),
        "homeSkills": ("Helper skills", "Skills a helper names; staff mark them seen.", "Home services"),
        "homeChecklist": ("Visit checklist", "Tasks for a visit that the helper ticks.", "Home services"),
        "homeCard": ("Helper ID card", "A card made from what LoopVib already checked.", "Home services"),
        "homeGifts": ("Festival gift notes", "A customer's own notes of gifts given. No money moves.", "Home services"),
        "homeCareLog": ("Elder care diary", "The helper writes a note at each visit for the family.", "Home services")}
LIFT = {"liftCommute": ("Daily route", "A saved weekly route to look for lifts again quickly."), "liftLuggage": ("Bag size", "The person tells the driver the bag size."),
        "liftPets": ("Pets", "The person says a pet comes; drivers who accept pets see it."), "liftSpot": ("Pick-up photo", "A photo of the exact pick-up spot."),
        "liftCheck": ("Are you OK?", "When a started lift stops too long, the person is asked; Help calls 112 and tells staff."),
        "liftQueue": ("Driver queue", "A fair queue of drivers at places the admin names."), "liftGreen": ("Shared-lift savings", "Shared lifts and an estimate of CO2 saved.")}
for _k, _v in SHOP.items(): SA.PARTS[_k] = _v; BASE["features"].setdefault(_k, False); META.setdefault(_k, ("core", "vibeloop8", "normal", [SA.MASTER, "shopHome"] if _k.startswith("home") else [SA.MASTER]))
for _k, _v in LIFT.items(): F.PARTS.setdefault(_k, _v); BASE["features"].setdefault(_k, False); META.setdefault(_k, ("core", "vibeloop8", "normal", [F.MASTER]))
B.NUMBERS.update({"khataMost": (500_000, 1_000, 10_000_000, "Credit book: highest open amount for one buyer, in paise"), "poolMin": (30, 5, 240, "Street delivery run: minutes a run stays open"),
                  "questStores": (3, 1, 20, "Weekly store quest: stores to buy from"), "levelSilver": (50, 1, 100_000, "Store levels: finished orders for silver"),
                  "levelGold": (300, 2, 1_000_000, "Store levels: finished orders for gold"), "levelStars10": (40, 30, 50, "Store levels: lowest stars for silver and gold, times ten"),
                  "liftStillMin": (8, 2, 60, "Are you OK?: minutes without moving before the person is asked"), "liftCo2Grams": (0, 0, 10_000, "Shared-lift savings: grams of CO2 for one shared lift (0: not shown)"),
                  "careLogMost": (60, 5, 500, "Elder care diary: notes kept for one visit")})
SIZES = ("top", "bottom", "waist", "shoe", "kurta", "blouse", "kids")


# ---------------------------------------------------------------- shared
def _val(db: Session, ns: str, key: str) -> dict:
    r = db.get(M.KV, (ns, key)); return copy.deepcopy(r.value) if r and isinstance(r.value, dict) else {}
def _put(db: Session, ns: str, key: str, fn) -> dict:
    r = kv_lock(db, ns, key, {}); v = copy.deepcopy(r.value) if isinstance(r.value, dict) else {}; out = fn(v); r.value = v; return out
def _shop(db: Session, u: M.User, part: str, s: S.ShopStore | None = None) -> None:
    if not (B.on(db, u, "shop", s) and B.on(db, u, part, s)): raise HTTPException(404, "Not available")
def _home(db: Session, u: M.User, part: str, s: S.ShopStore | None) -> None:
    _shop(db, u, "shopHome", s); _shop(db, u, part, s)
def _lift(db: Session, u: M.User, part: str, state: str | None = None, district: str | None = None) -> None:
    if not (F.on(db, u, part) and F.open_at(db, part, state, district)): raise HTTPException(404, "Not available")
def _store(db: Session, sid: str) -> S.ShopStore:
    s = db.get(S.ShopStore, sid[:40])
    if not s or s.state not in ("open", "paused"): raise HTTPException(404, "Not found")
    return s
def _bought(db: Session, uid: str, sid: str) -> bool:
    return db.scalar(select(S.ShopOrderPart.id).join(S.ShopOrder, S.ShopOrder.id == S.ShopOrderPart.order_id).where(S.ShopOrder.buyer_id == uid, S.ShopOrderPart.store_id == sid).limit(1)) is not None
def _booked(db: Session, uid: str, sid: str) -> bool:
    return db.scalar(select(S.ShopBooking.id).where(S.ShopBooking.user_id == uid, S.ShopBooking.store_id == sid).limit(1)) is not None
def _today() -> str: return datetime.now(IST).date().isoformat()
def _rs(p: int) -> str: return f"\u20b9{p / 100:,.2f}"
def _new() -> str: return secrets.token_urlsafe(8)


# ---------------------------------------------------------------- shop: credit book and bottle returns (one book, two kinds)
class BookIn(BaseModel): buyer: str = Field(min_length=1, max_length=40); amount: int = Field(ge=-10**9, le=10**9); note: str = Field("", max_length=120)
BOOKS = {"khata": ("shopKhata", "shop_khata"), "bottles": ("shopBottles", "shop_bottles")}

def _book(kind: str):
    part, ns = BOOKS[kind]
    def _sum(v: dict, bid: str) -> int: return sum(x["amount"] for x in v.get(bid, []))
    @router.get(f"/shop/stores/{{sid}}/{kind}", name=f"{kind}_list")
    def book_list(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
        s = B.store_of(db, u, sid, "orders"); _shop(db, u, part, s); v = _val(db, ns, s.id); out = []
        for bid, rows in v.items():
            p = db.get(M.User, bid); out.append({"buyer": bid, "name": "Left LoopVib" if gone_for(u, p) else p.name, "open": _sum(v, bid), "last": rows[-1]["at"] if rows else None})
        out.sort(key=lambda x: -abs(x["open"]))
        hint = None
        if kind == "khata" and (due := [x for x in out if x["open"] > 0]): hint = f"{len(due)} buyers have something open. A polite reminder: \"Namaste, a gentle note from {s.name}: {_rs(due[0]['open'])} is open in our book. Pay when convenient.\""
        return {"items": out[:200], "raji": hint}
    @router.post(f"/shop/stores/{{sid}}/{kind}", name=f"{kind}_add")
    def book_add(sid: str, b: BookIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
        s = B.store_of(db, u, sid, "orders"); _shop(db, u, part, s)
        if not b.amount: raise HTTPException(422, "Write an amount")
        if b.buyer.startswith("@"): b.buyer = db.scalar(select(M.User.id).where(func.lower(M.User.handle).in_([b.buyer.lower(), b.buyer[1:].lower()]))) or b.buyer
        if not db.get(M.User, b.buyer) or not _bought(db, b.buyer, s.id): raise HTTPException(422, "Only somebody who bought here")
        most = B.settings(db)["khataMost"]
        def f(v):
            rows = v.setdefault(b.buyer, [])
            if kind == "khata" and _sum(v, b.buyer) + b.amount > most: raise HTTPException(409, f"More than the most allowed ({_rs(most)})")
            if _sum(v, b.buyer) + b.amount < 0: raise HTTPException(409, "More than is open")
            rows.append({"amount": b.amount, "note": b.note, "by": u.id, "at": M.now_ms()}); del rows[:-100]; return _sum(v, b.buyer)
        left = _put(db, ns, s.id, f); audit(db, u.handle, f"shop.{kind}", f"{s.id} {b.buyer} {b.amount}"); db.commit(); return {"open": left}
    @router.get(f"/shop/stores/{{sid}}/{kind}/mine", name=f"{kind}_mine")
    def book_mine(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
        s = _store(db, sid); _shop(db, u, part, s); rows = _val(db, ns, s.id).get(u.id, [])
        return {"open": sum(x["amount"] for x in rows), "rows": [{"amount": x["amount"], "note": x["note"], "at": x["at"]} for x in rows[-30:]]}
for _kind in BOOKS: _book(_kind)


# ---------------------------------------------------------------- shop: street run, list to cart, offer of the day
class PoolIn(BaseModel): pin: str = Field(pattern=r"^\d{6}$")
@router.get("/shop/stores/{sid}/pool")
def pool(sid: str, pin: str = Query(pattern=r"^\d{6}$"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _store(db, sid); _shop(db, u, "shopPool", s); now = M.now_ms(); v = _val(db, "shop_pool", f"{s.id}:{pin}")
    n = sum(1 for at in v.values() if at > now); return {"count": n, "joined": v.get(u.id, 0) > now, "raji": "Neighbours are ordering now: join to share the run." if n else None}
@router.post("/shop/stores/{sid}/pool")
def pool_join(sid: str, b: PoolIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = _store(db, sid); _shop(db, u, "shopPool", s); now = M.now_ms(); until = now + B.settings(db)["poolMin"] * 60_000
    def f(v):
        for k in [k for k, at in v.items() if at <= now]: del v[k]
        v[u.id] = until; return len(v)
    n = _put(db, "shop_pool", f"{s.id}:{b.pin}", f); db.commit(); return {"count": n, "joined": True}

class MatchIn(BaseModel): lines: list[str] = Field(min_length=1, max_length=60)
@router.post("/shop/stores/{sid}/match")
def match(sid: str, b: MatchIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Each line ("2 kg rice", "toor dal 1") against the store's live products by words; the person checks every line before it goes to the cart."""
    s = _store(db, sid); _shop(db, u, "shopListMatch", s)
    live = [(p.id, p.title, p.price) for p in db.scalars(select(M.Product).join(S.ShopItem, S.ShopItem.product_id == M.Product.id).where(S.ShopItem.store_id == s.id, S.ShopItem.state == "live", M.Product.active.is_(True)).limit(2000))]
    out = []
    for line in b.lines:
        t = line.strip()[:80]; q = re.search(r"(?<![\d.])\b(\d{1,3})\b(?![\d.]|\s*(?:gm?s?|grams?|ml)\b)", t, re.I); words = {w for w in re.findall(r"[^\W\d_]{3,}", t.lower())} - {"kg", "gram", "grams", "packet", "litre", "pcs"}
        best = max(((len(words & set(re.findall(r"[^\W\d_]{3,}", n.lower()))), i, n, pr) for i, n, pr in live), default=(0, None, None, None))
        out.append({"line": t, "productId": best[1] if best[0] else None, "name": best[2] if best[0] else None, "price": best[3] if best[0] else None, "qty": int(q.group(1)) if q and best[0] else 1})
    return {"items": out, "raji": f"Found {sum(1 for x in out if x['productId'])} of {len(out)}. Check each line before adding."}

class StoryIn(BaseModel): text: str = Field(min_length=3, max_length=140); productId: str | None = Field(None, max_length=40)
@router.get("/shop/stores/{sid}/story")
def story(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _store(db, sid); _shop(db, u, "shopStory", s); v = _val(db, "shop_story", s.id)
    return {"story": v if v.get("until", 0) > M.now_ms() else None}
@router.put("/shop/stores/{sid}/story")
def story_put(sid: str, b: StoryIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, "products"); _shop(db, u, "shopStory", s)
    if b.productId and not db.scalar(select(S.ShopItem.product_id).where(S.ShopItem.store_id == s.id, S.ShopItem.product_id == b.productId, S.ShopItem.state == "live")): raise HTTPException(404, "Product not found")
    r = kv_lock(db, "shop_story", s.id, {}); r.value = {"text": b.text, "productId": b.productId, "until": M.now_ms() + 86_400_000}; db.commit(); return {"story": r.value}


# ---------------------------------------------------------------- Vibe Store
class TryIn(BaseModel): productIds: list[str] = Field(min_length=1, max_length=6); day: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$"); slot: str = Field(pattern=r"^(morning|afternoon|evening)$")
class AnswerIn(BaseModel): yes: bool; note: str = Field("", max_length=160)
@router.post("/shop/stores/{sid}/try")
def try_ask(sid: str, b: TryIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = _store(db, sid); _shop(db, u, "storeTryHome", s)
    if b.day < _today(): raise HTTPException(422, "Choose a day from today")
    if s.owner_id == u.id: raise HTTPException(400, "This is your own store")
    ok = set(db.scalars(select(S.ShopItem.product_id).where(S.ShopItem.store_id == s.id, S.ShopItem.state == "live", S.ShopItem.product_id.in_(b.productIds))))
    if ok != set(b.productIds): raise HTTPException(404, "Product not found")
    tid = _new()
    def f(v):
        if sum(1 for x in v.values() if x["by"] == u.id and x["state"] == "asked") >= 3: raise HTTPException(409, "You have 3 open asks here")
        v[tid] = {"by": u.id, "products": b.productIds, "day": b.day, "slot": b.slot, "state": "asked", "at": M.now_ms()}
        for k in sorted(v, key=lambda k: v[k]["at"])[:-300]: del v[k]
    _put(db, "shop_try", s.id, f); F.tell(db, s.owner_id, "Try at home", f"Somebody asks to try {len(b.productIds)} products on {b.day}", s.id, "ShopStoreHome")
    db.commit(); return {"id": tid, "state": "asked"}
@router.get("/shop/stores/{sid}/try")
def try_list(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _store(db, sid); _shop(db, u, "storeTryHome", s); v = _val(db, "shop_try", s.id)
    staff = s.owner_id == u.id or _is_staff(db, u, s)
    rows = [{"id": k, **x} for k, x in v.items() if staff or x["by"] == u.id]
    if not staff:
        for x in rows: x.pop("by", None)
    return {"items": sorted(rows, key=lambda x: -x["at"])[:100], "staff": staff}
def _is_staff(db: Session, u: M.User, s: S.ShopStore) -> bool:
    try: B.store_of(db, u, s.id, "orders"); return True
    except HTTPException: return False
@router.post("/shop/stores/{sid}/try/{tid}/answer")
def try_answer(sid: str, tid: str, b: AnswerIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, "orders"); _shop(db, u, "storeTryHome", s)
    def f(v):
        x = v.get(tid)
        if not x or x["state"] != "asked": raise HTTPException(404, "Not found")
        x.update(state="yes" if b.yes else "no", note=b.note); return x["by"]
    who = _put(db, "shop_try", s.id, f)
    if not gone_for(None, db.get(M.User, who)): F.tell(db, who, s.name, "Yes, the try at home is on" if b.yes else "The store can't do this try at home", s.id, "ShopStorePage")
    db.commit(); return {"state": "yes" if b.yes else "no"}      # also for a buyer who is leaving: the answer is kept, only nobody is told

class SizesIn(BaseModel): sizes: dict[str, str] = Field(max_length=len(SIZES))
@router.get("/shop/me/sizes")
def sizes(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _shop(db, u, "sizePassport"); v = _val(db, "shop_sizes", u.id)
    return {"sizes": v, "fields": list(SIZES), "raji": "Sizes differ by brand: check each product's size chart against these." if v else "Add your sizes once; every store uses them."}
@router.put("/shop/me/sizes")
def sizes_put(b: SizesIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    _shop(db, u, "sizePassport")
    if any(k not in SIZES or len(x) > 12 for k, x in b.sizes.items()): raise HTTPException(422, "Unknown size")
    r = kv_lock(db, "shop_sizes", u.id, {}); r.value = {k: x.strip() for k, x in b.sizes.items() if x.strip()}; db.commit(); return {"sizes": r.value}

@router.post("/shop/me/wishes/share")
def wish_share(off: bool = False, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    _shop(db, u, "wishShare"); _shop(db, u, "shopWishes"); r = kv_lock(db, "shop_wishshare", u.id, {})
    old = (r.value or {}).get("token")
    if old: db.query(M.KV).filter(M.KV.ns == "shop_wishtoken", M.KV.key == old).delete()
    if off: r.value = {}; db.commit(); return {"token": None}
    t = secrets.token_urlsafe(12); r.value = {"token": t}; kv_lock(db, "shop_wishtoken", t, {}).value = {"user": u.id}; db.commit(); return {"token": t}
@router.get("/shop/wishes/{token}")
def wish_open(token: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _shop(db, u, "wishShare"); who = _val(db, "shop_wishtoken", token[:40]).get("user"); p = db.get(M.User, who) if who else None
    if gone_for(u, p): raise HTTPException(404, "This link has ended")      # leaving, erased, suspended or blocked: the list is gone with them
    from .shop_view import many
    ids = list(db.scalars(select(S.ShopWish.product_id).where(S.ShopWish.user_id == p.id).limit(100)))
    return {"name": p.name, "items": [{"id": r[0].product_id, "name": r[1].title, "price": r[1].price} for r in many(db, u, ids)]}

@router.get("/shop/stores/{sid}/live-hour")
def live_hour(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _store(db, sid); _shop(db, u, "storeLive", s); v = _val(db, "shop_livehour", s.id)
    return {"live": v if v.get("at", 0) + v.get("minutes", 0) * 60_000 > M.now_ms() else None}
class LiveIn(BaseModel): at: int = Field(ge=0); minutes: int = Field(ge=15, le=180); title: str = Field(min_length=3, max_length=80)
@router.put("/shop/stores/{sid}/live-hour")
def live_hour_put(sid: str, b: LiveIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, "products"); _shop(db, u, "storeLive", s)
    if not M.now_ms() - 3_600_000 < b.at < M.now_ms() + 30 * 86_400_000: raise HTTPException(422, "Choose a time in the next 30 days")
    r = kv_lock(db, "shop_livehour", s.id, {}); r.value = b.model_dump(); db.commit(); return {"live": r.value}

@router.get("/shop/me/quest")
def quest(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _shop(db, u, "passportQuest"); now = datetime.now(IST); start = int((now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000)
    n = db.scalar(select(func.count(func.distinct(S.ShopOrderPart.store_id))).join(S.ShopOrder, S.ShopOrder.id == S.ShopOrderPart.order_id).where(S.ShopOrder.buyer_id == u.id, S.ShopOrderPart.state == "delivered", S.ShopOrderPart.state_at >= start)) or 0
    need = B.settings(db)["questStores"]
    return {"done": min(n, need), "need": need, "won": n >= need, "raji": None if n >= need else f"{need - n} more stores this week. Stores near you on the map count."}

class LookIn(BaseModel): name: str = Field(min_length=2, max_length=40); productIds: list[str] = Field(min_length=2, max_length=8)
@router.get("/shop/me/looks")
def looks(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _shop(db, u, "shopLooks"); from .shop_view import many
    out = []
    for lid, x in _val(db, "shop_looks", u.id).items():
        rows = many(db, u, x["products"]); out.append({"id": lid, "name": x["name"], "items": [{"id": r[0].product_id, "name": r[1].title, "price": r[1].price} for r in rows], "total": sum(r[1].price or 0 for r in rows)})
    return {"items": out}
@router.post("/shop/me/looks")
def look_add(b: LookIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    _shop(db, u, "shopLooks"); from .shop_view import many
    if len(many(db, u, b.productIds)) != len(set(b.productIds)): raise HTTPException(404, "Product not found")
    lid = _new()
    def f(v):
        if len(v) >= 30: raise HTTPException(409, "30 looks at most")
        v[lid] = {"name": b.name, "products": list(dict.fromkeys(b.productIds))}
    _put(db, "shop_looks", u.id, f); db.commit(); return {"id": lid}
@router.delete("/shop/me/looks/{lid}")
def look_del(lid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    _shop(db, u, "shopLooks"); _put(db, "shop_looks", u.id, lambda v: v.pop(lid, None)); db.commit(); return {"ok": True}

@router.get("/shop/stores/{sid}/badge")
def level(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _store(db, sid); _shop(db, u, "storeLevel", s); c = B.settings(db)
    done = db.scalar(select(func.count()).where(S.ShopOrderPart.store_id == s.id, S.ShopOrderPart.state == "delivered")) or 0
    n, total = db.execute(select(func.coalesce(func.sum(S.ShopItem.stars_n), 0), func.coalesce(func.sum(S.ShopItem.stars_sum), 0)).where(S.ShopItem.store_id == s.id)).one()
    stars10 = round(total * 10 / n) if n else None; good = stars10 is not None and stars10 >= c["levelStars10"]
    lv = "gold" if good and done >= c["levelGold"] else "silver" if good and done >= c["levelSilver"] else "bronze"
    return {"level": lv, "done": done, "stars": stars10 / 10 if stars10 else None, "why": f"{done} finished orders" + (f", {stars10 / 10:.1f} stars" if stars10 else ", no stars yet")}

class MakerIn(BaseModel): on: bool; craft: str = Field("", max_length=60)
@router.put("/shop/stores/{sid}/maker")
def maker_put(sid: str, b: MakerIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, "products", lock=True); _shop(db, u, "makerCorner", s)
    s.settings = {**(s.settings or {}), "maker": {"on": b.on, "craft": b.craft}}; db.commit(); return {"maker": s.settings["maker"]}
@router.get("/shop/makers")
def makers(state: str = Query("", pattern=r"^([A-Z]{2})?$"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _shop(db, u, "makerCorner"); from .shop_view import visible
    q = select(S.ShopStore).join(M.User, M.User.id == S.ShopStore.owner_id).where(*visible(u)[2:], S.ShopStore.settings["maker"]["on"].as_string() == "true")
    if state: q = q.where(S.ShopStore.state_code == state)
    out = [{"id": s.id, "name": s.name, "town": s.town, "logo": s.logo, "craft": (s.settings or {}).get("maker", {}).get("craft", "")} for s in db.scalars(q.limit(100)) if B.on(db, u, "makerCorner", s) and not B.seller_gone(db, u, s)]
    return {"items": out}


# ---------------------------------------------------------------- Lift
ST2 = Query(None, pattern=r"^[A-Z]{2}$")
class CommuteIn(BaseModel): days: list[int] = Field(max_length=7); at: str = Field(pattern=r"^\d{2}:\d{2}$"); fromName: str = Field(min_length=2, max_length=120); toName: str = Field(min_length=2, max_length=120)
@router.get("/lift/me/commute")
def commute(state: str | None = ST2, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _lift(db, u, "liftCommute", state); v = _val(db, "lift_commute", u.id)
    nxt = None
    if v.get("days"):
        now = datetime.now(IST)
        for d in range(8):
            day = now + timedelta(days=d)
            if day.weekday() in v["days"] and (d or now.strftime("%H:%M") < v["at"]): nxt = f"{day.strftime('%a %d %b')} at {v['at']}"; break
    return {"commute": v or None, "raji": f"Next: {nxt}. Look for a lift about 30 minutes before." if nxt else None}
@router.put("/lift/me/commute")
def commute_put(b: CommuteIn, state: str | None = ST2, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    _lift(db, u, "liftCommute", state)
    if any(not 0 <= d <= 6 for d in b.days): raise HTTPException(422, "Days are 0 (Monday) to 6")
    r = kv_lock(db, "lift_commute", u.id, {}); r.value = {**b.model_dump(), "days": sorted(set(b.days))}; db.commit(); return {"commute": r.value}

class NotesIn(BaseModel): bag: str | None = Field(None, pattern=r"^(S|M|L)$"); pet: bool | None = None; spot: str | None = Field(None, max_length=200)
@router.post("/lift/orders/{oid}/notes")
def notes(oid: str, b: NotesIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    o = F._of(db, u, oid, "person")
    if o.state in ("done", "cancelled", "not_there"): raise HTTPException(409, "This lift has ended")
    want = {"bag": "liftLuggage", "pet": "liftPets", "spot": "liftSpot"}; given = {k: x for k, x in b.model_dump().items() if x is not None}
    if o.service == "parcel" and given.keys() - {"spot"}: raise HTTPException(409, "Bags and pets are for lifts with people")
    for k in given: _lift(db, u, want[k], o.state_code, o.district)
    r = kv_lock(db, "lift_notes", o.id, {}); was = (r.value or {}).get("spot"); gone = []
    if "spot" in given and given["spot"] != was:
        from .town_common import visible_file
        mf = visible_file(db, given["spot"])
        if not mf or mf.owner_id != u.id or mf.kind != "image" or mf.view_once: raise HTTPException(422, "Send the photo first")
        if mf.public or db.scalar(select(M.MediaUse.media_id).where(M.MediaUse.media_id == mf.id).limit(1)): raise HTTPException(409, "Take a new photo for this lift")
        if was: gone = _spot_off(db, was)
        _spot_on(db, o, mf)
    r.value = {**(r.value or {}), **given}
    if o.driver_id: F.tell(db, o.driver_id, "A note for your lift", o.number, o.id, "LiftWork")
    db.commit(); out = {"notes": dict(r.value)}
    if gone:
        from .shop_print import _delete
        _delete(db, gone)      # the photo it replaces
    return out
def _spot_on(db: Session, o, mf: M.MediaFile) -> None:
    """From now on the photo opens by a link of the viewer's own, and spot_seen is asked at every opening: when the lift is over, an old link opens nothing."""
    from . import media_scope as MS
    db.merge(M.MediaUse(media_id=mf.id, place="lift_spot", ref_id=o.id, audience=MS.AUDIENCE, owner_id=mf.owner_id)); mf.public = True; db.flush(); MS.recompute(db, [mf.id])
def _spot_off(db: Session, url: str) -> list:
    """Takes the photo off its lift. Returns the file to delete after the commit; one its owner has used somewhere else since then stays."""
    from .media_scope import _mid
    f = db.get(M.MediaFile, _mid(url) or "")
    if not f: return []
    db.execute(delete(M.MediaUse).where(M.MediaUse.media_id == f.id, M.MediaUse.place == "lift_spot"))
    if db.scalar(select(M.MediaUse.media_id).where(M.MediaUse.media_id == f.id).limit(1)): return []
    f.public = False; return [(f.id, f.owner_id)]
def spot_seen(db: Session, me: M.User, oid: str) -> bool:
    o = db.get(L.LiftOrder, oid); return bool(o) and o.state not in F.L.OVER and me.id in (o.person_id, o.driver_id)
def sweep_notes(db: Session) -> int:
    """Notes and photos of lifts that are over: deleted, whatever the switch says. Hourly."""
    from .shop_print import _delete
    n = 0
    for oid in db.scalars(select(M.KV.key).join(L.LiftOrder, L.LiftOrder.id == M.KV.key).where(M.KV.ns == "lift_notes", L.LiftOrder.state.in_(F.L.OVER)).limit(500)).all():
        r = kv_lock(db, "lift_notes", oid, {}); url = (r.value or {}).get("spot"); gone = _spot_off(db, url) if url else []
        db.delete(r); db.commit(); _delete(db, gone); n += 1
    return n
def _notes_json(db: Session, o, me) -> dict:
    """For the passenger and the chosen driver, until the lift is over: then nobody needs the photo of somebody's door any more."""
    v = {} if o.state in F.L.OVER else dict(_val(db, "lift_notes", o.id) or {})
    if v.get("spot"):
        from .town_common import visible_file
        v["spot"] = B.shown(db, me, v["spot"]) if visible_file(db, v["spot"]) else None
    return {"notes": v} if v else {}
F.EXTRA.append(_notes_json)
ASKED = ("liftLuggage", "liftPets", "liftSpot", "liftHourly", "liftStops", "liftForOther")
def _parts_json(db: Session, o, me) -> dict:
    """Which extras the passenger can use on this order in its place: the page draws no button that would only answer no."""
    return {} if me.id != o.person_id or o.state in F.L.OVER else {"parts": [p for p in (("liftSpot",) if o.service == "parcel" else ASKED) if F.on(db, me, p) and F.open_at(db, p, o.state_code, o.district)]}
F.EXTRA.append(_parts_json)

class CheckIn(BaseModel): ok: bool
@router.get("/lift/orders/{oid}/check")
def check(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    o = F._of(db, u, oid, "person", lock=False); _lift(db, u, "liftCheck", o.state_code, o.district)
    live = o.live or {}; still = B.settings(db)["liftStillMin"] * 60_000; now = M.now_ms()
    if o.state != "riding" or not isinstance(live.get("at"), int): return {"ask": False}
    pos = [live.get("lat"), live.get("lng")]; r = kv_lock(db, "lift_check", o.id, {}); v = dict(r.value or {})
    if v.get("pos") != pos: v.update(pos=pos, movedAt=live["at"]); r.value = v; db.commit()      # it moved: the clock starts again
    return {"ask": now - v["movedAt"] > still and v.get("okAt", 0) < now - still}
@router.post("/lift/orders/{oid}/check")
def check_answer(oid: str, b: CheckIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    o = F._of(db, u, oid, "person")
    if b.ok or not db.get(M.KV, ("lift_check", o.id)): _lift(db, u, "liftCheck", o.state_code, o.district)      # whoever was asked can still say "help" when the switch was closed since
    now = M.now_ms(); r = kv_lock(db, "lift_check", o.id, {}); v = dict(r.value or {})
    if b.ok: v["okAt"] = now; r.value = v; db.commit(); return {"call": None, "said": "Good. Have a safe ride."}
    from .help_now import LOUD_PER_HOUR, tell_staff
    from .perms import staff_with
    calls = list(v.get("help", [])); again = bool(calls and v.get("open") and now - calls[-1] < 120_000); staff = []      # pressed again at once: one notice
    if not again:
        v["help"] = [*calls, now][-50:]; v["open"] = True; r.value = v; audit(db, u.handle, "lift.check.help", f"{o.id} {o.number}")
        staff = [x.id for x in staff_with(db, "shop_help.write", "support.write") if x.id not in (o.person_id, o.driver_id)]      # never the driver it may be about
        for i in staff: db.add(M.Notice(user_id=i, kind="safety", title="Somebody in a lift isn't OK", body=f"Open Shop, Lifts and parcels, in the admin: {o.number}", route="Notifications"))
    db.commit()
    tell_staff(staff, "Somebody in a lift isn't OK", "Open Shop, Lifts and parcels, in the admin", sum(now - t < 3_600_000 for t in calls) < LOUD_PER_HOUR)
    return {"call": "112", "said": "Call 112 now. LoopVib staff have been told about this lift." if staff or again else "Call 112 now."}

class QueuesIn(BaseModel): items: list[dict] = Field(max_length=200); reason: str = Field(min_length=3, max_length=300)
@router.get("/admin/lift/queues")
def queues_admin(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)): return {"items": _val(db, "lift_queue", "places").get("items", [])}
@router.put("/admin/lift/queues")
def queues_put(b: QueuesIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    items = []
    for x in b.items:
        name, st = str(x.get("name", "")).strip()[:80], str(x.get("state", "")).strip().upper()[:2]
        if len(name) < 3 or not re.fullmatch(r"[A-Z]{2}", st): raise HTTPException(422, "Each place needs a name and a state code")
        items.append({"id": x.get("id") or _new(), "name": name, "state": st})
    r = kv_lock(db, "lift_queue", "places", {}); r.value = {"items": items}; audit(db, a.handle, "lift.queues", f"{len(items)} places: {b.reason}"); db.commit(); return {"items": items}
@router.get("/lift/queues")
def queues(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not F.on(db, u, "liftQueue"): raise HTTPException(404, "Not available")
    out = []
    for p in _val(db, "lift_queue", "places").get("items", []):
        if not F.open_at(db, "liftQueue", p["state"], None): continue
        q = _val(db, "lift_queue", p["id"]).get("q", []); out.append({"id": p["id"], "name": p["name"], "waiting": len(q), "mine": q.index(u.id) + 1 if u.id in q else None})
    return {"items": out}
@router.post("/lift/queues/{qid}/{what}")
def queue_step(qid: str, what: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    p = next((x for x in _val(db, "lift_queue", "places").get("items", []) if x["id"] == qid), None)
    if not p or what not in ("join", "leave"): raise HTTPException(404, "Not found")
    _lift(db, u, "liftQueue", p["state"])
    if what == "join" and not db.scalar(select(L.LiftVehicle.id).where(L.LiftVehicle.user_id == u.id, L.LiftVehicle.state == "open").limit(1)): raise HTTPException(409, "Only a driver with a vehicle that is on")
    def f(v):
        q = v.setdefault("q", [])
        if u.id in q: q.remove(u.id)
        if what == "join": q.append(u.id)
        return q.index(u.id) + 1 if u.id in q else None
    pos = _put(db, "lift_queue", qid, f); db.commit(); return {"mine": pos}

@router.get("/lift/me/green")
def green(state: str | None = ST2, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _lift(db, u, "liftGreen", state)
    n = db.scalar(select(func.count()).where(L.LiftOrder.person_id == u.id, L.LiftOrder.state == "done", L.LiftOrder.trip_id.isnot(None))) or 0
    g = B.settings(db)["liftCo2Grams"]
    return {"shared": n, "co2Kg": round(n * g / 1000, 1) if g else None, "raji": f"{n} shared lifts so far. Sharing a ride you'd take anyway saves fuel." if n else "Share a lift going your way to start counting."}


# ---------------------------------------------------------------- home services
def _helper(db: Session, sid: str, u: M.User | None = None) -> S.ShopStore:
    from .home_services import is_home
    s = _store(db, sid)
    if not is_home(s) or (u is not None and B.seller_gone(db, u, s)): raise HTTPException(404, "Not found")      # a helper who is leaving, erased or blocked: the same 404
    return s
def _side(db: Session, u: M.User, s: S.ShopStore) -> str:
    """'helper' for the helper, 'customer' for somebody who booked them; anybody else gets the same 404."""
    if s.owner_id == u.id: return "helper"
    if _booked(db, u.id, s.id): return "customer"
    raise HTTPException(404, "Not found")
def _bk(db: Session, u: M.User, bid: str, part: str):
    b = db.get(S.ShopBooking, bid[:40]); s = db.get(S.ShopStore, b.store_id) if b else None
    from .home_services import is_home
    if not b or not is_home(s) or u.id not in (b.user_id, s.owner_id): raise HTTPException(404, "Not found")
    _home(db, u, part, s); return b, s, ("helper" if s.owner_id == u.id else "customer")

MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"); M12 = {f"{i:02d}" for i in range(1, 13)}
class DayIn(BaseModel): day: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$"); came: bool
@router.get("/home/helpers/{sid}/days")
def days(sid: str, month: str = Query(pattern=r"^\d{4}-\d{2}$"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _helper(db, sid, u); _home(db, u, "homeDays", s)
    if _side(db, u, s) != "customer": raise HTTPException(404, "Not found")
    v = {k: x for k, x in _val(db, "home_days", f"{s.id}:{u.id}").items() if k.startswith(month)}
    came = sum(1 for x in v.values() if x); return {"days": v, "came": came, "missed": len(v) - came, "raji": f"{MONTHS[int(month[5:]) - 1] if month[5:] in M12 else month}: came {came} {'day' if came == 1 else 'days'}, missed {len(v) - came}."}
@router.post("/home/helpers/{sid}/days")
def day_put(sid: str, b: DayIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = _helper(db, sid, u); _home(db, u, "homeDays", s)
    if _side(db, u, s) != "customer" or b.day > _today(): raise HTTPException(422, "Only today or before")
    _put(db, "home_days", f"{s.id}:{u.id}", lambda v: v.__setitem__(b.day, b.came)); db.commit(); return {"ok": True}

class LeaveIn(BaseModel): day: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$"); why: str = Field("", max_length=160)
@router.get("/home/helpers/{sid}/leave")
def leave(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _helper(db, sid, u); _home(db, u, "homeLeave", s); side = _side(db, u, s); v = _val(db, "home_leave", s.id)
    rows = [{"id": k, "day": x["day"], "why": x["why"], "answers": len(x.get("answers", {})), "mine": x.get("answers", {}).get(u.id)} for k, x in v.items() if x["day"] >= _today()]
    return {"items": sorted(rows, key=lambda x: x["day"]), "side": side, "raji": "Another helper can come that day: look in Home services." if rows and side == "customer" else None}
@router.post("/home/helpers/{sid}/leave")
def leave_ask(sid: str, b: LeaveIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = _helper(db, sid, u); _home(db, u, "homeLeave", s)
    if _side(db, u, s) != "helper" or b.day < _today(): raise HTTPException(422, "Choose a day from today")
    lid = _new()
    def f(v):
        for k in [k for k, x in v.items() if x["day"] < _today()]: del v[k]
        v[lid] = {"day": b.day, "why": b.why, "answers": {}}
    _put(db, "home_leave", s.id, f)
    for c in set(db.scalars(select(S.ShopBooking.user_id).where(S.ShopBooking.store_id == s.id, S.ShopBooking.user_id.isnot(None)).limit(200))): F.tell(db, c, s.name, f"Asks for a day off on {b.day}", s.id, "HomeHelper")
    db.commit(); return {"id": lid}
@router.post("/home/helpers/{sid}/leave/{lid}/answer")
def leave_answer(sid: str, lid: str, b: AnswerIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = _helper(db, sid, u); _home(db, u, "homeLeave", s)
    if _side(db, u, s) != "customer": raise HTTPException(404, "Not found")
    def f(v):
        if lid not in v: raise HTTPException(404, "Not found")
        v[lid].setdefault("answers", {})[u.id] = "yes" if b.yes else "no"
    _put(db, "home_leave", s.id, f); F.tell(db, s.owner_id, "Day off", "A customer said yes" if b.yes else "A customer asked you to come", s.id, "HomeHelper"); db.commit(); return {"ok": True}

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
class MenuIn(BaseModel): days: dict[str, list[str]] = Field(max_length=7); diet: str = Field("", max_length=60)
@router.get("/home/helpers/{sid}/menu")
def menu(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _helper(db, sid, u); _home(db, u, "homeMenu", s); side = _side(db, u, s)
    key = f"{s.id}:{u.id}" if side == "customer" else None
    if side == "helper": return {"items": [{"customer": "" if gone_for(u, p := db.get(M.User, k.split(":")[1])) else p.name, **x} for k, x in _menus(db, s.id)], "side": side}
    v = _val(db, "home_menu", key); empty = [d for d in DAYS if not v.get("days", {}).get(d)]
    return {"menu": v, "side": side, "raji": f"{len(empty)} {'day has' if len(empty) == 1 else 'days have'} no dish yet. Seasonal: lighter dishes in summer, more greens in winter." if empty else None}
def _menus(db: Session, sid: str): return [(r.key, r.value) for r in db.scalars(select(M.KV).where(M.KV.ns == "home_menu", M.KV.key.like(f"{sid}:%")).limit(100))]
@router.put("/home/helpers/{sid}/menu")
def menu_put(sid: str, b: MenuIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = _helper(db, sid, u); _home(db, u, "homeMenu", s)
    if _side(db, u, s) != "customer" or any(d not in DAYS or len(x) > 6 or any(len(i) > 60 for i in x) for d, x in b.days.items()): raise HTTPException(422, "Up to 6 dishes a day")
    r = kv_lock(db, "home_menu", f"{s.id}:{u.id}", {}); r.value = b.model_dump(); db.commit(); return {"menu": r.value}

class NeedsIn(BaseModel):
    customer: str = ""
    items: list[str] = Field(min_length=1, max_length=30); booking: str = Field(min_length=1, max_length=40)
@router.get("/home/helpers/{sid}/needs")
def needs(sid: str, customer: str = Query("", max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _helper(db, sid, u); _home(db, u, "homeNeeds", s); side = _side(db, u, s)
    who = u.id if side == "customer" else customer
    return {"items": _val(db, "home_needs", f"{s.id}:{who}").get("items", []), "side": side}
@router.post("/home/helpers/{sid}/needs")
def needs_add(sid: str, b: NeedsIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = _helper(db, sid, u); _home(db, u, "homeNeeds", s)
    bk = db.get(S.ShopBooking, b.booking)
    if _side(db, u, s) != "helper" or not bk or bk.store_id != s.id or not bk.user_id: raise HTTPException(404, "Not found")
    b.customer = bk.user_id
    def f(v):
        have = v.setdefault("items", [])
        for i in (x.strip()[:60] for x in b.items):
            if i and i.lower() not in {h.lower() for h in have}: have.append(i)      # "Rice" twice, or "rice" after "Rice", is one line
        del have[:-60]
    _put(db, "home_needs", f"{s.id}:{b.customer}", f); F.tell(db, b.customer, s.name, "Groceries asked for the kitchen", s.id, "HomeHelper"); db.commit(); return {"ok": True}
@router.post("/home/helpers/{sid}/needs/approve")
def needs_approve(sid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """The customer takes the list; the app sends it to a store's List to cart (shopListMatch), where every line is checked before buying."""
    s = _helper(db, sid, u); _home(db, u, "homeNeeds", s)
    if _side(db, u, s) != "customer": raise HTTPException(404, "Not found")
    out = _put(db, "home_needs", f"{s.id}:{u.id}", lambda v: v.pop("items", [])); db.commit(); return {"lines": out}

SKILL = re.compile(r"^[\w ,.&'-]{2,40}$")
class SkillsIn(BaseModel): skills: list[str] = Field(max_length=12)
@router.get("/home/helpers/{sid}/skills")
def skills(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _helper(db, sid, u); _home(db, u, "homeSkills", s); v = _val(db, "home_skills", s.id)
    return {"items": [{"name": k, "seen": k in v.get("seen", [])} for k in v.get("said", [])], "raji": "\"Seen\" means LoopVib staff checked it; the others are in the helper's own words."}
@router.put("/home/helpers/{sid}/skills")
def skills_put(sid: str, b: SkillsIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = _helper(db, sid, u); _home(db, u, "homeSkills", s)
    if s.owner_id != u.id or any(not SKILL.match(x) for x in b.skills): raise HTTPException(422, "Short skill names only")
    def f(v): v["said"] = list(dict.fromkeys(x.strip() for x in b.skills)); v["seen"] = [x for x in v.get("seen", []) if x in v["said"]]
    _put(db, "home_skills", s.id, f); db.commit(); return {"ok": True}
class SeenIn(BaseModel): seen: list[str] = Field(max_length=12); reason: str = Field(min_length=3, max_length=300)
@router.get("/admin/home/skills/{sid}")
def skills_admin(sid: str, a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    v = _val(db, "home_skills", _helper(db, sid).id); return {"items": [{"name": k, "seen": k in v.get("seen", [])} for k in v.get("said", [])]}
@router.put("/admin/home/skills/{sid}")
def skills_seen(sid: str, b: SeenIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    s = _helper(db, sid)
    def f(v): v["seen"] = [x for x in b.seen if x in v.get("said", [])]; return v["seen"]
    seen = _put(db, "home_skills", s.id, f); audit(db, a.handle, "home.skills.seen", f"{s.id} {seen}: {b.reason}"); db.commit(); return {"seen": seen}

class ListIn(BaseModel): items: list[str] = Field(max_length=20)
@router.get("/home/bookings/{bid}/checklist")
def checklist(bid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    b, s, side = _bk(db, u, bid, "homeChecklist"); v = _val(db, "home_check", b.id)
    return {"items": v.get("items", []), "side": side, "raji": None if v.get("items") else "Start with: " + ", ".join(_starter(b.what))}
def _starter(what: str) -> list[str]:
    w = (what or "").lower()
    if "cook" in w: return ["Wash vegetables", "Cook the day's menu", "Clean the stove", "Store leftovers"]
    if "guide" in w: return ["Meet at the start point", "Main stops", "Drop back"]
    return ["Sweep and mop", "Dishes", "Kitchen counter", "Bathroom", "Take out waste"]
@router.put("/home/bookings/{bid}/checklist")
def checklist_put(bid: str, b: ListIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    bk, s, side = _bk(db, u, bid, "homeChecklist")
    if side != "customer" or any(not 1 < len(x.strip()) <= 60 for x in b.items): raise HTTPException(422, "Short tasks only")
    r = kv_lock(db, "home_check", bk.id, {}); r.value = {"items": [{"text": x.strip(), "done": False} for x in b.items]}; db.commit(); return r.value
@router.post("/home/bookings/{bid}/checklist/{i}")
def checklist_tick(bid: str, i: int, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    bk, s, side = _bk(db, u, bid, "homeChecklist")
    if side != "helper": raise HTTPException(404, "Not found")
    def f(v):
        it = v.get("items", [])
        if not 0 <= i < len(it): raise HTTPException(404, "Not found")
        it[i]["done"] = not it[i]["done"]; return it[i]["done"]
    done = _put(db, "home_check", bk.id, f); db.commit(); return {"done": done}

@router.get("/home/helpers/{sid}/card")
def card(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _helper(db, sid, u); _home(db, u, "homeCard", s)
    from .home_services import _done, mine, papers_checked
    h = mine(s); ended = (s.settings or {}).get("paperEnded"); ok = s.state == "open" and papers_checked(db, s)
    return {"name": s.name, "picture": s.logo, "town": s.town, "since": h["since"], "kinds": h["kinds"], "languages": h["languages"], "done": _done(db, [s.id]).get(s.id, 0),
            "checked": ok, "number": s.id[-6:].upper(), "raji": "Papers have ended: book only after they are renewed." if ended else "LoopVib checked this helper's papers before the page opened." if ok
            else "LoopVib staff looked at this page. No papers were asked for: ask for an ID when they come." if s.decided_at else "Our staff haven't looked at this page yet: ask for an ID when they come."}

class GiftIn(BaseModel): what: str = Field(min_length=2, max_length=80); day: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
@router.get("/home/helpers/{sid}/gifts")
def gifts(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _helper(db, sid, u); _home(db, u, "homeGifts", s)
    if _side(db, u, s) != "customer": raise HTTPException(404, "Not found")
    return {"items": _val(db, "home_gifts", f"{s.id}:{u.id}").get("items", []), "raji": "Pongal, Onam, Diwali and Eid are common times for a festival gift."}
@router.post("/home/helpers/{sid}/gifts")
def gift_add(sid: str, b: GiftIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = _helper(db, sid, u); _home(db, u, "homeGifts", s)
    if _side(db, u, s) != "customer": raise HTTPException(404, "Not found")
    def f(v): it = v.setdefault("items", []); it.append(b.model_dump()); del it[:-50]
    _put(db, "home_gifts", f"{s.id}:{u.id}", f); db.commit(); return {"ok": True}

class LogIn(BaseModel): text: str = Field(min_length=2, max_length=400)
@router.get("/home/bookings/{bid}/diary")
def care_log(bid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    b, s, side = _bk(db, u, bid, "homeCareLog"); it = _val(db, "home_carelog", b.id).get("items", [])
    return {"items": it, "side": side, "raji": f"{len(it)} notes. Latest: {it[-1]['text'][:80]}" if it else None}
@router.post("/home/bookings/{bid}/diary/new")      # /{bid}/{word} is home_services' steps
def care_add(bid: str, b: LogIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    bk, s, side = _bk(db, u, bid, "homeCareLog")
    if side != "helper": raise HTTPException(404, "Not found")
    most = B.settings(db)["careLogMost"]
    def f(v): it = v.setdefault("items", []); it.append({"text": b.text, "at": M.now_ms()}); del it[:-most]
    _put(db, "home_carelog", bk.id, f)
    if bk.user_id: F.tell(db, bk.user_id, s.name, "A note from today's visit", s.id, "HomeHelper")
    db.commit(); return {"ok": True}
