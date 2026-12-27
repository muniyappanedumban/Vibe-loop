"""Banners of the shop: places, bookings and what a person sees (owner's yes 16 Dec, shop page "Banners"). It grows from the Promotion Centre: a banner that is shown IS a promotion
(promotions.py), so the kill switch, daily caps, "hide", places by state and district, versions and the counted results are the ones we have. New here:
  places     KV shop/banner_places. Each has its page, size, how many at once, how often a person sees one, who may book it, and its own switch (all OFF)
  bookings   shop_banners. A store books a place by day, week, month or own dates, for India, a state or a district
  two people, one place: nothing is held while somebody pays. paid() locks the place and counts every day again: the first paid one gets it, the other gets the money back
  yes/no     a person of the staff looks at every store's banner; only then it becomes a "Sponsored" promotion, which starts and ends by itself
  buyer      GET /shop/banners, GET and PUT /shop/banners/me
  store      /shop/stores/{sid}/banners…
Switches: `shop`, the place's own, and shopFeatured for everything a store pays for. Full screen: LoopVib only, once a day. Driver's home: LoopVib only, never while a job runs.
27 Dec: a store's page, Go and the store owner's desk are LoopVib only too; Go and the driver's home show nothing while a lift or a parcel is asked for or runs.
Nothing here is ever given for an order, a map, a safety page or a payment: those pages don't ask, and there is no place for them in PAGES.
Prices are vibeloop5's (shop_banner_money). Without one: "No price yet", and nobody can book."""
import datetime as dt, hashlib, json, re
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, promotions as P, shop_admin as SA
from .brands import Brand
from .db import get_db
from .kvutil import kv_lock, kv_put
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["shop"]); B = S.ShopBanner
IST = dt.timezone(dt.timedelta(hours=5, minutes=30)); DAY = 86_400_000; MINE = "shopbanners"
# page -> the promotion surface it uses. A page that isn't here can't have a banner.
PAGES = {"home": "shophome", "kind": "shopkind", "search": "shopsearch", "list": "shoplist", "open": "shopopen", "foot": "shopfoot", "side": "shopside", "driver": "driverhome", "hood": "shophood", "store": "shopstore", "book": "shopbook", "lift": "lifthome", "desk": "storedesk"}
PAGE_NAMES = {"home": "Shop home", "kind": "Each kind", "search": "Search", "list": "Lists", "open": "Shop opens", "foot": "App and web", "side": "Web", "driver": "Driver", "hood": "Hoods", "store": "A store's page", "book": "Book a visit", "lift": "Go (lifts)", "desk": "Store owner's desk"}
SIZES = {"wide": "Wide", "line": "Line", "card": "Card", "slim": "Slim", "tall": "Tall", "full": "Full"}
OWN_PAGES = ("open", "driver", "store", "lift", "desk")      # never for sale, whatever is set
_S = lambda name, page, size, most, per_day, who, **k: {"name": name, "page": page, "size": size, "most": most, "perDay": per_day, "who": who, "pos": 0, "on": False, **k}      # noqa: E731
START = {"home_top": _S("Top, swipes", "home", "wide", 4, 3, ["store", "brand"]), "kind_top": _S("Top of a kind", "kind", "wide", 1, 3, ["store", "brand"]), "search_words": _S("Search words", "search", "line", 1, 20, ["store"]),
         "between": _S("Between products", "list", "card", 1, 5, ["store"], every=8), "open_full": _S("Full screen", "open", "full", 1, 1, []), "foot": _S("Footer", "foot", "slim", 1, 20, []),
         "side": _S("Side of the page", "side", "tall", 2, 3, ["brand"]), "driver_home": _S("Driver home", "driver", "wide", 3, 2, []),
         "hood_board": _S("Between posts of a Hood", "hood", "card", 1, 2, ["store"], every=8),
         "store_page": _S("A store's page", "store", "slim", 1, 3, []), "book_top": _S("Before a visit is booked", "book", "wide", 1, 3, ["store"]),      # 27 Dec: never one store's banner on the page of another
         "lift_home": _S("Go, before a lift is asked", "lift", "wide", 1, 2, []), "store_desk": _S("Store owner's desk", "desk", "slim", 1, 2, [])}      # open Hoods only, and their admins can refuse (shop_hoods)
TAKES = ("waiting", "approved"); UNITS = {"day": 60, "week": 12, "month": 12, "own": 366, "pack": 366}; AHEAD = 366      # how many of each; how many days ahead


# ---------------------------------------------------------------- places
def slots(db: Session) -> dict[str, dict]:
    r = db.get(M.KV, ("shop", "banner_places")); v = r.value if r and isinstance(r.value, dict) else {}
    return {**{k: {**s, **(v.get(k) or {})} for k, s in START.items()}, **{k: s for k, s in v.items() if k not in START}}

def clean_slot(s: dict) -> dict:
    ok = s.get("page") in PAGES and s.get("size") in SIZES and 2 <= len(str(s.get("name") or "").strip()) <= 60 and type(s.get("most")) is int and 1 <= s["most"] <= 10 and type(s.get("perDay")) is int and 1 <= s["perDay"] <= P.EVENT_CAP \
        and type(s.get("pos")) is int and 0 <= s["pos"] <= 30 and set(s.get("who") or []) <= {"store", "brand"} and (s.get("every") is None or type(s["every"]) is int and 4 <= s["every"] <= 50)
    if not ok: raise HTTPException(400, "Check the name, the page, the size and the numbers")
    if (s["size"] == "full") != (s["page"] == "open"): raise HTTPException(400, "Full screen is only for the opening, and the opening only for full screen")
    if s["page"] in OWN_PAGES and s.get("who"): raise HTTPException(400, "This place is for LoopVib only")
    if s["page"] == "open" and (s["most"] != 1 or s["perDay"] != 1): raise HTTPException(400, "One full screen a day, not more")
    if s["page"] == "list" and (s.get("every") or 0) < 4: raise HTTPException(400, "Between products: at most one in four")
    if s["page"] == "hood" and ((s.get("every") or 0) < 8 or s["most"] != 1): raise HTTPException(400, "In a Hood: at most one in eight posts")
    return {k: s[k] for k in ("name", "page", "size", "most", "perDay", "who", "pos", "on", "every") if k in s and s[k] is not None}

def save_slot(db: Session, sid: str, s: dict) -> None:
    """The switch of a surface follows its places, so there is one thing to switch."""
    from .promo_settings import _save, settings
    r = kv_lock(db, "shop", "banner_places"); r.value = {**(r.value or {}), sid: clean_slot(s)}; db.flush()
    on = {PAGES[x["page"]] for x in slots(db).values() if x["on"] is True}; now = settings(db); _save(db, {**now, "places": {**now["places"], **{x: x in on for x in PAGES.values()}}})

def first_of(all_slots: dict, page: str) -> str | None: return next((k for k, s in all_slots.items() if s["page"] == page), None)


# ---------------------------------------------------------------- is it free? Days and areas
def midnight(day: str) -> int:
    try: return int(dt.datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=IST).timestamp() * 1000)
    except ValueError: raise HTTPException(400, "Choose a day")

def until(start: int, unit: str, count: int) -> int:
    if not 1 <= count <= UNITS[unit]: raise HTTPException(400, f"Up to {UNITS[unit]}")
    if unit != "month": return start + count * (7 if unit == "week" else 1) * DAY
    d = dt.datetime.fromtimestamp(start / 1000, IST); y, m = divmod(d.month - 1 + count, 12); import calendar
    return int(d.replace(year=d.year + y, month=m + 1, day=min(d.day, calendar.monthrange(d.year + y, m + 1)[1])).timestamp() * 1000)

def holds(big: str, small: str) -> bool: return big == "IN" or big == small or small.startswith(big + ":")
def _norm(t: str) -> str: return " ".join(re.findall(r"\w+", (t or "").casefold()))

def area_name(db: Session, area: str) -> str:
    ok = re.fullmatch(r"IN|[A-Z]{2}|[A-Z]{2}:[a-z0-9-]{1,80}", area or ""); n = SA._names(db, area) if ok else None
    if ok and not n: SA.ensure_seed(db); n = SA._names(db, area)
    if not n: raise HTTPException(400, "Choose India, a state or a district")
    return n["name"]

def rivals(db: Session, slot: str, kind: str | None, words: list[str], area: str, frm: int, to: int, but: str = "") -> list[B]:
    """The bookings that could stand in the same place for the same person on one of these days."""
    rows = db.scalars(select(B).where(B.slot_id == slot, B.state.in_(TAKES), B.until_at > frm, B.from_at < to, B.id != but))
    return [b for b in rows if (holds(b.area, area) or holds(area, b.area)) and (not kind or not b.kind_id or b.kind_id == kind) and (not words or set(words) & set(b.words or []))]

def free(db: Session, s: dict, slot: str, kind: str | None, words: list[str], area: str, frm: int, to: int, but: str = "") -> int:
    """How many are left on the fullest day in the fullest corner of this area."""
    rows = rivals(db, slot, kind, words, area, frm, to, but); worst = 0
    spots = {area, *(b.area for b in rows if holds(area, b.area))}; starts = {frm, *(b.from_at for b in rows if b.from_at > frm)}; ks = {b.kind_id for b in rows if b.kind_id} if not kind else {kind}
    for x in spots:
        for t in starts:
            here = [b for b in rows if holds(b.area, x) and b.from_at <= t < b.until_at]
            if words: worst = max([worst, *(sum(w in (b.words or []) for b in here) for w in words)])
            else: worst = max([worst, *(sum(not b.kind_id or b.kind_id == k for b in here) for k in (ks or {None}))])
    return max(0, s["most"] - worst)


# ---------------------------------------------------------------- the price: vibeloop5's
def _money():
    try: from . import shop_banner_money as BM
    except ImportError: return None
    return BM

def price_of(db: Session, st: S.ShopStore | None, slot: str, s: dict, video: bool, kind: str | None, area: str, frm: int, to: int, unit: str, package: str | None = None) -> dict:
    BM = _money(); q = BM.quote(db, st, slot=slot, size=s["size"], video=video, kind=kind, area=area, from_at=frm, until_at=to, unit={"own": "dates"}.get(unit, unit), package=package) if BM else None
    return q or {"price": None, "gst": None, "total": None, "inPlan": False, "why": "No price yet", "lines": []}

def _back(db: Session, b: B, why: str) -> None:
    if b.pay_state == "paid" or b.in_plan:
        BM = _money()
        if not BM: raise HTTPException(409, "The money can't be given back yet. Please wait for the payment part")
        BM.back(db, b, why)

def paid(db: Session, booking_id: str, pay_order_id: str | None) -> B:
    """Only from the verified payment path, or for a place inside the plan. The place is locked, every day is counted again, and the first one here gets it."""
    b = db.get(B, booking_id)
    if not b: raise HTTPException(404, "Not found")
    kv_lock(db, "shopbannerlock", b.slot_id); b = db.get(B, booking_id, with_for_update=True, populate_existing=True)
    if b.state not in ("draft", "paying"):
        if not pay_order_id or pay_order_id == b.pay_order_id and b.paid_at: return b      # the same payment told twice
        if not b.paid_at:      # paid after it was cancelled or its days were over: all of it goes back
            b.pay_order_id, b.paid_at, b.pay_state = pay_order_id, M.now_ms(), "paid"; _back(db, b, "It was cancelled before the money came"); _tell(db, b, "Your money comes back", "This banner was cancelled before the payment came.")
        else:      # a second payment for the same booking
            from .shop_pay import start_refund
            o = db.get(M.Order, pay_order_id); start_refund(db, o.id, o.amount, "Banner. Paid twice") if o else None
        db.flush(); return b
    s = slots(db).get(b.slot_id); now = M.now_ms(); b.pay_order_id, b.paid_at, b.pay_state = pay_order_id, now, "plan" if b.in_plan else "paid"
    if not s or b.until_at <= now or free(db, s, b.slot_id, b.kind_id, b.words or [], b.area, max(b.from_at, 0), b.until_at, b.id) < 1:
        b.state, b.reason = "full", "Somebody else was first. Your money comes back"; _back(db, b, "The place was taken"); _tell(db, b, "The place was taken", b.reason)
    else: b.state = "waiting"
    db.flush(); return b


# ---------------------------------------------------------------- the store's side
LINK = {"product": "ShopProduct", "store": "ShopStorePage"}

class Creative(BaseModel):
    title: str = Field(min_length=2, max_length=60); text: str = Field("", max_length=120); button: str = Field("Open", min_length=2, max_length=20); media: str = Field(max_length=200, pattern=r"^/media/[\w.-]+$")
    tone: Literal["a", "b", "c", "d", "e"] = "a"; moving: bool = False; opens: Literal["product", "store"] = "store"; productId: str | None = Field(None, max_length=40)

class BookIn(BaseModel):
    slot: str = Field(max_length=40); area: str = Field(max_length=90); kind: str | None = Field(None, max_length=40); words: list[str] = Field(default_factory=list, max_length=5)
    start: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$"); unit: Literal["day", "week", "month", "own", "pack"] = "week"; count: int = Field(1, ge=1, le=366); package: str | None = Field(None, max_length=40); creative: Creative; key: str = Field(min_length=8, max_length=80)

def _store(db: Session, u: M.User, sid: str, must: bool = True) -> S.ShopStore:
    from .shop_base import need, store_of
    s = store_of(db, u, sid, "products")
    if must:
        need(db, u, "shopFeatured", s)
        if s.state != "open": raise HTTPException(409, "Your store has to be open first")
    return s

def _who(s: S.ShopStore) -> set[str]: return {"store", *(["brand"] if s.brand_id else [])}

def _wanted(db: Session, s: S.ShopStore, slot: str, kind: str | None, words: list[str], area: str, start: str, unit: str, count: int) -> tuple:
    pl = slots(db).get(slot)
    if not pl or pl["on"] is not True or pl["page"] in OWN_PAGES or not set(pl["who"]) & _who(s): raise HTTPException(404, "This place can't be booked")
    words = list(dict.fromkeys(w for x in words if len(w := _norm(x)) >= 2))
    if pl["page"] == "search" and not words: raise HTTPException(400, "Write the words people search for")
    if pl["page"] == "kind" and not (kind and db.get(S.ShopKind, kind)): raise HTTPException(400, "Choose the kind of goods")
    area_name(db, area); frm = midnight(start); to = until(frm, unit, count); now = M.now_ms()
    if frm < now - DAY or frm > now + AHEAD * DAY: raise HTTPException(400, "Choose a day from today on, at most a year ahead")
    return pl, kind if pl["page"] == "kind" else None, words if pl["page"] == "search" else [], frm, to

def _creative(db: Session, u: M.User, s: S.ShopStore, c: Creative, had: str | None = None) -> dict:
    from .shop_base import files
    from .system_voice import impersonates
    if (w := impersonates(c.title, c.text, c.button)): raise HTTPException(400, f"A banner can't read like a notice of LoopVib (found “{w}”)")
    files(db, u, [c.media], 1, [had] if had else [])
    if c.opens == "product":
        i = db.get(S.ShopItem, c.productId or "")
        if not i or i.store_id != s.id or i.state != "live": raise HTTPException(400, "Choose one of your products that is in the shop")
    mf = db.get(M.MediaFile, c.media[7:].split(".")[0]); return {**c.model_dump(), "video": mf.kind == "video"}

CLAIM = re.compile(r"(?i)\b(cheapest|lowest price|best in|number one|no\.? ?1|guarantee\w*|100 ?%|cures?|miracle|free gift|double your|risk[- ]free)\b")
def noticed(b: B) -> list[str]:
    """What a person should look at. A hint, never a decision."""
    c = b.change or b.creative or {}; out = []
    if (m := CLAIM.search(f"{c.get('title', '')} {c.get('text', '')}")): out.append(f"“{m[0]}”: proof?")
    if c.get("video"): out.append("Music: whose is it?")
    return out

def _tell(db: Session, b: B, title: str, body: str) -> None:
    db.add(M.Notice(user_id=b.person_id, kind="account", title=title[:120], body=body[:300], route="ShopMyBanners", params={"id": b.store_id}))

def state_of(b: B, now: int) -> str:
    if b.state != "approved": return b.state
    return "ended" if b.until_at <= now else "running" if b.from_at <= now else "approved"

def _json(db: Session, b: B, all_slots: dict, nums: dict | None = None) -> dict:
    s = all_slots.get(b.slot_id) or {"name": "Place", "size": "wide"}
    return {"id": b.id, "slot": b.slot_id, "name": s["name"], "size": s["size"], "kind": b.kind_id, "words": b.words or [], "area": b.area, "areaName": area_name(db, b.area), "from": b.from_at, "until": b.until_at, "unit": b.unit, "state": state_of(b, M.now_ms()), "reason": b.reason or None, "price": b.price,
            "quote": b.quote or {}, "inPlan": b.in_plan, "payState": b.pay_state, "creative": b.creative, "mayCancel": _may_cancel(db, b), "changeWaits": b.change is not None, **(nums or {})}

def _pack(db: Session, s: S.ShopStore, pid: str | None) -> dict:
    """A package is booked with the days it has, not more and not fewer."""
    BM = _money(); p = next((x for x in (BM.packages(db, s) if BM and hasattr(BM, "packages") else []) if x["id"] == pid), None)
    if not p or not p.get("days"): raise HTTPException(404, "This package is not there any more")
    return p

@router.get("/shop/stores/{sid}/banners/places")
def places(sid: str, area: str = Query(max_length=90), start: str = Query(pattern=r"^\d{4}-\d{2}-\d{2}$"), unit: Literal["day", "week", "month", "own", "pack"] = "week", count: int = Query(1, ge=1, le=366), package: str | None = Query(None, max_length=40), kind: str | None = Query(None, max_length=40), words: str = Query("", max_length=120),
           video: bool = False, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _store(db, u, sid); out = []; ws = [w for x in words.split(",") if len(w := _norm(x)) >= 2][:5]; pk = _pack(db, s, package) if unit == "pack" else None; frm = midnight(start); to = until(frm, unit, pk["days"] if pk else count); name = area_name(db, area)
    for k, p in slots(db).items():
        if p["on"] is not True or p["page"] in OWN_PAGES or not set(p["who"]) & _who(s): continue
        kd, w = kind if p["page"] == "kind" else None, ws if p["page"] == "search" else []; needs = "kind" if p["page"] == "kind" and not kd else "words" if p["page"] == "search" and not w else None
        if pk and pk.get("slots") and k not in pk["slots"]: continue
        if pk and video and not pk.get("video"): continue
        out.append({"id": k, "name": p["name"], "page": PAGE_NAMES[p["page"]], "size": p["size"], "most": p["most"], "needs": needs, "free": None if needs else free(db, p, k, kd, w, area, frm, to), "quote": price_of(db, s, k, p, video, kd, area, frm, to, unit, package if pk else None)})
    return {"area": name, "from": frm, "until": to, "items": out}

@router.post("/shop/stores/{sid}/banners")
def book(sid: str, b: BookIn, u: M.User = Depends(write_limit("shop_case")), db: Session = Depends(get_db)):
    s = _store(db, u, sid); all_slots = slots(db)
    if had := db.scalar(select(B).where(B.person_id == u.id, B.key == b.key)): return _json(db, had, all_slots)
    pk = _pack(db, s, b.package) if b.unit == "pack" else None
    pl, kind, words, frm, to = _wanted(db, s, b.slot, b.kind, b.words, b.area, b.start, b.unit, pk["days"] if pk else b.count); c = _creative(db, u, s, b.creative); q = price_of(db, s, b.slot, pl, c["video"], kind, b.area, frm, to, b.unit, b.package if pk else None)
    if q["total"] is None: raise HTTPException(409, "This place has no price yet. Please come back later")
    if free(db, pl, b.slot, kind, words, b.area, frm, to) < 1: raise HTTPException(409, {"code": "full", "message": "This place is taken on these days"})
    x = B(slot_id=b.slot, kind_id=kind, words=words, area=b.area, store_id=s.id, person_id=u.id, from_at=frm, until_at=to, unit=b.unit, creative=c, quote=q, price=q["total"], in_plan=q["inPlan"] is True, state="paying", key=b.key); db.add(x); db.flush()
    if x.in_plan:
        _money().use(db, x); paid(db, x.id, None)
    audit(db, u.handle, "shop.banner.book", x.id); db.commit(); return _json(db, x, all_slots)

def _mine(db: Session, u: M.User, sid: str, bid: str, lock: bool = True) -> B:
    s = _store(db, u, sid, must=False); b = db.get(B, bid, with_for_update=lock or None, populate_existing=lock)      # following, stopping and cancelling stay open while the part is off
    if not b or b.store_id != s.id: raise HTTPException(404, "Not found")
    return b

@router.get("/shop/stores/{sid}/banners")
def mine(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _store(db, u, sid, must=False); rows = list(db.scalars(select(B).where(B.store_id == s.id).order_by(B.at.desc()).limit(200))); n = results(db, [b for b in rows if b.promotion_id]); sl = slots(db)
    return {"items": [_json(db, b, sl, n.get(b.id)) for b in rows], "ordersDays": 7}

@router.get("/shop/stores/{sid}/banners/report")
def report(sid: str, format: Literal["pdf", "csv", "xlsx"] = "pdf", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The store's own numbers as a file. Counts only: nobody's name or number is in it."""
    from fastapi.responses import Response
    from .lead_billing import export_bytes
    x = mine(sid, u, db); d = lambda ms: dt.datetime.fromtimestamp(ms / 1000, IST).strftime("%d %b %Y")      # noqa: E731
    safe = lambda v: "'" + v if v[:1] in ("=", "+", "-", "@", "\t", "\r") else v      # noqa: E731  a title can't become a formula
    head = ["Title", "Place", "Where", "First day", "Last day", "State", "Paid (INR)", "Seen", "Tapped", f"Orders in {x['ordersDays']} days"]
    rows = [[safe(str((b["creative"] or {}).get("title") or "")), b["name"], b["areaName"], d(b["from"]), d(b["until"] - 1), b["state"], f"{b['price'] / 100:.2f}" if b["price"] and b["payState"] == "paid" else "0.00", *(str(b.get(k) or 0) for k in ("seen", "taps", "orders"))] for b in x["items"]]
    if format == "csv":
        import csv, io
        f = io.StringIO(); csv.writer(f).writerows([head, *rows]); data, kind = ("\ufeff" + f.getvalue()).encode(), "text/csv; charset=utf-8"
    else: data, kind = export_bytes(format, "Banners", head, rows)
    return Response(data, media_type=kind, headers={"Content-Disposition": f'attachment; filename="banners.{format}"', "Cache-Control": "no-store"})

@router.post("/shop/stores/{sid}/banners/{bid}/pay")
def pay(sid: str, bid: str, u: M.User = Depends(write_limit("shop_case")), db: Session = Depends(get_db)):
    """The payment page. Nothing is kept meanwhile: paid() counts the place again and gives the money back when somebody was first."""
    from .shop_base import need
    b = _mine(db, u, sid, bid); s = db.get(S.ShopStore, sid); need(db, u, "shopFeatured", s); BM = _money(); pl = slots(db).get(b.slot_id)
    if b.state != "paying" or b.until_at <= M.now_ms(): raise HTTPException(409, "There is nothing to pay here")
    if not BM or not hasattr(BM, "pay"): raise HTTPException(409, "Paying isn't open yet")
    if not pl or pl["on"] is not True or free(db, pl, b.slot_id, b.kind_id, b.words or [], b.area, b.from_at, b.until_at, b.id) < 1: raise HTTPException(409, {"code": "full", "message": "This place is taken on these days"})
    out = BM.pay(db, u, b); db.commit(); return out

def _may_cancel(db: Session, b: B) -> bool:
    """Before staff has decided: always. After its yes and before it starts: while the admin's hours are left."""
    if b.state in ("draft", "paying", "waiting"): return True
    BM = _money(); return state_of(b, M.now_ms()) == "approved" and bool(BM) and hasattr(BM, "may_cancel") and BM.may_cancel(db, b)

@router.post("/shop/stores/{sid}/banners/{bid}/cancel")
def cancel(sid: str, bid: str, u: M.User = Depends(write_limit("shop_case")), db: Session = Depends(get_db)):
    """In time: free, and all the money comes back."""
    b = _mine(db, u, sid, bid)
    if not _may_cancel(db, b): raise HTTPException(409, "This can't be cancelled now")
    _back(db, b, "Cancelled by the store")
    if b.state == "approved": _stop(db, b, "Cancelled by the store")
    b.state = "cancelled"; audit(db, u.handle, "shop.banner.cancel", b.id); db.commit(); return _json(db, b, slots(db))

def _stop(db: Session, b: B, why: str) -> None:
    p = db.get(P.Promotion, b.promotion_id, with_for_update=True) if b.promotion_id else None
    if p and p.status not in ("stopped", "archived"): p.status, p.reason, p.updated_at = "stopped", why[:300], M.now_ms()
    b.state, b.reason = "stopped", why[:300]

def banner_money_back(db: Session, o: M.Order) -> None:
    """routes_recon.finalize, after a full refund of a banner's order (vl5 26 Dec: staff could give the money back while the banner kept its place)."""
    b = db.scalar(select(B).where(B.pay_order_id == o.id).with_for_update())
    if not b or b.pay_state in ("back_all",): return
    b.pay_state = "back_all"
    if b.state in ("waiting", "approved"): _stop(db, b, "The money was given back")
    db.flush()

@router.post("/shop/stores/{sid}/banners/{bid}/stop")
def stop(sid: str, bid: str, u: M.User = Depends(write_limit("shop_case")), db: Session = Depends(get_db)):
    """The store stops it. Money for the days that are left: only the share the admin set; not set, nothing."""
    b = _mine(db, u, sid, bid)
    if state_of(b, M.now_ms()) not in ("approved", "running"): raise HTTPException(409, "This isn't running")
    BM = _money(); n = BM.stopped(db, b, "Stopped by the store") if BM and hasattr(BM, "stopped") else 0
    _stop(db, b, "Stopped by the store"); audit(db, u.handle, "shop.banner.stop", b.id); db.commit(); return {**_json(db, b, slots(db)), "back": n}

@router.put("/shop/stores/{sid}/banners/{bid}/creative")
def change(sid: str, bid: str, c: Creative, u: M.User = Depends(write_limit("shop_case")), db: Session = Depends(get_db)):
    """New words or a new picture. What staff has seen goes on until the new one has its yes."""
    s = _store(db, u, sid); b = _mine(db, u, sid, bid); st = state_of(b, M.now_ms())
    if st not in ("waiting", "approved", "running"): raise HTTPException(409, "This can't be changed now")
    x = _creative(db, u, s, c, (b.creative or {}).get("media"))
    if x["video"] and not (b.creative or {}).get("video"): raise HTTPException(409, "This booking is for a picture. Book a video instead")
    if st == "waiting": b.creative = x
    else: b.change = x
    audit(db, u.handle, "shop.banner.change", b.id); db.commit(); return _json(db, b, slots(db))

def erase(db: Session, uid: str) -> None:
    for b in list(db.scalars(select(B).where((B.person_id == uid) | B.store_id.in_(select(S.ShopStore.id).where(S.ShopStore.owner_id == uid))).with_for_update())):
        if state_of(b, M.now_ms()) in ("draft", "paying", "waiting", "approved", "running"): _stop(db, b, "The store has closed")
        if (p := db.get(P.Promotion, b.promotion_id) if b.promotion_id else None): p.title, p.text, p.media = "Closed", "", None
        b.creative, b.change, b.words = {}, None, []
    for br in db.scalars(select(Brand).where(Brand.slug.in_([f"shop-{x}"[:60] for x in db.scalars(select(S.ShopStore.id).where(S.ShopStore.owner_id == uid))]))): br.name, br.logo_url, br.status = "Closed store", "", "archived"


# ---------------------------------------------------------------- from a booking to what is shown
def _brand(db: Session, s: S.ShopStore) -> Brand:
    slug = f"shop-{s.id}"[:60]; br = db.scalar(select(Brand).where(Brand.slug == slug))
    if not br: br = Brand(name=s.name, slug=slug, ownership="partner", logo_url=s.logo or "", by="shop"); db.add(br)
    br.name, br.logo_url, br.status = s.name, s.logo or "", "active"; db.flush(); return br

def _as_promotion(db: Session, b: B, s: S.ShopStore, sl: dict) -> P.PromotionIn:
    c = b.creative; link = f"loopvib://open/{LINK[c['opens']]}?id={c['productId'] if c['opens'] == 'product' else s.id}"; st, _, di = b.area.partition(":")
    zone = {"strict": True, **({"districts": [b.area]} if di else {"states": [st]})} if b.area != "IN" else {}
    return P.PromotionIn(brandId=_brand(db, s).id, klass="commercial", title=c["title"], text=c["text"], format="video" if c["video"] else "image", media={"url": c["media"], "kind": "video" if c["video"] else "image"}, cta={"label": c["button"], "deepLink": link},
                         style={"slot": b.slot_id, "kinds": [b.kind_id] if b.kind_id else [], "search": b.words or [], "store": s.id, "booking": b.id, "tone": c["tone"], "moving": c["moving"]}, surfaces=[PAGES[sl["page"]]], zone=zone, perUserDaily=sl["perDay"], startAt=b.from_at, endAt=b.until_at)

def approve(db: Session, a: M.User, b: B) -> None:
    s = db.get(S.ShopStore, b.store_id) if b.store_id else None; sl = slots(db).get(b.slot_id)
    if not s or not sl or s.state != "open": raise HTTPException(409, "This store isn't open now")
    if b.until_at <= M.now_ms(): raise HTTPException(409, "Its days are over. Say no, then the money goes back")
    if a.id in (s.owner_id, b.person_id): raise HTTPException(403, "Somebody else must look at this one")
    if b.change: b.creative, b.change = b.change, None
    x = _as_promotion(db, b, s, sl); P._validate(db, x); p = db.get(P.Promotion, b.promotion_id, with_for_update=True) if b.promotion_id else None; new = p is None
    if new: p = P.Promotion(created_by=b.person_id, created_handle="store", status="live", version=1); p.id = M.nid("prm")
    else: p.version += 1
    P._apply(p, x, a); p.status, p.reviewer = "live", a.handle
    if new: db.add(p)
    db.flush(); P._log(db, p, "approve", a, f"banner {b.id}"); b.promotion_id, b.state, b.reason, b.decided_by, b.decided_at = p.id, "approved", "", a.id, M.now_ms()
    _tell(db, b, "Your banner has its yes", f"{b.creative['title']}: it starts and ends by itself.")

def refuse(db: Session, a: M.User, b: B, why: str) -> None:
    if b.change: b.change = None; _tell(db, b, "The new picture was not taken", why); return
    _back(db, b, why); b.state, b.reason, b.decided_by, b.decided_at = "refused", why[:300], a.id if a else None, M.now_ms(); _tell(db, b, "Your banner was not taken", f"{why} Your money comes back.")

def sweep(db: Session) -> int:
    """Nobody looked before the days were over: refused, and the money goes back."""
    n = 0
    for b in list(db.scalars(select(B).where(B.state.in_(("waiting", "paying")), B.until_at <= M.now_ms()).limit(200).with_for_update(skip_locked=True))):
        if b.state == "paying": b.state = "cancelled"
        else:
            try: refuse(db, None, b, "Nobody could look at it in time.")
            except HTTPException: continue
        n += 1
    db.commit(); return n


# ---------------------------------------------------------------- what came of it
def results(db: Session, rows: list[B], frm: int = 0, to: int | None = None) -> dict[str, dict]:
    """People are counted once. An order counts when the same person bought from that store within 7 days after a tap."""
    E, O, T = P.PromotionEvent, S.ShopOrder, S.ShopOrderPart; by = {b.promotion_id: b for b in rows if b.promotion_id}
    if not by: return {}
    w = (E.promotion_id.in_(by), E.at >= frm, *((E.at < to,) if to else ()))
    n = {(p, t): (c, k) for p, t, c, k in db.execute(select(E.promotion_id, E.type, func.count(), func.count(func.distinct(E.user_id))).where(*w, E.type.in_(("render", "click", "complete", "hide"))).group_by(E.promotion_id, E.type))}
    tap = select(E.promotion_id.label("p"), E.user_id.label("u"), E.at.label("at")).where(*w, E.type == "click").subquery()
    ords = dict(db.execute(select(tap.c.p, func.count(func.distinct(T.id))).select_from(tap).join(O, O.buyer_id == tap.c.u).join(T, T.order_id == O.id).where(T.at > tap.c.at, T.at <= tap.c.at + 7 * DAY, T.state.not_in(("refused", "cancelled")), T.store_id == func.coalesce(select(B.store_id).where(B.promotion_id == tap.c.p).limit(1).scalar_subquery(), T.store_id)).group_by(tap.c.p)).all())
    g = lambda p, t, i: n.get((p, t), (0, 0))[i]      # noqa: E731
    return {b.id: {"seen": g(p, "render", 1), "views": g(p, "render", 0), "taps": g(p, "click", 1), "watched": g(p, "complete", 1), "hidden": g(p, "hide", 1), "orders": ords.get(p, 0)} for p, b in by.items()}


# ---------------------------------------------------------------- what a person sees
CHOICE = {"news": True, "follow": True, "picked": False, "moving": True, "video": False}

def choice(db: Session, u: M.User) -> dict:
    r = db.get(M.KV, (MINE, u.id)); v = r.value if r and isinstance(r.value, dict) else {}
    return {**{k: v[k] if isinstance(v.get(k), bool) else d for k, d in CHOICE.items()}, "hidden": [x for x in v.get("hidden") or [] if isinstance(x, str)][:200]}

class MeIn(BaseModel):
    news: bool | None = None; follow: bool | None = None; picked: bool | None = None; moving: bool | None = None; video: bool | None = None; hide: str | None = Field(None, max_length=40); show: str | None = Field(None, max_length=40)

def _me(db: Session, u: M.User) -> dict:
    c = choice(db, u); names = dict(db.execute(select(Brand.id, Brand.name).where(Brand.id.in_(c["hidden"]))).all()) if c["hidden"] else {}; return {**c, "hidden": [{"id": x, "name": names[x]} for x in c["hidden"] if x in names]}

@router.get("/shop/banners/me")
def get_me(u: M.User = Depends(current_user), db: Session = Depends(get_db)): SA.need(db, u); return _me(db, u)

@router.put("/shop/banners/me")
def put_me(b: MeIn, u: M.User = Depends(write_limit("shop_case")), db: Session = Depends(get_db)):
    SA.need(db, u); c = choice(db, u); c |= {k: v for k in CHOICE if (v := getattr(b, k)) is not None}
    if b.hide and db.get(Brand, b.hide) and b.hide not in c["hidden"]: c["hidden"] = [*c["hidden"], b.hide][-200:]
    if b.show: c["hidden"] = [x for x in c["hidden"] if x != b.show]
    kv_put(db, MINE, u.id, c); db.commit(); return _me(db, u)

def _follows(db: Session, u: M.User, owners: set[str]) -> set[str]:
    return set(db.scalars(select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == "follow", M.Edge.target.in_(owners)))) if owners else set()

def _looked(db: Session, u: M.User) -> set[str]:
    """The kinds of what this person wished for or bought here. Only read when they switched "Picked for me" on."""
    a = select(S.ShopItem.kind_id).join(S.ShopWish, S.ShopWish.product_id == S.ShopItem.product_id).where(S.ShopWish.user_id == u.id); L = S.ShopOrderLine
    b = select(S.ShopItem.kind_id).join(L, L.product_id == S.ShopItem.product_id).join(S.ShopOrderPart, S.ShopOrderPart.id == L.part_id).join(S.ShopOrder, S.ShopOrder.id == S.ShopOrderPart.order_id).where(S.ShopOrder.buyer_id == u.id)
    return {k for k in db.scalars(a.union(b).limit(200)) if k}

def _kinds(db: Session, kind: str) -> set[str]:
    k = db.get(S.ShopKind, kind); return {kind, *([k.parent_id] if k and k.parent_id else [])}

@router.get("/shop/banners")
def shown(page: Literal["home", "kind", "search", "list", "open", "foot", "side", "driver", "hood", "store", "book", "lift", "desk"], kind: str = Query("", max_length=40), q: str = Query("", max_length=80), state: str = Query("", pattern=r"^([A-Za-z]{2})?$"), pin: str = Query("", pattern=r"^(\d{6})?$"),
          platform: str = Query("", pattern="^(android|ios|web)?$"), device: str = Query("", pattern="^(phone|tablet|desktop)?$"), deviceId: str = Query("", max_length=64), hood: str = Query("", max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The places of one page with their banners, never more than a place holds. Nothing to show: an empty list, and the page draws nothing."""
    from .models_shop_drivers import LIVE, ShopJob
    from .shop_base import where_pin
    none = {"places": []}; sf = PAGES[page]; all_slots = slots(db); here = {k: s for k, s in all_slots.items() if s["page"] == page and s["on"] is True}
    if not here or not any(SA.on(db, u, k) for k in {"driver": ("shopDrivers", "lift"), "lift": ("lift",)}.get(page, ("shop",))): return none
    if page in ("driver", "lift") and _lift_runs(db, u, page): return none      # never while a lift or a parcel is asked for or runs
    if page == "hood":
        from .shop_hoods import paid_here
        if not paid_here(db, u, hood, min(s.get("every") or 8 for s in here.values())): return none
    if page == "driver" and db.scalar(select(ShopJob.id).where(ShopJob.driver_id == u.id, ShopJob.state.in_(LIVE)).limit(1)): return none      # never during a delivery
    if page == "open" and db.scalar(select(P.PromotionEvent.event_id).where(P.PromotionEvent.user_id == u.id, P.PromotionEvent.type == "serve", P.PromotionEvent.day == P._day(M.now_ms()), P.PromotionEvent.place == sf).limit(1)): return none      # one a day, whichever it was
    c = choice(db, u); w = where_pin(db, pin) if pin else {}; rows = P.candidates(db, u, "card", (w.get("state_code") or state or u.state or "").upper(), pin, surface=sf, platform=platform, device=device, district=w.get("district") or "")
    if not rows: return none
    say = f" {_norm(q)} "; ks = _kinds(db, kind) if kind else set(); sold = SA.on(db, u, "shopFeatured"); first = first_of(all_slots, page); stores = _open_stores(db, u, {p.style.get("store") for p in rows if (p.style or {}).get("store")})
    ok: dict[str, list] = {}
    for p in rows:
        st = p.style or {}; own = p.klass in P.OWN_CLASSES; slot = st.get("slot") or first
        if slot not in here or p.brand_id in c["hidden"] or (p.klass in ("official", "internal") and not c["news"]): continue
        if not own and (not sold or page in OWN_PAGES or (st.get("store") and st["store"] not in stores)): continue
        if st.get("kinds") and not ks & set(st["kinds"]): continue
        if st.get("search") and not any(f" {w} " in say for w in st["search"]): continue
        if page == "search" and not own and not st.get("search"): continue      # paid words only for who searched them
        ok.setdefault(slot, []).append(p)
    follow = _follows(db, u, {s.owner_id for s in stores.values()}); like = _looked(db, u) if c["picked"] else set(); out = []
    brands = {b.id: b for b in db.scalars(select(Brand).where(Brand.id.in_({p.brand_id for ps in ok.values() for p in ps})))}
    for k, s in sorted(here.items(), key=lambda x: (x[1]["pos"], x[0])):
        def rank(p):
            st = p.style or {}; x = stores.get(st.get("store")); return (p.klass in P.OWN_CLASSES, not (c["follow"] and x and x.owner_id in follow), not like & set(st.get("kinds") or []))      # who paid has a right to the place; ours fills what is left
        items = []
        for p in sorted(ok.get(k, []), key=rank)[:s["most"]]:
            P._record_serve(db, u, p, deviceId, sf, f"{platform} {device}".strip()); st = p.style or {}; x = stores.get(st.get("store"))
            why = ["It is for " + ("everybody" if not any((p.zone or {}).get(z) for z in ("states", "districts", "pins")) else "people where you are"), *(["You searched for these words"] if st.get("search") else []), *(["You are looking at this kind"] if st.get("kinds") else []),
                   *(["You follow this store"] if x and x.owner_id in follow else []), *(["You looked at things like this here"] if like & set(st.get("kinds") or []) else [])]
            items.append({**P.item_json(db, p, brands[p.brand_id], u), "tone": st.get("tone") or "a", "moving": bool(st.get("moving")) and c["moving"], "plays": c["video"], "sponsored": p.klass not in P.OWN_CLASSES, "why": why})
        if items: out.append({"id": k, "pos": s["pos"], "size": s["size"], "every": s.get("every"), "items": items})
    db.commit(); return {"places": out}

def _lift_runs(db: Session, u: M.User, page: str) -> bool:
    from .models_lift import OVER, LiftOrder as L
    return db.scalar(select(L.id).where(L.driver_id == u.id if page == "driver" else L.person_id == u.id, L.state.not_in(OVER)).limit(1)) is not None

def _open_stores(db: Session, u: M.User, ids: set) -> dict[str, S.ShopStore]:
    from .shop_base import seller_gone
    return {s.id: s for s in db.scalars(select(S.ShopStore).where(S.ShopStore.id.in_(ids), S.ShopStore.state == "open")) if not seller_gone(db, u, s)} if ids else {}


# ---------------------------------------------------------------- the staff's desks
def _days(b: B) -> str:
    f = lambda t: f"{(d := dt.datetime.fromtimestamp(t / 1000, IST)).day} {d:%b}"      # noqa: E731
    return f"{f(b.from_at)} to {f(b.until_at - 1)}"

FIELDS = [{"key": "name", "name": "Name", "kind": "text"}, {"key": "most", "name": "Most at once", "kind": "number"}, {"key": "perDay", "name": "A person sees one, times a day", "kind": "number"}, {"key": "pos", "name": "After how many parts of the page (0: on top)", "kind": "number"},
          {"key": "who", "name": "Who may book", "kind": "choice", "choices": [["", "LoopVib only"], ["store", "Stores"], ["brand", "Brands"], ["store,brand", "Stores and brands"]]}]
def _filled(s: dict) -> list[dict]: return [{**f, "value": ",".join(s["who"]) if f["key"] == "who" else s.get(f["key"])} for f in [*FIELDS, *([{"key": "every", "name": "One in how many products", "kind": "number"}] if s["page"] == "list" else [])]]

@SA.desk("banner-places", "Places for banners", area="config", group="Banners", by_place=False)
def _places(db: Session, a: M.User, q: SA.Ask) -> dict:
    w = {(): "LoopVib only", ("store",): "Stores", ("brand",): "Brands"}
    return {"head": ["Place", "Page", "Size", "Most at once", "Each person sees it", "Who may book", "On"], "rows": [{"id": k, "cells": [s["name"], PAGE_NAMES[s["page"]], SIZES[s["size"]], f"{s['most']} in {s['every']}" if s.get("every") else s["most"], f"{s['perDay']} a day", w.get(tuple(s["who"]), "Stores, brands"), s["on"]], "on": s["on"]} for k, s in slots(db).items() if q.q.lower() in s["name"].lower()]
            + [{"id": "new", "cells": ["New place", "", "", "", "", "", ""]}]}

@SA.one("banner-places")
def _place(db: Session, a: M.User, rid: str) -> dict | None:
    if rid == "new":
        return {"title": "New place", "actions": [{"key": "make", "name": "Make it (it starts OFF)", "fields": [*FIELDS, {"key": "page", "name": "Page", "kind": "choice", "choices": [[k, v] for k, v in PAGE_NAMES.items() if k != "open"], "must": True}, {"key": "size", "name": "Size", "kind": "choice", "choices": [[k, v] for k, v in SIZES.items() if k != "full"], "must": True}]}]}
    s = slots(db).get(rid)
    return s and {"title": s["name"], "tags": ["On" if s["on"] else "Off"], "facts": [["Page", "", PAGE_NAMES[s["page"]]], ["Size", "", SIZES[s["size"]]]], "actions": [{"key": "off" if s["on"] else "on", "name": "Switch off" if s["on"] else "Switch on"}, {"key": "edit", "name": "Change", "fields": _filled(s)}, *([] if rid in START else [{"key": "remove", "name": "Remove", "danger": True}])]}

@SA.act("banner-places")
def _place_do(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    s = dict(slots(db).get(rid) or {}); given = {k: (x.split(",") if x else []) if k == "who" and isinstance(x, str) else x for k, x in v.items() if k in ("name", "most", "perDay", "pos", "who", "every") and x is not None}
    if action == "make": rid = f"p_{M.nid('x')[-8:]}".lower(); s = {"most": 1, "perDay": 3, "pos": 0, "who": [], "on": False, "every": 8 if v.get("page") == "list" else None, "page": v.get("page"), "size": v.get("size"), **given}
    elif action == "edit": s |= given
    elif action == "remove":
        if db.scalar(select(B.id).where(B.slot_id == rid, B.state.in_(TAKES), B.until_at > M.now_ms()).limit(1)): raise HTTPException(409, "Somebody has booked it. Switch it off for new ones, and remove it when they are over")
        save_slot(db, rid, {**s, "on": False}); r = kv_lock(db, "shop", "banner_places"); r.value = {k: x for k, x in r.value.items() if k != rid}; return {"said": "Removed"}
    else: s["on"] = action == "on"
    if action == "edit" and (worst := max([0, *(s["most"] - free(db, s, rid, b.kind_id, b.words or [], b.area, b.from_at, b.until_at) for b in db.scalars(select(B).where(B.slot_id == rid, B.state.in_(TAKES), B.until_at > M.now_ms())))])) > s["most"]: raise HTTPException(409, f"{worst} are booked at once already")
    save_slot(db, rid, s); return {"said": "Saved"}

def _where(db: Session, q: SA.Ask, b: B) -> bool:
    st, _, di = b.area.partition(":")
    if not q.where.all and (b.area == "IN" or not q.where.covers(st, b.area if di else None)): return False
    return not (q.district and not holds(b.area, q.district)) and not (q.state and not (holds(b.area, q.state) or st == q.state))

@SA.desk("banner-calendar", "Calendar", area="shop_stores", group="Banners", part="shopFeatured")
def _calendar(db: Session, a: M.User, q: SA.Ask) -> dict:
    """tab: 2026-12-22:week. One line for each place and lane, with who has it."""
    day, _, span = q.tab.partition(":"); now = M.now_ms(); t0 = midnight(day) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) else midnight(f"{dt.datetime.fromtimestamp(now / 1000, IST):%Y-%m-%d}"); t1 = until(t0, {"day": "day", "month": "month", "year": "month"}.get(span, "week"), 12 if span == "year" else 1)
    sl = slots(db); rows = [b for b in db.scalars(select(B).where(B.state.in_(TAKES), B.until_at > t0, B.from_at < t1).order_by(B.from_at, B.at)) if _where(db, q, b)]; names = dict(db.execute(select(S.ShopStore.id, S.ShopStore.name).where(S.ShopStore.id.in_({b.store_id for b in rows}))).all())
    lanes: dict[str, list[list[B]]] = {}
    for b in rows:
        ls = lanes.setdefault(f"{b.slot_id}|{b.kind_id or ''}|{','.join(b.words or [])}|{b.area}", [])
        ln = next((x for x in ls if x[-1].until_at <= b.from_at), None)
        if ln is None: ls.append([b])
        else: ln.append(b)
    bars = [{"place": " ".join(x for x in (sl.get(k.split("|")[0], {}).get("name", "Place"), k.split("|")[1], k.split("|")[2]) if x), "area": area_name(db, k.split("|")[3]), "lane": i + 1, "bars": [{"id": b.id, "name": names.get(b.store_id, "LoopVib"), "from": max(b.from_at, t0), "until": min(b.until_at, t1), "waits": b.state == "waiting"} for b in x]} for k, ls in lanes.items() for i, x in enumerate(ls)]
    return {"from": t0, "until": t1, "calendar": bars, "head": ["Place", "Where", "Who", "Days", "Now"], "rows": [{"id": b.id, "cells": [sl.get(b.slot_id, {}).get("name", "Place"), area_name(db, b.area), names.get(b.store_id, "LoopVib"), _days(b), "Waiting" if b.state == "waiting" else state_of(b, now).title()]} for b in rows]}

@SA.desk("banner-waiting", "Banners to look at", area="shop_stores", group="Banners", part="shopFeatured", busy=lambda db: db.scalar(select(B.id).where(B.state == "waiting").limit(1)) is not None)
def _waiting(db: Session, a: M.User, q: SA.Ask) -> dict:
    now = M.now_ms(); t0 = midnight(f"{dt.datetime.fromtimestamp(now / 1000, IST):%Y-%m-%d}")
    rows = [b for b in db.scalars(select(B).where((B.state == "waiting") | ((B.state == "approved") & (B.until_at > now))).order_by(func.coalesce(B.paid_at, B.at).desc()).limit(2000)) if (b.state == "waiting" or b.change) and _where(db, q, b)]      # a JSON null is not a database NULL: looked at here
    t = lambda b: b.paid_at or b.at; n = {"today": sum(t(b) >= t0 for b in rows), "yesterday": sum(t0 - DAY <= t(b) < t0 for b in rows), "older": sum(t(b) < t0 - DAY for b in rows)}; tab = q.tab or "today"      # noqa: E731
    rows = [b for b in rows if {"today": t(b) >= t0, "yesterday": t0 - DAY <= t(b) < t0, "older": t(b) < t0 - DAY}.get(tab, True)]; names = dict(db.execute(select(S.ShopStore.id, S.ShopStore.name).where(S.ShopStore.id.in_({b.store_id for b in rows}))).all()); sl = slots(db)
    if q.q: rows = [b for b in rows if q.q.lower() in f"{names.get(b.store_id, '')} {b.id}".lower()]
    return {"tabs": [[k, f"{w}, {n[k]}"] for k, w in (("today", "Today"), ("yesterday", "Yesterday"), ("older", "Older"))], "head": ["Time", "Who", "What", "Paid", "Noticed"],
            "rows": [{"id": b.id, "cells": [{"at": t(b)}, names.get(b.store_id, "LoopVib"), "Change the picture" if b.change else f"{sl.get(b.slot_id, {}).get('name', 'Place')}, {_days(b)}", "In plan" if b.in_plan else "Yes", " ".join(noticed(b)) or "Nothing"]} for b in rows[:q.limit]]}

def _staff_saw(b: B) -> str:
    """What staff look at before they decide. It goes out with "Yes" and comes back with it."""
    return hashlib.sha256(json.dumps(b.change or b.creative or {}, sort_keys=True).encode()).hexdigest()[:16]

@SA.one("banner-waiting")
def _booking(db: Session, a: M.User, rid: str) -> dict | None:
    b = db.get(B, rid); s = db.get(S.ShopStore, b.store_id) if b and b.store_id else None
    if not s: return None
    c = b.change or b.creative or {}; st, _, di = b.area.partition(":"); now = state_of(b, M.now_ms()); sl = slots(db).get(b.slot_id, {"name": "Place"}); n = results(db, [b]).get(b.id); wait = b.state == "waiting" or bool(b.change)
    return {"title": s.name, "tags": [now, *noticed(b)], "place": {"state": None if b.area == "IN" else st, "district": b.area if di else None}, "pictures": [c["media"]] if c.get("media") else [],
            "facts": [["Place", "", f"{sl['name']}, {area_name(db, b.area)}"], ["Days", "", _days(b)], ["Title", "", c.get("title", "")], ["Words", "", c.get("text", "")], ["Opens", "", c.get("opens", "")], ["Price", "", {"paise": b.price} if b.price is not None else {"unset": True}], *([["Seen, taps, orders", "", f"{n['seen']}, {n['taps']}, {n['orders']}"]] if n else [])],
            "actions": [*([{"key": "yes", "name": "Yes", "seen": _staff_saw(b)}, {"key": "no", "name": "No" if b.change else "No, money back", "danger": True}] if wait else []), *([{"key": "ask", "name": "Ask for a change"}] if b.state == "waiting" else []), *([{"key": "stop", "name": "Stop it", "danger": True}] if now in ("approved", "running") else [])]}
SA.one("banner-calendar")(_booking)

@SA.act("banner-waiting")
def _decide(db: Session, a: M.User, rid: str, action: str, reason: str, values: dict) -> dict:
    b = db.get(B, rid, with_for_update=True, populate_existing=True)
    if action == "yes" and values.get("seen") != _staff_saw(b): raise HTTPException(409, "It changed. Look again, then decide")
    if action == "yes": approve(db, a, b); return {"said": "It starts and ends by itself"}
    if action == "no": refuse(db, a, b, reason); return {"said": "Told"}
    if action == "ask": b.reason = reason[:300]; _tell(db, b, "Please change your banner", reason); return {"said": "Asked"}
    _stop(db, b, reason); _tell(db, b, "Your banner was stopped", reason); return {"said": "Stopped"}
SA.act("banner-calendar")(_decide)

@SA.desk("banner-results", "What came of it", area="shop_stores", group="Banners", part="shopFeatured")
def _results(db: Session, a: M.User, q: SA.Ask) -> dict:
    """tab: day, week, month, or 2026-12-01:2026-12-31."""
    now = M.now_ms(); x, _, y = q.tab.partition(":"); frm, to = (midnight(x), midnight(y) + DAY) if y else (now - {"day": 1, "month": 30}.get(x, 7) * DAY, now)
    rows = [b for b in db.scalars(select(B).where(B.promotion_id.is_not(None), B.until_at > frm, B.from_at < to).order_by(B.from_at.desc()).limit(500)) if _where(db, q, b)]; n = results(db, rows, frm, to); sl = slots(db); names = dict(db.execute(select(S.ShopStore.id, S.ShopStore.name).where(S.ShopStore.id.in_({b.store_id for b in rows}))).all())
    return {"tabs": [["week", "Week"], ["day", "Day"], ["month", "Month"]], "head": ["Banner", "Store", "Seen by", "Taps", "Watched to the end", "Orders", "Place"], "note": "One person is counted once. An order counts for 7 days after a tap.",
            "rows": [{"id": b.id, "cells": [b.creative.get("title", ""), names.get(b.store_id, ""), r["seen"], r["taps"], r["watched"] if b.creative.get("video") else "", r["orders"], sl.get(b.slot_id, {}).get("name", "")]} for b in rows if (r := n.get(b.id))]}
SA.one("banner-results")(_booking); SA.act("banner-results")(_decide)

@SA.tile
def _tile(db: Session, a: M.User, w: SA.Where) -> dict | None:
    return {"name": "Banners to look at", "value": db.scalar(select(func.count()).select_from(B).where(B.state == "waiting")) or 0, "note": "", "desk": "banner-waiting"} if w.all else None
