"""Home services (owner's yes, 17 Dec): somebody who helps at home, cooks at your home, or shows you a place. One more kind of booking of the shop, not a second shop:
a helper is a shop_stores row (its kinds home_help, home_cook, home_guide; opening, papers, hours, plans and fees as every store), a visit is a shop_bookings row (shop_book.py),
fees are shop_fee_rules, times are shop_times, stars are reviews. No table of its own. Everything starts OFF: shop + shopHome + the kind's own part, and each kind's place has to be opened.

  GET  /home/start                                  kinds of help, which parts are on, the person's own helper pages
  GET  /home/helpers?kind=&pin=|lat=&lng=&wish=&language=      helpers near. wish (woman, man) only puts those first: nobody is hidden
  GET  /home/helpers/{sid} · GET /home/helpers/{sid}/times?kind=&day=&minutes=&by= · POST …/price (the bill before booking) · POST …/book
  GET  /home/bookings/{id} · POST /home/bookings/{id}/{step} · GET …/pass · GET …/receipt
  GET|PUT /home/stores/{sid}                        the helper's own page: what they do, prices, languages, how far, the pause between two jobs
asked → yes (code, chat, address) → way → here → started → came (the customer's code, or the customer says it is finished). no, cancelled, missed: shop_book.
Money goes straight from the customer to the helper ("You said you paid"): nothing here collects it, and only a written word of the helper says it came. LoopVib's own parts leave the helper's wallet when
the work is done, as Lift's do. An empty fee is not charged. The accepted bill is frozen on the booking. The address is kept sealed, and the helper reads it from yes until the end.
Help for an older person is company and housework, never medical care. RAJI finds and prepares: a person books, pays and says yes."""
import re, secrets
from datetime import date, datetime, timedelta
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_base as B, shop_book as K, shop_money as MO, shop_papers as PA, shop_pay as SP
from .crypto_store import decrypt, encrypt
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit
from .security import audit, current_user
from .shop_print import tell
from .shop_times import TIMES, rule

router = APIRouter(tags=["home-services"]); WRITE = write_limit("shop"); BK = S.ShopBooking; NS = "homeservices"; HOME = "shopHome"
PART = {"home_help": "shopHomeHelp", "home_cook": "shopHomeCook", "home_guide": "shopHomeGuide"}      # the kind of store -> its part
EXTRA = {"offers": "shopHomeOffers", "dates": "shopHomeDates", "gate": "shopHomeGate", "tips": "shopHomeTips", "more": "shopHomeMore", "wish": "shopHomeWish",
         "now": "shopHomeNow", "any": "shopHomeAny", "swap": "shopHomeSwap", "far": "shopHomeFar", "costs": "shopHomeCosts", "errands": "shopHomeErrands", "pharmacy": "shopHomePharmacy", "pause": "shopHomePause"}      # the second line: home_more.py
for _p in (*PART.values(), *EXTRA.values()): META[_p] = (*META[_p][:3], ["shop", HOME])
TIMES.update({"homeLeastMin": (60, 15, 720, "min", "Shortest visit", "Home services"), "homeMostMin": (600, 60, 720, "min", "Longest visit on one day", "Home services"), "homeDayMin": (480, 120, 720, "min", "A whole day is", "Home services"),
              "homeSoonMin": (120, 15, 1440, "min", "It is urgent when it begins within", "Home services"), "homeAbsentMin": (30, 5, 240, "min", "The customer may say “nobody came” after", "Home services"),
              "homeNightFrom": (21 * 60, 0, 1439, "clock", "Night begins", "Home services"), "homeNightTo": (6 * 60, 0, 1439, "clock", "Night ends", "Home services"), "homeDatesMost": (31, 2, 62, "count", "Days in one booking", "Home services"),
              "homeOffersMost": (6, 1, 20, "count", "Price offers in one booking", "Home services"), "homePriceCheck": (1, 0, 1, "yes", "Staff say yes to a helper's new prices first", "Home services"),
              "homeChatH": (24, 0, 168, "hours", "The chat stays open after the visit", "Home services"), "homeCodeMin": (60, 0, 720, "min", "The helper may start this long before the time", "Home services")})
# fees of the shop's one table. to: who gets it. Nothing filled in = not charged
FEES = {"home_fee": ("LoopVib fee", "loopvib"), "home_travel": ("Travel", "helper"), "home_far": ("Outside the usual distance", "helper"), "home_back": ("The way back", "helper"), "home_night": ("Night", "helper"), "home_festival": ("Festival day", "helper"), "home_weekend": ("Weekend", "helper"), "home_soon": ("Urgent", "helper"),
        "home_people": ("Many people", "helper"), "home_shopping": ("Bringing the food", "helper"), "home_cancel": ("Called off late", "helper"), "home_missed": ("Nobody at home", "helper"), "home_advance": ("Paid before it begins", "helper"), "home_share": ("LoopVib's part of the work", "loopvib")}
MO.KINDS = (*MO.KINDS, *(k for k in FEES if k not in MO.KINDS)); PA.FEES.update({k: f"Home services: {n[0].lower() + n[1:] if not n.startswith('LoopVib') else n}" for k, (n, _) in FEES.items()})
BYS = ("hour", "day", "week", "month", "person", "work"); RATES = (*BYS, "extra")      # extra: for one more hour on the day
LANGS = ("English", "Hindi", "Tamil", "Telugu", "Kannada", "Malayalam", "Marathi", "Bengali", "Gujarati", "Punjabi", "Odia", "Assamese", "Urdu")
# what people can ask for. The admin adds, changes and switches off; no price is written here
START = {"cleaning": ("House cleaning", "home_help"), "deep": ("Deep cleaning", "home_help"), "dishes": ("Washing dishes", "home_help"), "laundry": ("Washing and ironing", "home_help"), "bathroom": ("Bathroom cleaning", "home_help"), "kitchen": ("Kitchen help", "home_help"),
         "tidy": ("Putting things in order", "home_help"), "garden": ("Garden and plants", "home_help"), "errands": ("Shopping and errands", "home_help"), "elder": ("Company for an older person", "home_help"), "event": ("Help at a family event", "home_help"), "fullday": ("Helper for the whole day", "home_help"),
         "meal": ("One meal", "home_cook"), "daily": ("Cooking every day", "home_cook"), "party": ("Cooking for a party", "home_cook"), "festival": ("Festival food", "home_cook"),
         "city": ("City walk", "home_guide"), "temple": ("Temples and history", "home_guide"), "nature": ("Nature and hills", "home_guide"), "food": ("Food walk", "home_guide"), "daytrip": ("Full-day tour", "home_guide")}
NOTE = {"elder": "Company and housework only. No medical care, no medicine."}


# ---------------------------------------------------------------- kinds and switches
def kinds(db: Session) -> dict[str, dict]:
    """id -> {name, side, on, note, by, mode, price, least, most, gstBps}. mode: helper (own price), admin (one price for all), talk (own price, and it may be talked about)."""
    r = db.get(M.KV, (NS, "kinds")); own = r.value if r and isinstance(r.value, dict) else {}
    base = {k: {"name": n, "side": s, "on": True, "note": NOTE.get(k, ""), "by": ["hour", "day", "week", "month"] if s == "home_help" else ["person", "day"] if s == "home_guide" else ["person", "work", "month"], "mode": "talk", "price": {}, "least": None, "most": None, "gstBps": None} for k, (n, s) in START.items()}
    for k, v in own.items(): base[k] = {**base.get(k, {"name": k, "side": "home_help", "on": True, "note": "", "by": ["hour"], "mode": "talk", "price": {}, "least": None, "most": None, "gstBps": None}), **v}
    return base

def is_home(s: S.ShopStore | None) -> bool: return bool(s and s.kind in PART)
def opened(db: Session, u: M.User | None, s: S.ShopStore, extra: str | None = None) -> bool: return is_home(s) and B.on(db, u, HOME, s) and B.on(db, u, PART[s.kind], s) and (not extra or B.on(db, u, EXTRA[extra], s))
def _may(db: Session, u: M.User, part: str) -> bool:
    from .feature_center import may
    return may(db, u, "shop") and may(db, u, HOME) and may(db, u, part) and cash(db, u)
def cash(db: Session, u: M.User, amount: int = 0) -> bool:
    """Today a helper is paid by the customer directly and in no other way: the admin's "Cash to the helper" with its highest amount (money_pauses.cash). While that is off there is no way to pay, so nothing new can be booked and no price is shown. What was booked is finished as agreed."""
    from . import money_pauses as MP
    return MP.cash(db, u, "helper", amount)

def need(db: Session, u: M.User) -> None:
    if not any(_may(db, u, p) for p in PART.values()): raise HTTPException(404, "Not available")

def mine(s: S.ShopStore) -> dict:
    v = (s.settings or {}).get("home") or {}
    return {"on": v.get("on") is True, "kinds": v.get("kinds") or [], "sex": v.get("sex"), "languages": v.get("languages") or [], "since": v.get("since"), "km": v.get("km"), "far": v.get("far"), "rates": v.get("rates") or {}, "wait": v.get("wait"), "offers": v.get("offers") is True,
            "pause": v.get("pause") or 0, "mostDay": v.get("mostDay"), "wish": v.get("wish"), "food": v.get("food") or [], "ahead": v.get("ahead") or 30, "changeHours": v.get("changeHours", 2), "closed": v.get("closed") or [], "places": v.get("places") or []}

def rates(k: dict, h: dict, kid: str) -> dict:
    """{by: paise} that count for this helper and this kind: the admin's price when there is one price for all."""
    own = (h["rates"].get(kid) or {}) if k["mode"] != "admin" else k["price"]
    return {b: own[b] for b in RATES if isinstance(own.get(b), int) and (b == "extra" or b in k["by"])}

def helper(db: Session, u: M.User, sid: str, new: bool = True) -> S.ShopStore:
    """new: somebody looks or books now. False: a visit that is booked already looks for another helper or another time."""
    s = db.get(S.ShopStore, sid[:40]); o = db.get(M.User, s.owner_id) if s else None
    if not s or s.state != "open" or not o or o.suspended or not opened(db, u, s) or not mine(s)["on"] or B.seller_gone(db, u, s) or s.owner_id == u.id or (s.settings or {}).get("paperEnded") or (wallet_open(db, s) and SP.may_sell(db, s)): raise HTTPException(404, "This helper isn't available now")
    from .shop_plan_limits import full
    if new and (not cash(db, u) or full(db, s, "bookings")): raise HTTPException(404, "This helper isn't available now")
    return s

def wallet_open(db: Session, s: S.ShopStore) -> bool:
    """Can the helper put money into the wallet today? If not, LoopVib takes nothing from it and hides nobody for an empty one: they could not do anything about it."""
    from . import money_pauses as MP
    return MP.shown(db, db.get(M.User, s.owner_id), "shop_wallet")

def reach(db: Session, u: M.User, s: S.ShopStore) -> float:
    """How far this helper comes: their usual distance, and further when they said so and the part is open."""
    h = mine(s); return max(h["km"], h["far"] or 0) if h["km"] and h["far"] and opened(db, u, s, "far") else h["km"] or 10**6

def _stars(db: Session, ids: list[str]) -> dict[str, tuple]:
    from .leaving import away_sql
    q = select(M.Review.target_id, func.avg(M.Review.rating), func.count()).join(M.User, M.User.id == M.Review.author_id).where(M.Review.type == "home", M.Review.target_id.in_(ids), M.Review.status == "visible", M.User.suspended.is_(False), away_sql(M.Review.author_id, "")).group_by(M.Review.target_id)
    return {i: (round(float(a), 1), n) for i, a, n in db.execute(q)} if ids else {}
def _done(db: Session, ids: list[str]) -> dict[str, int]: return dict(db.execute(select(BK.store_id, func.count()).where(BK.store_id.in_(ids), BK.state == "came").group_by(BK.store_id)).all()) if ids else {}

def papers_checked(db: Session, s: S.ShopStore) -> bool:
    """May the page say "LoopVib checked this person's papers"? Only when the kind needs a paper (the store desk opens such a page only with every needed one right),
    a person of our staff decided about the page, and no paper has ended since. A kind without papers says nothing."""
    from .shop_needs import rule as needs
    return s.decided_at is not None and not (s.settings or {}).get("paperEnded") and "needed" in needs(db, s.kind)["papers"].values()

def card(db: Session, s: S.ShopStore, ks: dict, kid: str | None, stars: dict, done: dict, km: float | None = None) -> dict:
    h = mine(s); st = stars.get(s.id); ids = [i for i in h["kinds"] if i in ks and ks[i]["on"] and ks[i]["side"] == s.kind]
    r = rates(ks[kid], h, kid) if kid in ids else {}; by = next((b for b in BYS if b in r), None)
    return {"id": s.id, "name": s.name, "side": s.kind, "picture": s.logo, "town": s.town, "km": km, "sex": h["sex"], "languages": h["languages"], "since": h["since"], "kinds": [{"id": i, "name": ks[i]["name"]} for i in ids], "food": h["food"], "places": h["places"],
            "stars": st[0] if st else None, "reviews": st[1] if st else 0, "done": done.get(s.id, 0), "from": {"by": by, "price": r[by]} if by else None, "checked": papers_checked(db, s)}


@router.get("/home/start")
def start(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    ks = kinds(db); sides = [s for s, p in PART.items() if _may(db, u, p)]; own = [s for s, r in B.mine(db, u) if is_home(s)]
    if not sides and not own: raise HTTPException(404, "Not available")
    return {"sides": sides, "kinds": [{"id": i, "name": k["name"], "side": k["side"], "note": k["note"], "by": k["by"]} for i, k in ks.items() if k["on"] and k["side"] in sides], "parts": {n: _may(db, u, p) for n, p in EXTRA.items()}, "languages": LANGS,
            "mine": [{"id": s.id, "name": s.name, "state": s.state, "side": s.kind, "on": mine(s)["on"]} for s in own]}

@router.get("/home/helpers")
def helpers(kind: str = Query(max_length=40), pin: str = Query("", max_length=6), lat: float | None = Query(None, ge=-90, le=90), lng: float | None = Query(None, ge=-180, le=180), wish: Literal["", "woman", "man"] = "", language: str = Query("", max_length=20), place: str = Query("", max_length=60), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    ks = kinds(db); k = ks.get(kind)
    if not k or not k["on"] or not _may(db, u, PART[k["side"]]): raise HTTPException(404, "Not available")
    ST = S.ShopStore; q = select(ST).where(ST.state == "open", ST.kind == k["side"], ST.owner_id != u.id, ST.settings["home"]["on"].as_boolean().is_(True)); at = B.where_pin(db, pin) if re.fullmatch(r"\d{6}", pin) else {}
    if lat is not None and lng is not None: q = q.where(ST.lat.between(lat - .5, lat + .5), ST.lng.between(lng - .55, lng + .55))
    elif re.fullmatch(r"\d{6}", pin): q = q.where(or_(ST.pin == pin, *([ST.district == at["district"]] if at else [])))      # a PIN code the list doesn't know still finds its own helpers
    else: return {"items": [], "wish": False}
    found = []
    for s in db.scalars(q.order_by(ST.at.desc()).limit(300)):
        h = mine(s); km = B.km(lat, lng, s.lat, s.lng)
        if kind not in h["kinds"] or not rates(k, h, kind) or (km is not None and km > reach(db, u, s)): continue
        try: helper(db, u, s.id)
        except HTTPException: continue
        found.append((s, km))
    ids = [s.id for s, _ in found]; st, dn = _stars(db, ids), _done(db, ids); w = wish if wish and _may(db, u, EXTRA["wish"]) else ""
    out = [card(db, s, ks, kind, st, dn, km) for s, km in found]
    pl = place.strip().lower()
    out.sort(key=lambda c: (bool(w) and c["sex"] != w, bool(pl) and not any(pl in x.lower() or x.lower() in pl for x in c["places"]), bool(language) and language not in c["languages"], c["km"] if c["km"] is not None else 999, -(c["stars"] or 0), c["name"]))      # a wish only orders the list
    return {"items": out[:100], "wish": bool(w)}

@router.get("/home/helpers/{sid}")
def one_helper(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_reviews import summary
    s = helper(db, u, sid); ks = kinds(db); h = mine(s); c = card(db, s, ks, None, _stars(db, [s.id]), _done(db, [s.id])); rv = summary(db, u, "home", s.id)
    return {**c, "about": s.about, "offers": h["offers"] and opened(db, u, s, "offers"), "wish": h["wish"], "reviewsList": rv["items"][:20], "ahead": h["ahead"], "changeHours": h["changeHours"], "closed": h["closed"], "parts": {n: opened(db, u, s, n) for n in EXTRA},
            "prices": [{"id": x["id"], "name": x["name"], "note": ks[x["id"]]["note"], "rates": rates(ks[x["id"]], h, x["id"]), "talk": ks[x["id"]]["mode"] == "talk"} for x in c["kinds"]],
            "least": rule(db, "homeLeastMin", s), "most": rule(db, "homeMostMin", s), "datesMost": rule(db, "homeDatesMost", s)}


# ---------------------------------------------------------------- the helper's own page
class HomeIn(BaseModel):
    on: bool; kinds: list[str] = Field(max_length=40); sex: Literal["woman", "man"] | None = None; languages: list[Literal[LANGS]] = Field(default_factory=list, max_length=13); since: int | None = Field(None, ge=1950, le=2100); km: int | None = Field(None, ge=1, le=100); far: int | None = Field(None, ge=1, le=500)
    rates: dict[str, dict[Literal[RATES], int | None]] = Field(default_factory=dict, max_length=40); offers: bool = False; pause: int = Field(0, ge=0, le=240); mostDay: int | None = Field(None, ge=1, le=12); wish: Literal["woman", "man"] | None = None
    food: list[Literal["veg", "egg", "nonveg", "jain", "south", "north"]] = Field(default_factory=list, max_length=6); ahead: int = Field(30, ge=1, le=180); places: list[str] = Field(default_factory=list, max_length=12); changeHours: int = Field(2, ge=0, le=72); closed: list[date] = Field(default_factory=list, max_length=60)

def _page(db: Session, u: M.User, s: S.ShopStore) -> dict:
    ks = kinds(db); return {"store": {"id": s.id, "name": s.name, "state": s.state, "side": s.kind}, **mine(s), "open": opened(db, u, s), "hours": bool(s.hours and any(s.hours.values())), "languagesAll": LANGS, "check": bool(rule(db, "homePriceCheck", s)), "talk": opened(db, u, s, "offers"), "wishes": opened(db, u, s, "wish"), "farOpen": opened(db, u, s, "far"),
                            "all": [{"id": i, "name": k["name"], "note": k["note"], "by": k["by"], "mode": k["mode"], "price": k["price"] if k["mode"] == "admin" else {}, "least": k["least"], "most": k["most"]} for i, k in ks.items() if k["on"] and k["side"] == s.kind]}

@router.get("/home/stores/{sid}")
def page(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid[:40], "manager")
    if not is_home(s): raise HTTPException(404, "Not found")
    return _page(db, u, s)

@router.put("/home/stores/{sid}")
def put_page(sid: str, b: HomeIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid[:40], "manager", lock=True); ks = kinds(db); old = mine(s)
    if not is_home(s): raise HTTPException(404, "Not found")
    if b.on and not opened(db, u, s): raise HTTPException(404, "Not available")
    ids = list(dict.fromkeys(b.kinds))
    b.places = list(dict.fromkeys(x.strip()[:60] for x in b.places if x.strip()))      # places a guide shows (temple, fort, falls); words only, guides only
    if s.kind != "home_guide": b.places = []
    if b.far and (not b.km or b.far <= b.km): raise HTTPException(422, "The farthest distance is more than the usual one")
    if any(i not in ks or ks[i]["side"] != s.kind for i in ids): raise HTTPException(422, "Choose from the list")
    new = {}
    for i in ids:
        k = ks[i]; own = {x: n for x, n in (b.rates.get(i) or {}).items() if n is not None}
        if k["mode"] == "admin": continue
        for x, n in own.items():
            if x != "extra" and x not in k["by"]: raise HTTPException(422, f"{k['name']}: choose another way to count")
            MO.whole(n, k["name"], 1)
            if x != "extra" and x == k["by"][0] and ((k["least"] and n < k["least"]) or (k["most"] and n > k["most"])): raise HTTPException(422, f"{k['name']}: from ₹{PA.rupees(k['least'] or 1)}" + (f" to ₹{PA.rupees(k['most'])}" if k["most"] else ""))
        if own: new[i] = own
    wait = None; live = new
    if new != old["rates"] and rule(db, "homePriceCheck", s) and any(new.get(i) != old["rates"].get(i) for i in new): live, wait = {i: v for i, v in old["rates"].items() if i in new}, {"rates": new, "at": M.now_ms()}      # prices staff said yes to stay until they answer
    elif new == old["rates"]: wait = None
    if b.on and not any((s.hours or {}).values()): raise HTTPException(400, "Fill in your working hours first: the free times come from them")
    if b.on and not any(rates(ks[i], {"rates": new}, i) for i in ids): raise HTTPException(400, "Add a price for at least one kind of help")
    v = {**b.model_dump(exclude={"closed", "rates", "kinds"}), "kinds": ids, "rates": live, "wait": wait, "closed": sorted({d.isoformat() for d in b.closed})}
    if not opened(db, u, s, "wish"): v["wish"] = old["wish"]
    book = {"on": False, "services": [], "together": 1, "ahead": b.ahead, "changeHours": b.changeHours, "auto": False, "closed": v["closed"]}      # shop_book reads days and hours from here; its own page stays off
    s.settings = {**(s.settings or {}), "home": v, "booking": book}; audit(db, u.handle, "home.page", f"{s.id} {'on' if b.on else 'off'}{', new prices' if wait else ''}"); db.commit(); return _page(db, u, s)


# ---------------------------------------------------------------- times and the bill
def _length(db: Session, s: S.ShopStore, by: str, minutes: int | None) -> int:
    n = rule(db, "homeDayMin", s) if by == "day" else minutes or rule(db, "homeLeastMin", s)
    if not rule(db, "homeLeastMin", s) <= n <= max(rule(db, "homeMostMin", s), rule(db, "homeDayMin", s)) or n % 15: raise HTTPException(422, f"A visit is from {rule(db, 'homeLeastMin', s)} to {rule(db, 'homeMostMin', s)} minutes")
    return n

def _full(db: Session, s: S.ShopStore, d: date, but: str | None = None) -> bool:
    if not (most := mine(s)["mostDay"]): return False
    a = int(datetime(d.year, d.month, d.day, tzinfo=B.IST).timestamp() * 1000); q = select(func.count()).select_from(BK).where(BK.store_id == s.id, BK.state.in_(K.LIVE), BK.from_at >= a, BK.from_at < a + B.DAY)
    return (db.scalar(q.where(BK.id != but) if but else q) or 0) >= most

def free(db: Session, s: S.ShopStore, minutes: int, d: date, but: str | None = None) -> list[int]:
    return [] if _full(db, s, d, but) else [x["at"] for x in K.free(db, s, minutes + mine(s)["pause"], d, but)]
def _day(ms: int) -> date: return datetime.fromtimestamp(ms / 1000, B.IST).date()

@router.get("/home/helpers/{sid}/times")
def times(sid: str, day: date = Query(), minutes: int | None = Query(None, ge=15, le=720), by: Literal[BYS] = "hour", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = helper(db, u, sid); n = _length(db, s, by, minutes); return {"minutes": n, "items": [{"at": x, "left": 1} for x in free(db, s, n, day)]}

class Need(BaseModel):
    """What the person wants. The same body asks the price and makes the booking."""
    kind: str = Field(max_length=40); by: Literal[BYS] = "hour"; minutes: int | None = Field(None, ge=15, le=720); at: list[int] = Field(min_length=1, max_length=62); people: int = Field(1, ge=1, le=500); shopping: bool = False
    lat: float | None = Field(None, ge=-90, le=90); lng: float | None = Field(None, ge=-180, le=180); pin: str = Field("", pattern=r"^(\d{6})?$"); code: str | None = Field(None, max_length=30); offer: int | None = Field(None, ge=1, le=MO.MOST)

def festival(db: Session) -> list[str]: r = db.get(M.KV, (NS, "rules")); return list((r.value or {}).get("festival") or []) if r else []

def bill(db: Session, u: M.User, s: S.ShopStore, b: Need, minutes: int, agreed: int | None = None, asked_at: int | None = None) -> dict:
    """Everything the customer pays the helper, line by line, for all the days together. agreed: the price of the work both said yes to. Nothing may be added later without a yes."""
    ks = kinds(db); k = ks.get(b.kind); h = mine(s); r = rates(k, h, b.kind) if k and k["on"] and b.kind in h["kinds"] else {}; n = len(b.at)
    if b.by not in r: raise HTTPException(404, "This helper has no price for that. Choose another way")
    if b.by == "week" and n > 7: raise HTTPException(422, "A week is at most 7 days")
    if b.by == "month" and n > 31: raise HTTPException(422, "A month is at most 31 days")
    work = MO.half_up(r["hour"] * minutes, 60) * n if b.by == "hour" else r[b.by] * b.people * n if b.by == "person" else r[b.by] if b.by in ("week", "month") else r[b.by] * n
    if agreed is not None: work = agreed
    now = asked_at or M.now_ms(); rules_ = [{**x, "until": None} for x in SP.rules(db) if MO._live(x, now)]; w = {**SP.where_of(s, u.id), "category": [s.kind, b.kind]}; km = B.km(b.lat, b.lng, s.lat, s.lng)
    if km is not None and km > reach(db, u, s): raise HTTPException(409, f"This helper comes up to {reach(db, u, s):g} km")
    own = B.gst_no(db, s); lines = [{"key": "work", "name": k["name"], "amount": work, "to": "helper", "tax": MO.tax_in(work, k["gstBps"]) if own and k["gstBps"] else 0}]
    def add(key: str, ats: list[int], gst: bool = True) -> None:
        """One line for all the days it counts on. Each day is asked with its own hour, so a rule for the night or a Sunday counts only then."""
        ls = [l for x in ats if (l := MO.line(rules_, key, w, x, now_gst(gst), base=work, metres=round((km or 0) * 1000))) and l["gross"]]
        if ls: lines.append({"key": key, "name": FEES[key][0], "amount": sum(l["gross"] for l in ls), "to": FEES[key][1], "tax": sum(l["tax"] for l in ls)})
    now_gst = lambda g: g and bool(own)      # noqa: E731  a helper without a GST number may take none
    day = lambda x: datetime.fromtimestamp(x / 1000, B.IST); a, z = rule(db, "homeNightFrom", s), rule(db, "homeNightTo", s); fest = set(festival(db))      # noqa: E731
    night = lambda t: any((m >= a or m < z) if a > z else a <= m < z for m in ((t.hour * 60 + t.minute + x) % 1440 for x in range(0, minutes, 15)))      # noqa: E731
    add("home_travel", b.at); add("home_night", [x for x in b.at if night(day(x))]); add("home_festival", [x for x in b.at if day(x).date().isoformat() in fest]); add("home_weekend", [x for x in b.at if day(x).weekday() > 4])
    if km is not None and h["km"] and km > h["km"]: add("home_far", b.at); add("home_back", b.at)
    add("home_soon", b.at[:1] if min(b.at) - now < rule(db, "homeSoonMin", s) * B.MIN else []); add("home_shopping", b.at if b.shopping else []); add("home_people", b.at if b.people > 1 else [])
    if l := MO.line(rules_, "home_fee", w, b.at[0], base=work) if wallet_open(db, s) else None:
        if l["gross"]: lines.append({"key": "home_fee", "name": FEES["home_fee"][0], "amount": l["gross"], "to": "loopvib", "tax": l["tax"]})
    off, used = 0, None
    if B.on(db, u, "shopOffers", s):
        os_ = [o for o in B.offers(db) if o["by"] == "store" and (o["scope"] or {}).get("store") == s.id]; used, off, _ = MO._offer(os_, work, 0, w, now, (b.code or "").strip().upper() or None)
        if b.code and not any((o.get("code") or "") == b.code.strip().upper() for o in os_): raise HTTPException(404, "This code isn't valid here")
    if off: lines.append({"key": "offer", "name": used["name"] if used.get("name") else "Offer", "amount": -off, "to": "helper", "tax": 0})
    total = sum(x["amount"] for x in lines); adv = MO.line(rules_, "home_advance", w, now, False, base=total); first = min(total, adv["gross"]) if adv else 0
    fee = lambda key: (l["gross"] if (l := MO.line(rules_, key, w, now, False, base=work)) else 0)      # noqa: E731
    if minutes and asked_at is None and not cash(db, u, total): raise HTTPException(409, "That is more than may be paid straight to a helper in one booking. Choose a shorter time or fewer days")
    return {"lines": lines, "total": total, "work": work, "first": first, "rest": total - first, "km": km, "cancelFee": min(fee("home_cancel"), total), "missedFee": min(fee("home_missed"), total), "offer": used["id"] if off else None}

@router.post("/home/helpers/{sid}/price")
def price(sid: str, b: Need, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = helper(db, u, sid); n = _length(db, s, b.by, b.minutes); return {"minutes": n, **bill(db, u, s, b, n)}


# ---------------------------------------------------------------- a booking
class Place(BaseModel): line: str = Field(min_length=5, max_length=300); pin: str = Field(pattern=r"^\d{6}$"); floor: str = Field("", max_length=40); landmark: str = Field("", max_length=120)
class Gate(BaseModel): society: str = Field(min_length=2, max_length=80); tower: str = Field("", max_length=40); guard: str = Field("", max_length=160)
class Wants(BaseModel):
    meals: list[Literal["breakfast", "lunch", "snacks", "dinner"]] = Field(default_factory=list, max_length=4); food: list[Literal["veg", "egg", "nonveg", "jain", "south", "north"]] = Field(default_factory=list, max_length=6); dishes: str = Field("", max_length=300); brings: Literal["me", "helper"] = "me"
    language: str = Field("", max_length=20); meet: str = Field("", max_length=160); wish: Literal["woman", "man"] | None = None
class Errand(BaseModel): items: list[str] = Field(min_length=1, max_length=40); shop: str = Field("", max_length=160); most: int = Field(ge=1, le=MO.MOST); swap: bool = False
class BookIn(Need): key: str = Field(pattern=r"^[\w-]{8,60}$"); total: int = Field(ge=0); place: Place; gate: Gate | None = None; wants: Wants = Field(default_factory=Wants); note: str = Field("", max_length=300); remind: bool = True; swap: bool = True; errand: Errand | None = None

from . import home_more as HX  # noqa: E402  needs the names above


def ready(db: Session, u: M.User, b: BookIn) -> dict | None:
    """Asked before every new booking. The same key again: the booking that was made."""
    from .adult import need_adult
    from .kvutil import kv_lock
    from .routes_meetings import check_words
    from .routes_trust import assert_not_restricted
    from .shop_cases import must_buy
    kv_lock(db, "shopbook_once", u.id, {})
    if old := db.scalar(select(BK).where(BK.user_id == u.id, BK.key == b.key)): out = view(db, old, u, False); db.commit(); return out
    assert_not_restricted(u); need_adult(u, "Home services are for people aged 18 or over"); must_buy(db, u)
    check_words(loose=tuple(x for x in (b.note, b.wants.dishes, b.wants.meet, b.place.line, b.gate.guard if b.gate else "", *(b.errand.items if b.errand else [])) if x)); return None

def make(db: Session, u: M.User, b: BookIn, s: S.ShopStore, n: int, pause: int, q: dict | None, state: str, more: dict) -> list[BK]:
    """One row for each day; the first one carries the bill."""
    gid = M.nid("hv"); now = M.now_ms(); sealed = encrypt(B.json.dumps({**b.place.model_dump(), "lat": b.lat, "lng": b.lng})); rows = []; buy = HX.errand(db, u, None if state == "search" else s, b.errand)
    for i, at in enumerate(b.at):
        d = {"home": {"kind": b.kind, "by": b.by, "minutes": n, "pause": pause, "group": gid, "n": i + 1, "of": len(b.at), "place": sealed, "pin": b.place.pin, "gate": b.gate.model_dump() if b.gate else None, "wants": b.wants.model_dump(exclude_defaults=True), "shopping": b.shopping, "swap": b.swap, "errand": buy if i == 0 else None,
                      "bill": q if i == 0 else None, "ask": b.model_dump(include={"kind", "by", "minutes", "people", "shopping", "lat", "lng", "pin", "code"}) if i == 0 else None, "offers": [{"by": "customer", "amount": b.offer, "at": now}] if b.offer and i == 0 else [], **more},
             "minutes": n, "price": None, "remind": b.remind}
        r = BK(store_id=s.id, user_id=u.id, key=b.key if i == 0 else f"{b.key}:{i}", what=kinds(db)[b.kind]["name"], from_at=at, until_at=at + (n + pause) * B.MIN, people=b.people, note=b.note.strip(), state=state, code=encrypt(f"{secrets.randbelow(10**6):06d}") if state != "search" else None, data=d); db.add(r); rows.append(r)
    db.flush(); return rows

@router.post("/home/helpers/{sid}/book")
def book(sid: str, b: BookIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from . import ring
    if old := ready(db, u, b): return old
    s = helper(db, u, sid); s = db.get(S.ShopStore, s.id, with_for_update=True, populate_existing=True); h = mine(s)
    b.at = sorted(set(b.at)); n = _length(db, s, b.by, b.minutes); most = rule(db, "homeDatesMost", s); now = M.now_ms()
    from .shop_plan_limits import take as in_plan
    if len(b.at) > 1 and not opened(db, u, s, "dates"): raise HTTPException(404, "One day at a time here")
    if len(b.at) > most: raise HTTPException(422, f"At most {most} days in one booking")
    if b.gate and not opened(db, u, s, "gate"): raise HTTPException(404, "The gate pass isn't open here")
    if b.offer and not (h["offers"] and kinds(db).get(b.kind, {}).get("mode") == "talk" and opened(db, u, s, "offers")): raise HTTPException(404, "This helper has a fixed price")
    if db.scalar(select(func.count()).select_from(BK).where(BK.user_id == u.id, BK.store_id == s.id, BK.state == "asked")) >= 5: raise HTTPException(409, "You have asked this helper already. Wait for the answer")
    q = bill(db, u, s, b, n); taken: set = set(); now_ = opened(db, u, s, "now") and b.at[0] - now <= rule(db, "homeNowMin", s) * B.MIN
    if q["total"] != b.total: raise HTTPException(409, {"code": "price_changed", "message": "The price is different now. Look at it again", "price": q})
    for at in b.at:
        if at <= now or not (at in free(db, s, n, _day(at)) or at in free(db, s, n, _day(at) - timedelta(days=1)) or (now_ and HX.fits(db, s, at, n))) or any(abs(at - t) < (n + h["pause"]) * B.MIN for t in taken): raise HTTPException(409, f"{K.when(at)} is taken now. Choose another time")
        taken.add(at)
    if h["mostDay"]:
        for d in {_day(x) for x in b.at}:
            a0 = [x for x in b.at if _day(x) == d]
            if len(a0) > 1 and len(a0) + _count(db, s, d) > h["mostDay"]: raise HTTPException(409, "That is more than this helper takes on one day")
    if q["offer"] and not _use_offer(db, q["offer"]): raise HTTPException(409, "This offer is used up")
    if not in_plan(db, s, "bookings", len(b.at)): raise HTTPException(409, "This helper can't take that many bookings now")
    rows = make(db, u, b, s, n, h["pause"], q, "asked", {}); days = f" and {len(rows) - 1} more" if len(rows) > 1 else ""; team = B.people_of(db, s, "orders")
    rung = ring.start(db, f"home-{rows[0].id}", team, "order", "HomeBooking", {"id": rows[0].id}, rule(db, "homeAnswerMin", s) * 60)      # shopRing: the whole screen when the phone allows it; off: the usual notice
    if rung < len(team): [tell(db, i, "New request", f"{rows[0].what}, {K.when(b.at[0])}{days}", "HomeBooking", rows[0].id) for i in team]
    audit(db, u.handle, "home.book", f"{rows[0].id} {len(rows)}"); db.commit(); return view(db, rows[0], u, False)

def _count(db: Session, s: S.ShopStore, d: date) -> int:
    a = int(datetime(d.year, d.month, d.day, tzinfo=B.IST).timestamp() * 1000); return db.scalar(select(func.count()).select_from(BK).where(BK.store_id == s.id, BK.state.in_(K.LIVE), BK.from_at >= a, BK.from_at < a + B.DAY)) or 0
def _use_offer(db: Session, oid: str, n: int = 1) -> bool:
    from sqlalchemy import update
    O = S.ShopOffer; ok = or_(O.most_uses.is_(None), O.used < O.most_uses) if n > 0 else O.used > 0
    return bool(db.execute(update(O).where(O.id == oid, ok).values(used=O.used + n)).rowcount)

def h_of(r: BK) -> dict: return (r.data or {}).get("home") or {}
def put(r: BK, **v) -> None: r.data = {**(r.data or {}), "home": {**h_of(r), **v}}
def grew(head: BK) -> None:
    """The bill became larger after somebody had said "paid": what was said counts for the old amount, so the rest is open again. What was said is kept."""
    h = h_of(head); had = {k: h[k]["rest"] for k in ("paid", "got", "no") if (h.get(k) or {}).get("rest")}
    if had: put(head, saidBefore=[*(h.get("saidBefore") or []), {"amount": h["bill"]["rest"], **had}], **{k: {x: v for x, v in h[k].items() if x != "rest"} for k in had})
def group(db: Session, r: BK, lock: bool = False) -> list[BK]:
    """All days of one booking, the first one first: it carries the bill."""
    if not h_of(r).get("group"): return [r]
    q = select(BK).where(BK.user_id == r.user_id, BK.data["home"]["group"].as_string() == h_of(r)["group"]).order_by(BK.from_at, BK.id)
    return sorted(db.scalars(q.with_for_update().execution_options(populate_existing=True) if lock else q), key=lambda x: h_of(x).get("n") or 0)
def chat_id(g: str) -> str: return f"cvh_{g}"[:40]

def view(db: Session, r: BK, u: M.User, store: bool) -> dict:
    h = h_of(r); v = K.view(db, r, u, store); g = group(db, r); head = h_of(g[0]); q = head.get("bill") or {}; s = db.get(S.ShopStore, r.store_id); live = r.state == "yes"; step = h.get("step"); now = M.now_ms(); of = head.get("offers") or []; last = of[-1] if of else None; me = "helper" if store else "customer"
    place = B.json.loads(decrypt(h["place"])) if h.get("place") and (not store or live) else None; until = r.from_at + (h.get("minutes") or 0) * B.MIN
    can = []
    if r.state == "asked":
        if store and now < r.from_at and (not last or last["by"] == "customer"): can.append("yes")
        if store and now < r.from_at: can.append("no")
        if not store and last and last["by"] == "helper": can.append("agree")
        if of and len(of) < rule(db, "homeOffersMost", s) and last["by"] != me or (store and not of and _talk(db, u, s, h)): can.append("offer")
    if live and store: can += ["way"] if not step else ["here"] if step == "way" else ["start"] if step == "here" and now >= r.from_at - rule(db, "homeCodeMin", s) * B.MIN else ["finish"] if step == "started" else []
    if live and store and not step and now >= r.from_at: can.append("missed")
    if live and store and step == "here" and now >= r.from_at: can.append("missed")
    if live and not store and step == "started": can.append("done")
    if live and not store and step in (None, "way") and now >= r.from_at + rule(db, "homeAbsentMin", s) * B.MIN: can.append("absent")
    m = h.get("more")
    if live and step == "started" and opened(db, u, s, "more"): can += ["more"] if not m or m.get("yes") is not None else (["moreYes", "moreNo"] if m["by"] != me else [])
    if not store and r.state in K.LIVE and not step and now < v["changeUntil"]: can.append("change")
    if r.state in K.LIVE and not step and (not store or live) and not (r.state == "yes" and now >= r.from_at): can.append("cancel")
    if h.get("shift"): can = [x for x in can if x != "way"] if h["shift"]["at"] > now else can
    pays = [k for k in ("first", "rest") if q.get(k)]; paid = head.get("paid") or {}; got = head.get("got") or {}
    if r.state in ("yes", "came"): can += [f"paid:{k}" for k in pays if not store and not paid.get(k)] + [f"got:{k}" for k in pays if store and not got.get(k)]
    if r.state == "came" and not store: can += ["stars", *(["tip"] if opened(db, u, s, "tips") and not head.get("tip") else [])]
    if r.state not in ("asked",): can.append("problem")
    can = HX.can(db, u, s, r, h, head, store, can)
    cid = chat_id(h["group"]) if h.get("group") else ""; c = db.get(M.Conv, cid) if cid else None
    owes = (q.get("cancelFee") if r.state == "cancelled" and h.get("late") else q.get("missedFee") if r.state == "missed" else 0) or 0
    return {**v, "until": until, "home": True, "kind": h.get("kind"), "by": h.get("by"), "step": step, "times": h.get("t") or {}, "bill": q or None, "price": q.get("total"), "place": place, "pin": h.get("pin"), "town": s.town, "gate": h.get("gate") if not store or live else None, "wants": h.get("wants") or {}, "shopping": h.get("shopping", False),
            "days": [{"id": x.id, "at": x.from_at, "state": x.state, "step": h_of(x).get("step")} for x in g], "offers": of, "can": can, "extra": m, "extras": h.get("extras") or [], "paid": paid, "got": got, "tip": head.get("tip"), "ticket": h.get("ticket"), "owes": owes, "chat": cid if c and u.id in (c.members or []) else None, "picture": s.logo, "side2": s.kind,
            "code": v["code"] if step == "started" else None, "moves": [], **HX.extra(db, u, r, h, head, store)}

def _talk(db: Session, u: M.User, s: S.ShopStore, h: dict) -> bool: return mine(s)["offers"] and kinds(db).get(h.get("kind"), {}).get("mode") == "talk" and opened(db, u, s, "offers")


def _rebill(db: Session, r: BK, s: S.ShopStore, work: int) -> dict:
    """Both agreed on another price for the work: the other lines are worked out again from it, once."""
    a = h_of(r)["ask"]; c = db.get(M.User, r.user_id); had = h_of(r)["bill"]; g = group(db, r); b = Need(**{**a, "at": [x.from_at for x in g]})
    q = bill(db, c, s, b, h_of(r)["minutes"], agreed=work, asked_at=r.at)
    if (q["offer"] or None) != (had.get("offer") or None):      # an offer needs a least amount: it may fall away, it never comes by itself
        if had.get("offer"): _use_offer(db, had["offer"], -1)
        if q["offer"] and not _use_offer(db, q["offer"]): raise HTTPException(409, "This offer is used up")
    return q

def _yes(db: Session, s: S.ShopStore, g: list[BK]) -> None:
    from .routes_groups import G
    now = M.now_ms()
    for x in g:
        if x.state == "asked": x.state, x.state_at = "yes", now
    cid = chat_id(h_of(g[0])["group"])
    if g[0].user_id and not db.get(M.Conv, cid):      # as the chat of a lift (lift_chat): these two, nobody owns it, it closes after the last visit
        ids = [g[0].user_id, s.owner_id]; db.add(M.Conv(id=cid, title=f"{g[0].what}, {s.name}"[:80], group=True, members=ids, created_by="loopvib", module="hush", visibility="private", state={**{i: {} for i in ids}, G: {"owner": "loopvib", "admins": [], "approval": True, "home": {"booking": g[0].id}}})); db.flush()
        _say(db, g[0], "Both said yes. Talk here about the visit. LoopVib never shows your phone number.")

def _say(db: Session, r: BK, text: str, end: bool = False) -> None:
    from .lift_chat import _fresh
    from .routes_chat import add_message
    from .routes_groups import G, save
    from .session_end import after_commit
    c = db.get(M.Conv, chat_id(h_of(r).get("group") or ""), with_for_update=True, populate_existing=True); by = db.get(M.User, r.user_id) if r.user_id else None
    if not c or not by: return
    add_message(db, c, by, "system", text); after_commit(db, _fresh, list(c.members), c.id)
    if end and not any(x.state in K.LIVE for x in group(db, r)): s = db.get(S.ShopStore, r.store_id); save(c, {**dict((c.state or {}).get(G) or {}), "endsAt": M.now_ms() + rule(db, "homeChatH", s) * B.HOUR})

def after(db: Session, r: BK, to: str, store: bool) -> None:
    """shop_book.move and the steps here: a day is over or off."""
    h = h_of(r); now = M.now_ms(); s = db.get(S.ShopStore, r.store_id)
    if to == "cancelled" and not store and h.get("was") == "yes" and (now > K._until(s, r) or h.get("step")) and not (h.get("step") == "way" and now > r.from_at): put(r, late=True)      # the helper was on the way already; not when the helper is the one who is late
    g = group(db, r)
    if to in ("no", "cancelled") and all(x.state in ("no", "cancelled") for x in g) and (o := (h_of(g[0]).get("bill") or {}).get("offer")): _use_offer(db, o, -1)
    if to in ("came", "missed", "cancelled", "no"):
        if h.get("group"): HX.hide(db, chat_id(h["group"]))
        _say(db, r, {"came": "The visit is finished. Thank you.", "missed": "Nobody was at home.", "cancelled": "This visit is called off.", "no": "The helper can't come."}[to], end=True)

def _fees(db: Session, r: BK, s: S.ShopStore) -> None:
    """LoopVib's own parts, from the helper's wallet, once for each booking and when its last day is done. A closed wallet is left alone."""
    g = group(db, r); head = g[0]; q = h_of(head).get("bill") or {}
    if any(x.state in K.LIVE for x in g) or not any(x.state == "came" for x in g): return
    done = sum(x.state == "came" for x in g); work = MO.half_up(q.get("work", 0) * done, len(g)) + sum(e["amount"] for x in g for e in h_of(x).get("extras") or []); w = {**SP.where_of(s, head.user_id or ""), "category": [s.kind, h_of(head).get("kind")]}
    own = sum(x["amount"] for x in q.get("lines", []) if x["to"] == "loopvib"), sum(x["tax"] for x in q.get("lines", []) if x["to"] == "loopvib"); l = MO.line(SP.rules(db), "home_share", w, M.now_ms(), base=work); ls = SP.wallet(db, s.owner_id, "store")
    if (ls and ls[-1]["kind"] == "leave") or not wallet_open(db, s): return
    if own[0]: SP.take(db, s.owner_id, "store", "fee", own[0], own[1], f"home:{head.id}:fee", f"{FEES['home_fee'][0]}, {head.what}", ref=head.id)
    if l and l["gross"]: SP.take(db, s.owner_id, "store", "fee", l["gross"], l["tax"], f"home:{head.id}:share", f"{FEES['home_share'][0]}, {head.what}", ref=head.id)


class StepIn(BaseModel):
    code: str = Field("", max_length=12); amount: int | None = Field(None, ge=1, le=MO.MOST); note: str = Field("", max_length=500); minutes: int | None = Field(None, ge=15, le=480); which: Literal["first", "rest"] | None = None; at: int | None = None; stars: int | None = Field(None, ge=1, le=5); all: bool = False
    lat: float | None = Field(None, ge=-90, le=90); lng: float | None = Field(None, ge=-180, le=180); what: Literal["travel", "parking", "goods", "other"] | None = None; photos: list[str] = Field(default_factory=list, max_length=3); n: int | None = None; emergency: bool = False; how: Literal["cash", "upi", "other"] | None = None
STEPS = ("yes", "no", "offer", "agree", "way", "here", "start", "finish", "done", "absent", "missed", "more", "moreYes", "moreNo", "change", "cancel", "paid", "got", "tip", "stars", "problem", *HX.STEPS)
SAYS = {"way": ("{s} is on the way", "The helper is on the way."), "here": ("{s} is at your door", "The helper is here."), "start": ("{s} has started", "The work has started.")}

def _ours(db: Session, u: M.User, bid: str, lock: bool = False) -> tuple[BK, bool]:
    r, store = K._mine(db, u, bid, lock=lock)
    if not h_of(r) or (store and r.state == "search" and not any(w["store"] == r.store_id for w in HX._was(r))): raise HTTPException(404, "Booking not found")
    return r, store

@router.get("/home/bookings/{bid}")
def one(bid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): r, store = _ours(db, u, bid); return view(db, r, u, store)

@router.post("/home/bookings/{bid}/{step}")
def move(bid: str, step: Literal[STEPS], b: StepIn | None = None, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    """Running bookings go on when the switch is off. What may be done now is in `can`, and asked again here."""
    from . import ring
    from .routes_meetings import check_words
    b = b or StepIn(); r, store = _ours(db, u, bid, lock=True); s = db.get(S.ShopStore, r.store_id); now = M.now_ms(); name = f"{step}:{b.which or 'rest'}" if step in ("paid", "got", "paidNo", "gotNo") else step; note = b.note.strip()
    if step == "way" and h_of(r).get("step") == "way" or step in ("finish", "done") and r.state == "came" or step == "yes" and r.state == "yes": return view(db, r, u, store)      # pressed twice
    if name not in view(db, r, u, store)["can"]: raise HTTPException(409, "This isn't possible for this booking now")
    if note: check_words(loose=(note,))
    other = lambda title, body="": [tell(db, i, title, body or f"{r.what}, {K.when(r.from_at)}", "HomeBooking", r.id) for i in ([r.user_id] if store else B.people_of(db, s, "orders"))]      # noqa: E731
    g = group(db, r, lock=True); head = g[0]; far = {"far": False, "metres": 0}
    if step in ("yes", "no"): ring.stop(db, f"home-{head.id}")
    if step in HX.STEPS: HX.do(db, u, r, g, s, step, b, store, other)
    elif step == "yes":
        if of := h_of(head).get("offers"): put(head, bill=_rebill(db, head, s, of[-1]["amount"]))
        _yes(db, s, g); other(f"{s.name} said yes", f"{r.what}, {K.when(g[0].from_at)}. ₹{PA.rupees(h_of(head)['bill']['total'])}")
    elif step == "agree":
        put(head, bill=_rebill(db, head, s, h_of(head)["offers"][-1]["amount"])); _yes(db, s, g); other("Your price was accepted")
    elif step == "offer":
        if not b.amount: raise HTTPException(422, "Write a price")
        put(head, offers=[*(h_of(head).get("offers") or []), {"by": "helper" if store else "customer", "amount": b.amount, "at": now, **({"note": note} if note else {})}]); other("A new price was offered", f"₹{PA.rupees(b.amount)} for {r.what}")
    elif step in ("no", "cancel", "missed"):
        if store and step != "missed" and len(note) < 3: raise HTTPException(400, "Write why. The customer sees it")
        to = {"cancel": "cancelled"}.get(step, step); gone = [x for x in (g if step == "no" or b.all else [r]) if x.state in K.LIVE and h_of(x).get("step") != "started"]
        if store and step == "cancel": HX.noted(db, s, r, note, b.emergency)
        if store and step != "missed" and HX.fall(db, gone, g, s, note):
            other(f"{s.name} can't come", f"We look for another helper. {note}"); audit(db, u.handle, f"home.{step}", r.id); db.commit(); return view(db, r, u, store)
        ring.stop(db, f"home-{head.id}")
        for x in (g if step == "no" or b.all else [r]):
            if x.state not in K.LIVE or h_of(x).get("step") == "started" or (x is not r and x.from_at <= now): continue
            put(x, was=x.state, off="helper" if store else "customer"); x.state, x.state_at, x.why, x.code = to, now, note or None, None; after(db, x, to, store)
        if not store and step == "cancel": db.flush(); HX.noted_customer(db, s, r)
        other({"no": f"{s.name} can't come", "cancelled": f"{s.name} called off the visit" if store else "A visit was called off", "missed": f"{s.name} noted that nobody was at home"}[to], note)
        if to == "missed" or to == "cancelled": _fees(db, r, s)
    elif step in ("way", "here", "start"):
        if step == "here": put(r, arrive=(far := HX.arrived(db, s, r, b))); HX.hide(db, chat_id(h_of(r)["group"]))
        if step == "way": put(r, about=HX.about(db, s, r, b))
        put(r, step={"start": "started"}.get(step, step), t={**(h_of(r).get("t") or {}), {"start": "started"}.get(step, step): now}); other(SAYS[step][0].format(s=s.name), f"Their phone shows about {far['metres']} m from your door. Look before you open." if step == "here" and far["far"] else ""); _say(db, r, SAYS[step][1])
    elif step in ("finish", "done"):
        if step == "finish":
            tries = int((r.data or {}).get("tries") or 0)
            if tries >= K.TRIES: raise HTTPException(429, "Too many wrong codes. The customer can press “It is finished”")
            if not secrets.compare_digest(re.sub(r"\D", "", b.code).encode(), (decrypt(r.code) if r.code else "-").encode()): r.data = {**(r.data or {}), "tries": tries + 1}; db.commit(); raise HTTPException(400, "This code is not right")
        put(r, step="ended", t={**(h_of(r).get("t") or {}), "ended": now}); r.state, r.state_at, r.code = "came", now, None; after(db, r, "came", store); _fees(db, r, s); other("The visit is finished")
    elif step == "absent":
        put(r, was="yes", absent=True); r.state, r.state_at, r.why, r.code = "cancelled", now, "The helper didn't come", None; after(db, r, "cancelled", True); _fees(db, r, s); other("The customer says nobody came")
    elif step == "more":
        if not b.minutes or b.minutes % 15: raise HTTPException(422, "Choose how long, in quarters of an hour")
        end = r.until_at; add = b.minutes * B.MIN
        if db.scalar(select(BK.id).where(BK.store_id == s.id, BK.id != r.id, BK.state.in_(K.LIVE), BK.from_at >= r.from_at, BK.from_at < end + add).limit(1)): raise HTTPException(409, "The helper has another visit then")
        k = kinds(db)[h_of(r)["kind"]]; rt = rates(k, mine(s), h_of(r)["kind"]); hour = rt.get("extra") or rt.get("hour")
        if not hour: raise HTTPException(409, "This helper has no price for more time. Ask in the chat")
        put(r, more={"by": "helper" if store else "customer", "minutes": b.minutes, "amount": MO.half_up(hour * b.minutes, 60), "at": now}); other("More time?", f"{b.minutes} minutes, ₹{PA.rupees(h_of(r)['more']['amount'])}")
    elif step in ("moreYes", "moreNo"):
        m = {**h_of(r)["more"], "yes": step == "moreYes"}; put(r, more=m)
        if m["yes"]:
            put(r, extras=[*(h_of(r).get("extras") or []), {"minutes": m["minutes"], "amount": m["amount"], "at": now}], minutes=h_of(r)["minutes"] + m["minutes"]); r.until_at += m["minutes"] * B.MIN
            grew(head); q = h_of(head)["bill"]; put(head, bill={**q, "lines": [*q["lines"], {"key": "more", "name": f"More time, {m['minutes']} minutes", "amount": m["amount"], "to": "helper", "tax": 0}], "total": q["total"] + m["amount"], "rest": q["rest"] + m["amount"]})
        other("Yes to more time" if m["yes"] else "No to more time")
    elif step == "change":
        if not b.at: raise HTTPException(400, "Choose a time")
        helper(db, u, s.id, new=False); n = h_of(r)["minutes"]
        if b.at <= now or not HX.fits(db, s, b.at, n, r.id): raise HTTPException(409, "This time is taken now. Choose another one")
        had = h_of(head)["bill"]; talked = h_of(head).get("offers") and r.state == "yes"; nd = Need(**{**h_of(head)["ask"], "at": sorted(b.at if x is r else x.from_at for x in g)}); q = bill(db, u, s, nd, n, agreed=had["work"] if talked else None, asked_at=r.at) if all(not h_of(x).get("extras") and not h_of(x).get("costs") for x in g) else had
        if q["total"] != had["total"] and b.amount != q["total"]: raise HTTPException(409, {"code": "price_changed", "message": f"At this time it is ₹{PA.rupees(q['total'])} instead of ₹{PA.rupees(had['total'])}", "price": q})
        if r.state == "yes": put(r, shift={"at": b.at, "from": r.from_at, "bill": q, "asked": now}); other("The customer asks for a new time", f"{r.what}: {K.when(b.at)} instead of {K.when(r.from_at)}")      # the old time counts until the helper says yes
        else: HX.move_time(db, r, s, b.at, q, head); other("A visit has a new time")
    elif step in ("paid", "got"):
        w = b.which or "rest"; put(head, **{step: {**(h_of(head).get(step) or {}), w: now}}, how={**(h_of(head).get("how") or {}), **({w: b.how} if b.how else {})}); n = h_of(head)["bill"][w]; other(f"You were told: ₹{PA.rupees(n)} was paid" if step == "paid" else f"{s.name} got ₹{PA.rupees(n)}")
    elif step == "tip":
        if not b.amount: raise HTTPException(422, "Write an amount")
        put(head, tip=b.amount); other("A thank-you", f"They said they gave ₹{PA.rupees(b.amount)}")
    elif step == "stars":
        from .routes_reviews import upsert
        if not b.stars: raise HTTPException(422, "Choose 1 to 5 stars")
        upsert(db, u, "home", s.id, b.stars, note, verified_purchase=True)
    elif step == "problem":
        if len(note) < 5: raise HTTPException(422, "Write what happened")
        HX.ticket(db, r, u.id, note)
    audit(db, u.handle, f"home.{step}", r.id); db.commit(); return view(db, r, u, store)


@router.get("/home/bookings/{bid}/pass")
def gate_pass(bid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What the guard sees: who, what, when and a code both phones show. It is the resident's word to the guard; LoopVib opens no gate."""
    r, store = _ours(db, u, bid); h = h_of(r); s = db.get(S.ShopStore, r.store_id)
    if not h.get("gate") or r.state != "yes": raise HTTPException(404, "There is no pass for this visit")
    import hashlib
    code = int(hashlib.sha256(f"{r.id}:{h['group']}:{decrypt(r.code) if r.code else ''}".encode()).hexdigest(), 16) % 10**6      # not the finish code, and it says nothing about it
    return {"helper": s.name, "picture": s.logo, "what": r.what, "from": r.from_at - 30 * B.MIN, "until": r.from_at + h["minutes"] * B.MIN, "society": h["gate"]["society"], "tower": h["gate"]["tower"], "guard": h["gate"]["guard"], "code": f"{code:06d}"}

@router.get("/home/bookings/{bid}/receipt")
def receipt(bid: str, format: Literal["json", "pdf"] = "json", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r, _store = _ours(db, u, bid); g = group(db, r); h = h_of(g[0]); q = h.get("bill") or {}; s = db.get(S.ShopStore, r.store_id)
    if not any(x.state == "came" for x in g): raise HTTPException(404, "There is no receipt yet")
    out = {"number": g[0].id, "at": max(x.state_at for x in g if x.state == "came"), "helper": s.name, "gst": B.gst_no(db, s), "what": r.what, "days": [x.from_at for x in g if x.state == "came"], "of": len(g), "lines": q.get("lines", []), "total": q.get("total", 0), "paid": {"customer": h.get("paid") or {}, "helper": h.get("got") or {}}, "tip": h.get("tip"),
           "note": "The customer pays the helper directly. Paid means what the two of them wrote down here. This is not a tax invoice."}
    if format == "json": return out
    from .invoice_pdf import render_table
    said = lambda k: "Yes" if out["paid"]["helper"].get(k) else "The customer says so" if out["paid"]["customer"].get(k) else "Not yet"      # noqa: E731
    rows = [[x["name"], {"loopvib": "To LoopVib", "store": "For the shop"}.get(x["to"], "To the helper"), PA.rupees(x["amount"])] for x in out["lines"]] + ([["Thank-you", "To the helper", PA.rupees(out["tip"])]] if out["tip"] else [])
    return Response(render_table({"title": f"{r.what}: {s.name}", "header": ["What", "", "Amount (₹)"], "rows": rows, "total": ["Total, without a thank-you", "", PA.rupees(out["total"])], "above": [f"Booking {out['number']}", *(K.when(x) for x in out["days"])], "below": [*(f"{n}: {said(k)}" for k, n in (("first", "Paid before"), ("rest", "Paid after")) if q.get(k)), out["note"]]}),
                    media_type="application/pdf", headers={"Content-Disposition": 'attachment; filename="home-services.pdf"', "Cache-Control": "private, no-store"})


# ---------------------------------------------------------------- RAJI: finds and opens the page. It never books, pays or says yes
WORDS = {"home_cook": ("cook", "chef", "samayal", "rasoiya", "रसोइया", "சமையல்"), "home_guide": ("tour guide", "guide for", "city walk", "गाइड", "வழிகாட்டி"), "home_help": ("maid", "cleaner", "cleaning", "home helper", "house help", "housekeeper", "bai chahiye", "velaikari", "कामवाली", "வேலைக்காரி", "dishes", "ironing")}
def raji(db: Session, u: M.User, t: str) -> dict | None:
    from .shop_help import has, row, when
    side = next((k for k, w in WORDS.items() if has(t, *w)), None)
    if not side or not _may(db, u, PART[side]): return None
    r = db.scalar(select(BK).join(S.ShopStore, S.ShopStore.id == BK.store_id).where(BK.user_id == u.id, BK.state.in_(K.LIVE), BK.from_at > M.now_ms() - 12 * B.HOUR, S.ShopStore.kind == side).order_by(BK.from_at).limit(1))
    if r and not has(t, "new", "book", "find", "need", "want", "chahiye", "venum", "चाहिए", "வேணும்"): return {"say": f"{r.what}: {when(r.from_at)}. " + ("The helper said yes." if r.state == "yes" else "The helper has not answered yet."), "rows": [row("Open the visit", r.what, "HomeBooking", id=r.id)]}
    say = {"home_help": "I can show you helpers near you.", "home_cook": "I can show you cooks who come to your home.", "home_guide": "I can show you guides near you."}[side]
    ks = [(i, k) for i, k in kinds(db).items() if k["on"] and k["side"] == side]; best = [x for x in ks if any(w in t for w in x[1]["name"].lower().split() if len(w) > 4)] or ks
    return {"say": say + " You choose, look at the price and press Book yourself.", "rows": [row(k["name"], "", "HomeServices", kind=i) for i, k in best[:4]]}

from . import home_desks  # noqa: E402,F401  the admin's desks
