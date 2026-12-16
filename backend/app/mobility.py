"""Stays, tours, parking and vehicles: listings of checked businesses and one request for all four (owner 17 Dec 2026, module 41). All OFF. Extends travel, shop_vehicles and the business pages.

  travelListings   a checked business lists a stay, a tour or a parking place; people see it only after staff accepted it
  travelRequests   ask for it, or for a vehicle (shopVehicles), from one time until another. Never more than there is: the item's row is locked while the business says yes
  rentalRecord     vehicles only: papers with end days (an ended paper = not offered), the agreement, handing over and return with photos, damage with the other side's answer, the deposit as a note

  GET/POST /org/listings · PATCH/DELETE /org/listings/{id}                          the business's own
  GET  /travel/listings?kind&lat&lng&km&maxPrice&offers · GET /travel/listings/{kind}/{id}?from&until    kind vehicle too: how many are left and the price
  POST /travel/requests {key, kind, item, from, until, many, people, note, agree}   the same key again gives the same request
  GET  /travel/requests?side=mine|shop&past&skip · GET /travel/requests/{id}
  POST /travel/requests/{id}/yes|no|cancel|out|done|missed {why?, code?}
  POST /travel/requests/{id}/record/hand · /record/answer · /record/deposit · /record/deposit/answer     the vehicle's record
  GET  /admin/travel/listings · PUT /admin/travel/listings/{id} · GET /admin/travel/requests · GET/PUT /admin/travel/rental-rules
asked → yes · no (business) · cancelled (person) | yes → out (the person's code) · missed (after the start) · cancelled (either) | out → done
LoopVib takes no booking money and sells nothing: the person pays the business. Switched OFF: no new listings and requests; those already agreed go on to their end."""
import datetime as dt
import math, re, secrets
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session, column_property
from . import models as M, models_ads as A, shop_vehicles as SV
from .config_resolver import BASE
from .crypto_store import decrypt, encrypt
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .loopvib_business import MASTER, PARTS as BUSINESS
from .models_mobility import HOLDS, KINDS, OVER, UNITS, TravelListing as L, TravelRequest as Q
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user
from .shop_base import tell

LIST, ASK, RECORD = "travelListings", "travelRequests", "rentalRecord"
for _k, _n in ((LIST, [MASTER, "businessPage"]), (ASK, [MASTER, "businessPage"]), (RECORD, [MASTER, "shopVehicles", ASK])): BASE["features"].setdefault(_k, False); META[_k] = ("business", "vibeloop7", "normal", _n)
BUSINESS["listings"] = ("Stays, tours and parking", "List rooms, tours or parking people can ask for", LIST, "TravelListings"); BUSINESS["travelRequests"] = ("Travel requests", "Who wants a room, a tour, parking or a vehicle, and your answer", ASK, "TravelRequests")
router = APIRouter(tags=["travel"]); READ, WRITE = perm("config"), perm("config"); STAFF = perm("support")
IST = dt.timezone(dt.timedelta(hours=5, minutes=30)); HOUR, DAY = 3_600_000, 86_400_000
MOST, OPEN, TRIES, AHEAD = 100, 5, 5, 365      # listings of one business; open requests of one person at one business; wrong codes; days ahead
ROUTE = "TravelRequests"
PAPERS = {"rc": "Registration (RC)", "insurance": "Insurance", "permit": "Permit to rent out", "puc": "Pollution paper"}
Text = Annotated[str, StringConstraints(strip_whitespace=True)]
L.owner_id = column_property(select(A.Advertiser.owner_id).where(A.Advertiser.id == L.org_id).correlate_except(A.Advertiser).scalar_subquery(), deferred=True)      # whose it is (staff_security)
MOVES = {"asked": {"yes": ("shop",), "no": ("shop",), "cancelled": ("mine",)}, "yes": {"out": ("shop",), "missed": ("shop",), "cancelled": ("shop", "mine")}, "out": {"done": ("shop",)}}


def on(db: Session, u: M.User | None, key: str) -> bool:
    from .realtime import feature
    return feature(db, u, key) is True

def _need(db: Session, u: M.User, key: str):
    from .adult import is_known_adult
    if not on(db, u, key): raise HTTPException(404, "Not available")
    if not is_known_adult(u): raise HTTPException(403, "This is for people over 18")

def _day(ms: int) -> str: return dt.datetime.fromtimestamp(ms / 1000, IST).strftime("%Y-%m-%d")
def _noon(day: str) -> int: return int(dt.datetime.fromisoformat(day + "T12:00:00+05:30").timestamp() * 1000)
def when(ms: int) -> str: t = dt.datetime.fromtimestamp(ms / 1000, IST); return f"{t.day} {t:%b}, {t:%I:%M %p}".replace(", 0", ", ")

def _org(db: Session, u: M.User, manage: bool = True) -> A.Advertiser:
    from .business_more import _mine
    return _mine(db, u, manage)

def _shop(db: Session, u: M.User, key: str) -> A.Advertiser:
    _need(db, u, key); adv = _org(db, u)
    if not SV.checked(db, adv): raise HTTPException(403, "Your business must be checked by our staff first")
    return adv

def _clean(*words: str) -> None:
    from .routes_meetings import check_words
    if any(words): check_words(loose=tuple(w for w in words if w))


# ---------------------------------------------------------------- the business's listings
Dates = list[dt.date]
class ListingIn(BaseModel):
    kind: Literal[KINDS]; name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=80)]; about: Text = Field("", max_length=1000); unit: Literal["night", "person", "hour", "day"]; pricePaise: int = Field(ge=100, le=100_000_000)  # type: ignore[valid-type]
    many: int = Field(1, ge=1, le=5000); guests: int = Field(1, ge=1, le=50); days: int = Field(1, ge=1, le=60); starts: Dates = Field(default_factory=list, max_length=120); closed: Dates = Field(default_factory=list, max_length=120)
    includes: list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]] = Field(default_factory=list, max_length=20); pictures: list[str] = Field(default_factory=list, max_length=8)
    licence: Annotated[str, StringConstraints(strip_whitespace=True, min_length=4, max_length=60)]; terms: Text = Field("", max_length=1500); cancelHours: int = Field(24, ge=0, le=720)
    offerPct: int | None = Field(None, ge=1, le=90); offerUntil: dt.date | None = None
    area: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)]; lat: float = Field(ge=6, le=38); lng: float = Field(ge=68, le=98); paused: bool = False
class ListingEdit(BaseModel):
    """The whole form again: a half one could leave a price without its unit."""
    listing: ListingIn; seen: int      # `at` of the row the business had open

COL = {"name": "name", "about": "about", "unit": "unit", "pricePaise": "price_paise", "many": "many", "guests": "guests", "days": "days", "starts": "starts", "closed": "closed", "includes": "includes", "pictures": "pictures", "licence": "licence", "terms": "terms",
       "cancelHours": "cancel_hours", "offerPct": "offer_pct", "offerUntil": "offer_until", "area": "area", "lat": "lat", "lng": "lng", "paused": "paused"}
CHECKED = ("name", "about", "unit", "guests", "days", "includes", "pictures", "licence", "terms", "area", "lat", "lng")      # changed: staff look again. Price, offer, how many and the days: not

def offer_of(v: L) -> int: return v.offer_pct if v.offer_pct and v.offer_until and v.offer_until >= _day(M.now_ms()) else 0
def public(v: L) -> dict:
    return {"id": v.id, "kind": v.kind, "name": v.name, "about": v.about, "unit": v.unit, "pricePaise": v.price_paise, "many": v.many, "guests": v.guests, "days": v.days, "starts": [d for d in v.starts or [] if d >= _day(M.now_ms())], "closed": v.closed or [], "includes": v.includes or [],
            "pictures": v.pictures or [], "terms": v.terms, "cancelHours": v.cancel_hours, "offerPct": offer_of(v) or None, "offerUntil": v.offer_until if offer_of(v) else None, "area": v.area, "lat": v.lat, "lng": v.lng}
def own(v: L) -> dict: return {**public(v), "offerPct": v.offer_pct, "offerUntil": v.offer_until, "licence": v.licence, "paused": v.paused, "state": v.state, "reason": v.reason, "at": v.at}

def _fields(db: Session, b: ListingIn, u: M.User, had: L | None) -> dict:
    from .business_page import _picture
    f = b.model_dump(exclude={"kind"})
    if b.unit not in UNITS[b.kind]: raise HTTPException(422, {"stay": "A stay has a price for a night", "tour": "A tour has a price for a person", "parking": "Parking has a price for an hour or a day"}[b.kind])
    if b.kind == "tour" and not b.starts: raise HTTPException(422, "Add at least one day the tour starts")
    if (b.offerPct is None) != (b.offerUntil is None): raise HTTPException(422, "An offer needs the percent and its last day")
    _clean(b.name, b.about, b.terms, b.area, *b.includes)
    for k in ("starts", "closed"): f[k] = sorted({d.isoformat() for d in f[k]})
    f["offerUntil"] = b.offerUntil.isoformat() if b.offerUntil else None; f["lat"], f["lng"] = round(b.lat, 5), round(b.lng, 5); old = (had.pictures or []) if had else []
    f["pictures"] = [x if x in old else _picture(db, x, None, u) for x in dict.fromkeys(b.pictures)]
    return f

@router.get("/org/listings")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    adv = _shop(db, u, LIST); return {"most": MOST, "items": [own(v) for v in db.scalars(select(L).where(L.org_id == adv.id).order_by(L.at.desc(), L.id))]}

@router.post("/org/listings")
def add(b: ListingIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    adv = _shop(db, u, LIST)
    from .routes_org import lock
    lock(db, adv.id)
    if (db.scalar(select(func.count()).select_from(L).where(L.org_id == adv.id)) or 0) >= MOST: raise HTTPException(409, f"A business can list up to {MOST}")
    v = L(org_id=adv.id, kind=b.kind, **{COL[k]: x for k, x in _fields(db, b, u, None).items()}); db.add(v); db.commit(); return own(v)

def _own(db: Session, lid: str, adv: A.Advertiser) -> L:
    v = db.scalar(select(L).where(L.id == lid, L.org_id == adv.id).with_for_update())
    if not v: raise HTTPException(404, "Not found")
    return v

@router.patch("/org/listings/{lid}")
def edit(lid: str, b: ListingEdit, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    v = _own(db, lid, _shop(db, u, LIST))
    if v.at != b.seen: raise HTTPException(409, "Somebody changed it meanwhile. Open it again")
    if v.kind != b.listing.kind: raise HTTPException(422, "Make a new one for another kind")
    f = _fields(db, b.listing, u, v); changed = {k for k, x in f.items() if getattr(v, COL[k]) != x}
    for k in changed: setattr(v, COL[k], f[k])
    if changed & set(CHECKED) or (changed and v.state == "refused"): v.state, v.reason, v.decided_at = "new", "", None
    if changed: v.at = max(M.now_ms(), v.at + 1)
    db.commit(); return own(v)

@router.delete("/org/listings/{lid}")
def drop(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Open also while the switch is off: taking one's own listing away always works."""
    v = _own(db, lid, _org(db, u))
    if held(db, v.id): raise HTTPException(409, "Somebody has a place here. Hide it, and remove it when they have left")
    _close_asked(db, v.id, "This is no longer offered"); db.delete(v); db.commit(); return {"ok": True}

def held(db: Session, item: str) -> bool: return db.scalar(select(Q.id).where(Q.item_id == item, Q.state.in_(HOLDS)).limit(1)) is not None
def _close_asked(db: Session, item: str, why: str):
    for r in db.scalars(select(Q).where(Q.item_id == item, Q.state == "asked").with_for_update()): _to(r, "no", "shop", why); tell(db, r.user_id, f"{r.what} isn't possible", why, ROUTE, r.id)


# ---------------------------------------------------------------- an item: a listing or a vehicle
class Item:
    """What a request asks for, the same four questions for a listing and a vehicle: may it be shown, how many are left, what does it cost, whose is it."""
    def __init__(self, db: Session, kind: str, iid: str, lock: bool = False):
        self.db, self.kind = db, kind; T = SV.ShopVehicle if kind == "vehicle" else L; q = select(T).where(T.id == iid)
        self.row = db.scalar(q.with_for_update().execution_options(populate_existing=True) if lock else q)
        if self.row is not None and kind != "vehicle" and self.row.kind != kind: self.row = None
        self.many = 1 if kind == "vehicle" or self.row is None else self.row.many

    def open(self, u: M.User) -> bool:
        v = self.row
        if v is None or v.state != "ok" or v.paused or not on(self.db, u, SV.NAME if self.kind == "vehicle" else LIST): return False
        if self.kind == "vehicle" and on(self.db, None, RECORD) and lacking(self.db, v): return False
        from .business_page import visible
        adv = self.db.get(A.Advertiser, v.org_id); return SV.checked(self.db, adv) and visible(self.db, adv, u) is not None

    def span(self, a: int, b: int) -> tuple[int, int]:
        """Nights and tours go from noon to noon in India, whatever the phone's clock."""
        if self.kind == "tour": s = _noon(_day(a)); return s, s + self.row.days * DAY
        if self.kind == "stay": return _noon(_day(a)), _noon(_day(b))
        return a, b

    def days(self, a: int, b: int) -> list[str]:
        one = dt.date.fromisoformat(_day(a)); last = dt.date.fromisoformat(_day(b - 1 if self.kind in ("parking", "vehicle") else b - DAY)); return [(one + dt.timedelta(days=i)).isoformat() for i in range((last - one).days + 1)]

    def wrong(self, a: int, b: int, many: int, people: int) -> str | None:
        v, now = self.row, M.now_ms()
        if b <= a: return "The end must be after the start"
        if (_day(a) < _day(now)) if self.kind in ("stay", "tour") else a < now: return "Choose a time that is still to come"
        if a > now + AHEAD * DAY or b - a > 90 * DAY: return "Choose a time within a year, for at most 90 days"
        if self.kind == "vehicle": return "One vehicle at a time" if many != 1 else "More people than seats" if people > v.seats else None
        if self.kind == "tour" and _day(a) not in (v.starts or []): return "The tour doesn't start on this day"
        if set(self.days(a, b)) & set(v.closed or []): return "Closed on one of these days"
        if self.kind == "stay" and people > v.guests * many: return f"At most {v.guests} people in one room"
        return None

    def left(self, a: int, b: int, but: str = "") -> int:
        """The fullest moment counts. Only what the business said yes to takes a place; a vehicle that isn't back yet is still taken."""
        now = M.now_ms(); rows = [(x, max(y, now + 1) if s == "out" and self.kind == "vehicle" else y, n) for x, y, n, s in self.db.execute(select(Q.from_at, Q.until_at, Q.many, Q.state).where(Q.item_id == self.row.id, Q.state.in_(HOLDS), Q.id != but, Q.from_at < b, or_(Q.until_at > a, Q.state == "out")))]
        rows = [r for r in rows if r[1] > a]
        return max(0, self.many - max(sum(n for x, y, n in rows if x <= t < y) for t in [a, *(x for x, _, _ in rows if a < x < b)]))

    def price(self, a: int, b: int, many: int, people: int) -> int:
        v = self.row; hours = math.ceil((b - a) / HOUR); days = math.ceil((b - a) / DAY)
        if self.kind == "vehicle": return min(days * v.day_paise, hours * v.hour_paise) if v.hour_paise else days * v.day_paise
        n = {"night": days * many, "person": many, "hour": hours * many, "day": days * many}[v.unit]; full = n * v.price_paise
        return full - full * offer_of(v) // 100

    def json(self) -> dict: return {**SV.public(self.row), "kind": "vehicle", "terms": self.row.terms} if self.kind == "vehicle" else public(self.row)

Kind = Literal["stay", "tour", "parking", "vehicle"]

@router.get("/travel/listings")
def near(kind: Literal["", "stay", "tour", "parking"] = "", lat: float = Query(ge=-90, le=90), lng: float = Query(ge=-180, le=180), km: float = Query(25, gt=0, le=100), maxPrice: int | None = Query(None, ge=100), offers: bool = False, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, LIST)
    from .business_page import visible
    from .travel import km as far
    a, b = km / 111.0, km / (111.0 * max(0.1, math.cos(math.radians(lat)))); q = select(L).where(L.state == "ok", L.paused.is_(False), L.lat.between(lat - a, lat + a), L.lng.between(lng - b, lng + b))
    if kind: q = q.where(L.kind == kind)
    if maxPrice: q = q.where(L.price_paise <= maxPrice)
    if offers: q = q.where(L.offer_pct.is_not(None), L.offer_until >= _day(M.now_ms()))
    rows = sorted(((far(lat, lng, v.lat, v.lng), v) for v in db.scalars(q.order_by(func.abs(L.lat - lat) + func.abs(L.lng - lng), L.id).limit(400))), key=lambda x: (x[0], x[1].id)); shops: dict = {}; out = []
    for d, v in rows:
        if d > km: continue
        if v.org_id not in shops: adv = db.get(A.Advertiser, v.org_id); shops[v.org_id] = adv if SV.checked(db, adv) and visible(db, adv, u) is not None else None
        if (adv := shops[v.org_id]) is None: continue
        out.append({**public(v), "km": round(d, 1), "shop": {"id": adv.id, "name": adv.business_name}})
        if len(out) == 60: break
    return {"items": out, "canAsk": on(db, u, ASK), "note": "The business sets the price and you pay there. LoopVib takes no booking money."}

@router.get("/travel/listings/{kind}/{iid}")
def one_item(kind: Kind, iid: str, start: int | None = Query(None, alias="from"), until: int | None = None, many: int = Query(1, ge=1, le=100), people: int = Query(1, ge=1, le=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The page of one, and for a time: how many are left and what it costs. "Left" is never a promise: the business still says yes."""
    _need(db, u, SV.NAME if kind == "vehicle" else LIST); it = Item(db, kind, iid)
    if not it.open(u): raise HTTPException(404, "This isn't offered now")
    adv = db.get(A.Advertiser, it.row.org_id); out = {"item": it.json(), "shop": {"id": adv.id, "name": adv.business_name}, "mine": adv.owner_id == u.id, "canAsk": on(db, u, ASK), "time": None}
    if start and until is not None:
        a, b = it.span(start, until); bad = it.wrong(a, b, many, people); n = 0 if bad else it.left(a, b); out["time"] = {"from": a, "until": b, "left": n, "bad": bad or (None if n >= many else "Not enough free at this time"), "totalPaise": None if bad else it.price(a, b, many, people), "depositPaise": it.row.deposit_paise if kind == "vehicle" else 0}
    return out


# ---------------------------------------------------------------- a request
class AskIn(BaseModel):
    key: str = Field(pattern=r"^[\w-]{8,60}$"); kind: Kind; item: str = Field(max_length=40); start: int = Field(alias="from"); until: int; many: int = Field(1, ge=1, le=100); people: int = Field(1, ge=1, le=100); note: Text = Field("", max_length=300); agree: bool = False; total: int | None = None
class MoveIn(BaseModel): why: Text = Field("", max_length=300); code: str = Field("", max_length=12)

def _to(r: Q, state: str, by: str, why: str = ""):
    r.state, r.state_at, r.why = state, M.now_ms(), why; r.steps = [*(r.steps or []), {"s": state, "by": by, "at": r.state_at, **({"why": why} if why else {})}]
    if state in OVER or state == "out": r.code = None

def people_of(db: Session, oid: str) -> list[str]:
    """The owner and the admins of the business hear about a request."""
    from .routes_org import MANAGE, _org as org
    adv = db.get(A.Advertiser, oid); return [adv.owner_id, *(i for i, m in org(db, oid)["members"].items() if m.get("role") in MANAGE and i != adv.owner_id)] if adv else []

@router.post("/travel/requests")
def ask(b: AskIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    from .routes_trust import assert_not_restricted
    kv_lock(db, "travelask_once", u.id, {})
    if old := db.scalar(select(Q).where(Q.user_id == u.id, Q.key == b.key)): db.commit(); return view(db, old, u)
    _need(db, u, ASK); assert_not_restricted(u); it = Item(db, b.kind, b.item, lock=True)
    if not it.open(u): raise HTTPException(404, "This isn't offered now")
    v = it.row; adv = db.get(A.Advertiser, v.org_id)
    if u.id in people_of(db, adv.id): raise HTTPException(400, "That's your own business")
    a, z = it.span(b.start, b.until)
    if bad := it.wrong(a, z, b.many, b.people): raise HTTPException(422, bad)
    if it.left(a, z) < b.many: raise HTTPException(409, "This time is taken now. Choose another one")
    if v.terms and not b.agree: raise HTTPException(422, "Read the business's conditions and say yes to them")
    if (db.scalar(select(func.count()).select_from(Q).where(Q.user_id == u.id, Q.org_id == adv.id, Q.state.in_(("asked", "yes")))) or 0) >= OPEN: raise HTTPException(409, f"You have {OPEN} open requests here. Call one off first")
    total = it.price(a, z, b.many, b.people)
    if b.total is not None and b.total != total: raise HTTPException(409, {"code": "price_changed", "message": "The price changed. Look again before you ask"})
    _clean(b.note); deposit = v.deposit_paise if b.kind == "vehicle" else 0
    r = Q(number=_number(db), user_id=u.id, key=b.key, org_id=adv.id, kind=b.kind, item_id=v.id, what=v.name, from_at=a, until_at=z, many=b.many, people=b.people, total_paise=total, deposit_paise=deposit, terms=v.terms or "", cancel_hours=24 if b.kind == "vehicle" else v.cancel_hours,
          note=b.note, code=encrypt(f"{secrets.randbelow(10**6):06d}"), record={"agreedAt": M.now_ms()} if v.terms else {}, steps=[{"s": "asked", "by": "mine", "at": M.now_ms()}])
    db.add(r); db.flush()
    for i in people_of(db, adv.id): tell(db, i, "New request", f"{r.what}, {when(a)}", ROUTE, r.id)
    audit(db, u.handle, "travel.request.new", r.id); db.commit(); return view(db, r, u)

def _number(db: Session) -> str:
    while True:
        n = f"TR-{secrets.token_hex(4).upper()}"
        if not db.scalar(select(Q.id).where(Q.number == n)): return n

def _side(db: Session, r: Q, u: M.User) -> str | None:
    return "mine" if r.user_id == u.id else "shop" if u.id in people_of(db, r.org_id) else None

def _mine(db: Session, u: M.User, rid: str, lock: bool = False) -> tuple[Q, str]:
    """The item first, then the request: the same order as a new request."""
    r = db.get(Q, rid[:40]); side = _side(db, r, u) if r else None
    if not side: raise HTTPException(404, "Request not found")
    if lock: Item(db, r.kind, r.item_id, lock=True); r = db.scalar(select(Q).where(Q.id == r.id).with_for_update().execution_options(populate_existing=True))
    return r, side

def moves(r: Q, side: str) -> list[str]:
    now = M.now_ms(); out = [k for k, w in MOVES.get(r.state, {}).items() if side in w]
    return [k for k in out if not (k == "yes" and now >= r.until_at) and not (k == "missed" and now < r.from_at) and not (k == "cancelled" and r.state == "yes" and now >= r.from_at) and not (k == "out" and now < r.from_at - DAY)]

def view(db: Session, r: Q, u: M.User) -> dict:
    from .leaving import gone_for
    from .shop_base import shown
    side = _side(db, r, u) or "mine"; adv = db.get(A.Advertiser, r.org_id); c = db.get(M.User, r.user_id) if r.user_id and side == "shop" else None; rec = r.record or {}; it = Item(db, r.kind, r.item_id)
    hand = lambda h: {**h, "photos": [{"url": x, "see": shown(db, u, x)} for x in h.get("photos") or []]} if h else None      # noqa: E731
    return {"id": r.id, "number": r.number, "side": side, "kind": r.kind, "item": r.item_id, "what": r.what, "shop": {"id": r.org_id, "name": adv.business_name if adv else ""}, "with": (c.name or c.handle) if c and not gone_for(u, c) else None, "from": r.from_at, "until": r.until_at, "many": r.many, "people": r.people,
            "totalPaise": r.total_paise, "depositPaise": r.deposit_paise, "terms": r.terms, "agreedAt": rec.get("agreedAt"), "state": r.state, "why": r.why, "note": r.note, "code": decrypt(r.code) if side == "mine" and r.state == "yes" and r.code else None, "moves": moves(r, side),
            "cancelUntil": r.from_at - r.cancel_hours * HOUR, "late": r.state == "out" and M.now_ms() > r.until_at, "steps": [{**s, "by": "you" if s["by"] == side else "other" if s["by"] in ("mine", "shop") else s["by"]} for s in r.steps or []], "at": r.at,
            "place": {"area": it.row.area, "lat": it.row.lat, "lng": it.row.lng} if it.row is not None and r.state in HOLDS else None,
            "record": {"on": on(db, None, RECORD) or bool(rec.get("out")), "out": hand(rec.get("out")), "back": hand(rec.get("back")), "deposit": rec.get("deposit"), "todo": todo(r, side)} if r.kind == "vehicle" and r.state in ("out", "done", "yes") else None}

@router.get("/travel/requests")
def requests(side: Literal["mine", "shop"] = "mine", past: bool = False, skip: int = Query(0, ge=0, le=5000), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Open also while the switch is off: what was agreed stays readable."""
    q = select(Q).where(Q.org_id == _org(db, u).id if side == "shop" else Q.user_id == u.id)
    q = q.where(Q.state.in_(OVER)).order_by(Q.state_at.desc(), Q.id) if past else q.where(Q.state.not_in(OVER)).order_by(Q.from_at, Q.id)
    rows = list(db.scalars(q.offset(skip).limit(31))); return {"items": [view(db, r, u) for r in rows[:30]], "more": len(rows) > 30, "open": on(db, u, ASK)}

@router.get("/travel/requests/{rid}")
def one(rid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return view(db, _mine(db, u, rid)[0], u)


SAID = {"yes": "{s} said yes", "no": "{s} can't do it", "cancelled": "{s} called it off", "out": "Have a good time", "done": "Thank you", "missed": "{s} noted that you didn't come"}

@router.post("/travel/requests/{rid}/{step}")
def move(rid: str, step: Literal["yes", "no", "cancel", "out", "done", "missed"], b: MoveIn | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    b = b or MoveIn(); r, side = _mine(db, u, rid, lock=True); to = {"cancel": "cancelled"}.get(step, step); rec = r.record or {}
    if r.state == to: return view(db, r, u)
    if to not in moves(r, side): raise HTTPException(409, "This isn't possible now")
    if side == "shop" and to in ("no", "cancelled") and len(b.why) < 3: raise HTTPException(422, "Write why. The customer sees it")
    _clean(b.why); it = Item(db, r.kind, r.item_id)
    if to == "yes":
        if it.row is None or it.row.state != "ok" or (r.kind == "vehicle" and on(db, None, RECORD) and lacking(db, it.row)): raise HTTPException(409, "This isn't offered now: look at its papers and whether our staff accepted it")
        if it.left(r.from_at, r.until_at, r.id) < r.many: raise HTTPException(409, "Not enough free at this time any more")
    if to == "out":
        if r.kind == "vehicle" and on(db, None, RECORD) and not rec.get("out"): raise HTTPException(409, "First write down how the vehicle is handed over")
        if r.tries >= TRIES: raise HTTPException(429, "Too many wrong codes. Ask LoopVib help")
        if not secrets.compare_digest(re.sub(r"\D", "", b.code).encode(), (decrypt(r.code) if r.code else "-").encode()): r.tries += 1; db.commit(); raise HTTPException(400, "This code is not right")
    if to == "done" and rec.get("out") and not rec.get("back"): raise HTTPException(409, "First write down how the vehicle came back")
    _to(r, to, side, b.why); adv = db.get(A.Advertiser, r.org_id); text = b.why or f"{r.what}, {when(r.from_at)}"
    if side == "shop": tell(db, r.user_id, SAID[to].format(s=adv.business_name), text, ROUTE, r.id)
    else: [tell(db, i, "A request was called off", text, ROUTE, r.id) for i in people_of(db, r.org_id)]
    audit(db, u.handle, f"travel.request.{to}", r.id); db.commit(); return view(db, r, u)


# ---------------------------------------------------------------- vehicles: papers and the record
def rules(db: Session) -> dict:
    r = db.get(M.KV, ("mobility", "rules")); v = (r.value if r else None) or {}; return {"papers": v.get("papers", list(PAPERS)), "photos": v.get("photos")}

def lacking(db: Session, v: SV.ShopVehicle) -> list[str]:
    """Papers the admin asks for that are missing or ended. An electric vehicle has no pollution paper."""
    today = _day(M.now_ms()); p = v.papers or {}; return [k for k in rules(db)["papers"] if not (k == "puc" and v.fuel == "electric") and (p.get(k) or {}).get("until", "") < today]

class Damage(BaseModel): what: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)]; paise: int = Field(0, ge=0, le=100_000_000)
class HandIn(BaseModel): side: Literal["out", "back"]; km: int = Field(ge=0, le=2_000_000); fuel: int = Field(ge=0, le=100); photos: list[str] = Field(default_factory=list, max_length=8); licenceSeen: bool = False; damage: list[Damage] = Field(default_factory=list, max_length=20); note: Text = Field("", max_length=300)
class AnswerIn(BaseModel): side: Literal["out", "back"]; ok: bool; words: Text = Field("", max_length=300)
class DepositIn(BaseModel): back: int = Field(ge=0); kept: int = Field(ge=0); why: Text = Field("", max_length=300)
class YesNo(BaseModel): ok: bool; words: Text = Field("", max_length=300)

def todo(r: Q, side: str) -> list[str]:
    """What this side can still do in the record."""
    c = r.record or {}; out = []
    if side == "shop":
        if r.state == "yes" and not (c.get("out") or {}).get("ok"): out.append("out")
        if r.state == "out" and not (c.get("back") or {}).get("ok"): out.append("back")
        if r.deposit_paise and c.get("back") and not (c.get("deposit") or {}).get("ok"): out.append("deposit")
    else: out += [f"answer_{k}" for k in ("out", "back") if c.get(k) and c[k].get("ok") is None] + (["answer_deposit"] if c.get("deposit") and c["deposit"].get("ok") is None else [])
    return out

def _car(db: Session, u: M.User, rid: str, side: str) -> Q:
    r, mine_ = _mine(db, u, rid, lock=True)
    if r.kind != "vehicle" or mine_ != side: raise HTTPException(404, "Request not found")
    if not on(db, None, RECORD) and not (r.record or {}).get("out"): raise HTTPException(404, "Not available")      # a record that was begun goes on to its end
    return r

@router.post("/travel/requests/{rid}/record/hand")
def hand(rid: str, b: HandIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    """The business writes down how the vehicle goes out or comes back. Changeable until the customer said yes to it."""
    r = _car(db, u, rid, "shop"); c = dict(r.record or {}); old = c.get(b.side) or {}; least = rules(db)["photos"] or 0
    if b.side not in todo(r, "shop"): raise HTTPException(409, "This can't be written now")
    if b.side == "out" and not b.licenceSeen: raise HTTPException(422, "Look at the customer's driving licence first")
    if b.side == "back" and b.km < (c.get("out") or {}).get("km", 0): raise HTTPException(422, "Fewer kilometres than when it went out")
    if len(b.photos) < least: raise HTTPException(422, f"Add at least {least} photos")
    _clean(b.note, *(d.what for d in b.damage)); _keep(db, r, u, b.photos, old.get("photos") or [])
    c[b.side] = {"km": b.km, "fuel": b.fuel, "photos": b.photos, "damage": [d.model_dump() for d in b.damage], "note": b.note, "at": M.now_ms(), "ok": None, "words": "", **({"licenceSeen": True} if b.side == "out" else {})}; r.record = c
    tell(db, r.user_id, "Look at the vehicle's record" if b.side == "out" else "The vehicle's return was written down", r.what, ROUTE, r.id); audit(db, u.handle, f"travel.rental.{b.side}", r.id); db.commit(); return view(db, r, u)

def _keep(db: Session, r: Q, u: M.User, urls: list[str], had: list[str]) -> None:
    """From now on only the two sides open these photos, asked again at every opening (media_scope)."""
    from . import media_scope as MS
    from .lift_parcels import _own as own_photo
    for x in urls:
        if x in had: continue
        f = own_photo(db, u, x); db.merge(M.MediaUse(media_id=f.id, place="rental_record", ref_id=r.id, audience=MS.AUDIENCE, owner_id=u.id)); f.public = True; db.flush(); MS.recompute(db, [f.id])

def may_see(db: Session, me: M.User, rid: str) -> bool: r = db.get(Q, rid); return bool(r) and _side(db, r, me) is not None

@router.post("/travel/requests/{rid}/record/answer")
def answer(rid: str, b: AnswerIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = _car(db, u, rid, "mine"); _say(db, r, u, b.side, b.ok, b.words); return view(db, r, u)

@router.post("/travel/requests/{rid}/record/deposit")
def deposit(rid: str, b: DepositIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A note of what the business gave back. No money moves here."""
    r = _car(db, u, rid, "shop")
    if "deposit" not in todo(r, "shop"): raise HTTPException(409, "This can't be written now")
    if b.back + b.kept != r.deposit_paise: raise HTTPException(422, "Given back and kept together must be the deposit")
    if b.kept and len(b.why) < 3: raise HTTPException(422, "Write why a part is kept. The customer sees it")
    _clean(b.why); r.record = {**(r.record or {}), "deposit": {"back": b.back, "kept": b.kept, "why": b.why, "at": M.now_ms(), "ok": None, "words": ""}}
    tell(db, r.user_id, "Your deposit was written down", r.what, ROUTE, r.id); audit(db, u.handle, "travel.rental.deposit", f"{r.id} {b.back}/{b.kept}"); db.commit(); return view(db, r, u)

@router.post("/travel/requests/{rid}/record/deposit/answer")
def deposit_answer(rid: str, b: YesNo, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = _car(db, u, rid, "mine"); _say(db, r, u, "deposit", b.ok, b.words); return view(db, r, u)

def _say(db: Session, r: Q, u: M.User, part: str, ok: bool, words: str):
    if f"answer_{part}" not in todo(r, "mine"): raise HTTPException(409, "There is nothing to answer now")
    if not ok and len(words) < 3: raise HTTPException(422, "Write what isn't right. The business sees it")
    _clean(words); c = dict(r.record or {}); c[part] = {**c[part], "ok": ok, "words": words, "okAt": M.now_ms()}; r.record = c
    for i in people_of(db, r.org_id): tell(db, i, "The customer agrees" if ok else "The customer doesn't agree", words or r.what, ROUTE, r.id)
    audit(db, u.handle, f"travel.rental.{part}.{'yes' if ok else 'no'}", r.id); db.commit()


# ---------------------------------------------------------------- the clock, erasure
def sweep(db: Session) -> int:
    """With the switches off too: a request nobody answered before its time ends by itself. A stay or tour starts at noon on paper and can be asked for all that day."""
    rows = list(db.scalars(select(Q).where(Q.state == "asked", Q.from_at < case((Q.kind.in_(("stay", "tour")), M.now_ms() - DAY // 2), else_=M.now_ms())).order_by(Q.from_at).limit(500).with_for_update(skip_locked=True)))
    for r in rows: _to(r, "cancelled", "clock", "Nobody answered in time"); tell(db, r.user_id, "No answer in time", r.what, ROUTE, r.id)
    db.commit(); return len(rows)

def erase(db: Session, uid: str) -> None:
    """The business keeps the day, the amount and the vehicle's record; the person, their words and their notes go."""
    for r in db.scalars(select(Q).where(Q.user_id == uid).with_for_update()):
        c = {k: {**v, "words": ""} if isinstance(v, dict) else v for k, v in (r.record or {}).items()}
        if r.state in ("asked", "yes"): _to(r, "cancelled", "mine")
        r.note, r.record, r.user_id, r.code = "", c, None, None
    db.flush()


# ---------------------------------------------------------------- staff
class DecideIn(BaseModel): ok: bool; reason: Text = Field("", max_length=200); seen: int

@router.get("/admin/travel/listings")
def desk(state: Literal["new", "ok", "refused"] = "new", a: M.User = Depends(READ), db: Session = Depends(get_db)):
    rows = db.execute(select(L, A.Advertiser).join(A.Advertiser, A.Advertiser.id == L.org_id).where(L.state == state).order_by(L.at).limit(100)).all()
    return {"items": [{**own(v), "shop": adv.business_name, "shopChecked": SV.checked(db, adv)} for v, adv in rows], "waiting": db.scalar(select(func.count()).select_from(L).where(L.state == "new")) or 0}

@router.put("/admin/travel/listings/{lid}")
def decide(lid: str, b: DecideIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    v = db.scalar(select(L).where(L.id == lid).with_for_update())
    if not v or v.state == ("ok" if b.ok else "refused"): raise HTTPException(404, "Nothing to decide here")
    if b.seen != v.at: raise HTTPException(409, "The business changed it. Look again, then decide")
    adv = db.get(A.Advertiser, v.org_id)
    if adv and adv.owner_id == a.id: raise HTTPException(403, "Another staff member must check your own business")
    if b.ok and not SV.checked(db, adv): raise HTTPException(409, "Check the business first")
    if not b.ok and len(b.reason) < 5: raise HTTPException(422, "Say why, so the business can correct it")
    v.state, v.reason, v.decided_at = ("ok", "", M.now_ms()) if b.ok else ("refused", b.reason, M.now_ms())
    if adv: tell(db, adv.owner_id, f"{v.name}: {'people can see it now' if b.ok else 'not accepted'}", v.reason or "Our team checked it", "TravelListings", v.id)
    audit(db, a.handle, "travel.listing", f"{v.id} {v.name[:40]}: {'accepted' if b.ok else 'refused'}"); db.commit(); return own(v)

@router.get("/admin/travel/requests")
def counts(number: str = Query("", max_length=20), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Counts by kind and state, records where the two sides disagree, and one request by its number for the help desk. No names in the lists."""
    by: dict = {}
    for k, s, n in db.execute(select(Q.kind, Q.state, func.count()).group_by(Q.kind, Q.state)): by.setdefault(k, {})[s] = n
    no = lambda p: Q.record[p]["ok"].as_boolean().is_(False)      # noqa: E731
    split = [{"number": r.number, "what": r.what, "state": r.state, "at": r.state_at, "parts": [p for p in ("out", "back", "deposit") if ((r.record or {}).get(p) or {}).get("ok") is False]} for r in db.scalars(select(Q).where(Q.kind == "vehicle", or_(no("out"), no("back"), no("deposit"))).order_by(Q.state_at.desc()).limit(50))]
    found = None
    if number.strip() and (r := db.scalar(select(Q).where(Q.number == number.strip().upper()))):
        adv = db.get(A.Advertiser, r.org_id); c = r.record or {}; audit(db, a.handle, "travel.request.looked", r.number); db.commit()
        found = {"number": r.number, "kind": r.kind, "what": r.what, "shop": adv.business_name if adv else "", "from": r.from_at, "until": r.until_at, "totalPaise": r.total_paise, "depositPaise": r.deposit_paise, "state": r.state, "why": r.why, "steps": r.steps or [],
                 "record": {p: {k: v for k, v in c[p].items() if k != "photos"} for p in ("out", "back", "deposit") if c.get(p)}}
    return {"counts": by, "disagree": split, "found": found, "on": {k: on(db, None, k) for k in (LIST, ASK, RECORD)}}

class RulesIn(BaseModel): papers: list[Literal["rc", "insurance", "permit", "puc"]]; photos: int | None = Field(None, ge=1, le=8); why: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=300)]

@router.get("/admin/travel/rental-rules")
def rules_get(a: M.User = Depends(READ), db: Session = Depends(get_db)): return {**rules(db), "all": PAPERS}

@router.put("/admin/travel/rental-rules")
def rules_put(b: RulesIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Asking for fewer papers makes renting less safe: that always waits for a second person."""
    if set(rules(db)["papers"]) - set(b.papers):
        from . import makerchecker as MC
        if g := MC.gate(db, a, "policy", "travel.rentalrules", b.model_dump(), 0, f"Vehicles for rent: fewer papers are asked for ({', '.join(b.papers) or 'none'}). {b.why}", always=True): return g
    return _rules(db, b.model_dump(), a)

def _rules(db: Session, p: dict, a: M.User) -> dict:
    kv_lock(db, "mobility", "rules", {}).value = {"papers": [k for k in PAPERS if k in p["papers"]], "photos": p.get("photos")}; audit(db, a.handle, "travel.rental.rules", f"{p['papers']} {p.get('photos')}: {p['why']}"); db.commit(); return {**rules(db), "all": PAPERS}

def _second():
    from . import makerchecker as MC
    MC.register("travel.rentalrules")(_rules); MC.LOOK["travel.rentalrules"] = "Vehicles for rent: are the papers people must have the ones asked for here?"
_second()
