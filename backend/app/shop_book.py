"""Book a visit at a store and show a QR at the counter (owner's yes, 16 Dec: shop page "Book a service"). Table shop_bookings. Switch shopBookings under `shop`, both OFF.
Tables, rules, a booking fee and "as last time" are in shop_tables.py, shop_wait.py and shop_book_more.py; without them nothing is paid and everything is as below.
  GET/PUT /shop/stores/{id}/booking          what can be booked, how many at once, how late it may change (shop_stores.settings["booking"])
  GET  /shop/booking/stores?q=               open stores that take bookings in a town, district or PIN
  GET  /shop/stores/{id}/booking/times?service=&day=2026-12-18      free times, from the store's own hours and what is booked
  POST /shop/stores/{id}/bookings {key, service, at, people, note, remind}       the same key again gives the same booking
  GET  /shop/bookings?side=mine|store&storeId= · GET /shop/bookings/{id} · POST /shop/bookings/{id}/{yes,no,came,missed,cancel,change} {why?, code?, at?}
  GET  /shop/bookings/{id}/calendar.ics       the booking for the calendar of the phone, for its customer and its store
asked → yes · no (store) · cancelled | yes → came (the customer's code) · missed (store, after the start) · cancelled (either, before the start).
Other shops' bookings in a chat (biz_tools) and a professional's services (routes_services) stay as they are: those have no store, no hours and no code.
Switched OFF: no new bookings and no new times; the ones already made go on."""
import re, secrets
from datetime import date, datetime, timedelta, timezone
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_base as B
from .crypto_store import decrypt, encrypt
from .db import get_db
from .ratelimit import write_limit
from .security import audit, current_user
from .shop_print import anywhere, store_for, tell

router = APIRouter(tags=["shop"]); PART, TRIES, LIVE = "shopBookings", 5, ("asked", "pay", "yes")      # pay: the store said yes, the place is kept until the fee is paid (shop_book_more)
MOVES = {"asked": {"yes": ("store",), "no": ("store",), "cancelled": ("customer",)}, "pay": {"cancelled": ("store", "customer")}, "yes": {"came": ("store",), "missed": ("store",), "cancelled": ("store", "customer")}}


class ServiceIn(BaseModel):
    id: str | None = Field(default=None, pattern=r"^[a-z0-9]{6,12}$"); name: str = Field(min_length=2, max_length=60); minutes: int = Field(ge=5, le=720); price: int | None = Field(default=None, ge=0, le=100_000_000)

class BookingIn(BaseModel):
    on: bool; services: list[ServiceIn] = Field(max_length=40); together: int = Field(default=1, ge=1, le=100); ahead: int = Field(default=30, ge=1, le=180)      # bookings at the same moment; days ahead
    changeHours: int = Field(default=2, ge=0, le=72); auto: bool = False; closed: list[date] = Field(default_factory=list, max_length=60)      # auto: a free time is confirmed at once
    least: int | None = Field(default=None, ge=1, le=50); most: int | None = Field(default=None, ge=1, le=50); step: int | None = Field(default=None, ge=5, le=240); noticeMin: int | None = Field(default=None, ge=0, le=10_080); sameDay: bool | None = None      # the store's own rules (shop_book_more.OWN); left out: what it had
    cancelHours: int | None = Field(default=None, ge=0, le=168); missMost: int | None = Field(default=None, ge=0, le=20); text: str | None = Field(default=None, max_length=600); wait: bool | None = None


def offer(s: S.ShopStore) -> dict:
    v = (s.settings or {}).get("booking") or {}
    return {"on": v.get("on") is True, "services": v.get("services") or [], "together": v.get("together") or 1, "ahead": v.get("ahead") or 30, "changeHours": v.get("changeHours", 2), "auto": v.get("auto") is True, "closed": v.get("closed") or []}


def _ahead(db: Session, s: S.ShopStore) -> int:
    """Minutes between the reminder and the visit: the admin's number, for everyone or near this store (All times in one place)."""
    from .shop_times import rule
    return rule(db, "bookRemindMin", s) or 60


@router.get("/shop/stores/{sid}/booking")
def offered(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    try: s = B.store_of(db, u, sid[:40], "orders"); mine = True
    except HTTPException: s = store_for(db, u, sid, PART); mine = False
    from . import shop_book_more as X
    v = offer(s)
    if not mine and not v["on"]: raise HTTPException(404, "Not available at this store")
    return {"store": {"id": s.id, "name": s.name}, "mine": mine, "hours": bool(s.hours and any(s.hours.values())), "remindMin": _ahead(db, s), **v, **X.shown(db, u, s, mine)}


@router.put("/shop/stores/{sid}/booking")
def put_offer(sid: str, b: BookingIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    from . import shop_book_more as X
    from .routes_meetings import check_words
    s = B.store_of(db, u, sid[:40], "manager", lock=True)
    if b.on and not B.on(db, u, PART, s): raise HTTPException(404, "Not available")
    if b.on and not b.services: raise HTTPException(400, "Add at least one thing people can book")
    if b.on and not any((s.hours or {}).values()): raise HTTPException(400, "Fill in the store's opening hours first: the free times come from them")
    had = {x["id"] for x in offer(s)["services"]}; names = [x.name.strip() for x in b.services]; check_words(loose=tuple(names))
    rows = [{"id": x.id if x.id in had else secrets.token_hex(4), "name": n, "minutes": x.minutes, "price": x.price} for x, n in zip(b.services, names)]
    if len({x["id"] for x in rows}) != len(rows): raise HTTPException(400, "The same service is listed twice")
    more = {**X.own(s), **{k: getattr(b, k) for k in X.OWN if k in b.model_fields_set}}; more = {k: v.strip() if k == "text" else v for k, v in more.items() if v is not None}
    if (more.get("least") or 1) > (more.get("most") or 50): raise HTTPException(400, "The fewest people are more than the most")
    if more.get("text"): check_words(loose=(more["text"],))
    X.check_put(db, s, b.services)
    s.settings = {**(s.settings or {}), "booking": {**b.model_dump(exclude={"services", "closed", *X.OWN}), **more, "services": rows, "closed": sorted({d.isoformat() for d in b.closed})}}
    audit(db, u.handle, "shop.booking.settings", f"{s.id} {'on' if b.on else 'off'}"); db.commit(); return offered(sid, u, db)


@router.get("/shop/booking/stores")
def stores(q: str = Query("", max_length=60), day: date | None = None, people: int = Query(1, ge=1, le=50), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import shop_book_more as X
    anywhere(db, u, PART)
    t = q.strip().lower(); out = []
    if len(t) < 2: return {"items": []}
    for s in db.scalars(select(S.ShopStore).where(S.ShopStore.state == "open", S.ShopStore.owner_id != u.id, S.ShopStore.settings["booking"]["on"].as_boolean().is_(True), or_(func.lower(S.ShopStore.town) == t, func.lower(S.ShopStore.district) == t, S.ShopStore.pin == t)).order_by(S.ShopStore.name).limit(100)):
        try: store_for(db, u, s.id, PART)
        except HTTPException: continue
        row = {"id": s.id, "name": s.name, "town": s.town, "services": [x["name"] for x in offer(s)["services"][:3]]}
        if day:      # only those with a place for so many people that day, and their first time
            at = min((t["at"] for x in offer(s)["services"][:3] for t in X.slots(db, s, x["minutes"], day, people=people)), default=None) if X.many(db, s, people) else None
            if not at: continue
            row["free"] = at
        out.append(row)
    return {"items": out}


# ---------- free times ----------
def _open_spans(s: S.ShopStore, d: date) -> list[tuple[int, int]]:
    """The store's hours of that day in milliseconds; hours past midnight belong to the day they start."""
    day = d.isoformat()
    if day in offer(s)["closed"] or any(x["from"] <= day <= x["to"] for x in (s.settings or {}).get("holidays") or []): return []      # the store's holidays count here too
    zero = int(datetime(d.year, d.month, d.day, tzinfo=B.IST).timestamp() * 1000); out = []
    for a, b in (s.hours or {}).get(B.DAYS[d.weekday()], []): x, y = B._minute(a), B._minute(b); out.append((zero + x * B.MIN, zero + (y if y > x else y + 1440) * B.MIN))
    return out

def _busy(db: Session, s: S.ShopStore, a: int, b: int, but: str | None = None) -> list[tuple[int, int]]:
    """A booking lasts at most 12 hours, so nothing older can still run."""
    q = select(S.ShopBooking.from_at, S.ShopBooking.until_at).where(S.ShopBooking.store_id == s.id, S.ShopBooking.state.in_(LIVE), S.ShopBooking.from_at < b, S.ShopBooking.from_at > a - B.DAY)
    return [(x, y or x) for x, y in db.execute(q.where(S.ShopBooking.id != but) if but else q) if (y or x) > a]

def _left(busy: list, a: int, b: int, together: int) -> int:
    """Free places during the whole time: the fullest moment counts."""
    starts = [a, *(x for x, _ in busy if a < x < b)]; return max(0, together - max(sum(1 for x, y in busy if x <= t < y) for t in starts))

def free(db: Session, s: S.ShopStore, minutes: int, d: date, but: str | None = None) -> list[dict]:
    v = offer(s); now = M.now_ms(); first = max(now, s.paused_until or 0); today = datetime.fromtimestamp(now / 1000, B.IST).date(); out = []
    if not today <= d <= today + timedelta(days=v["ahead"]): return []
    step = 15 if minutes < 30 else 30
    for a, b in _open_spans(s, d):
        busy = _busy(db, s, a, b, but)
        for at in range(a, b - minutes * B.MIN + 1, step * B.MIN):
            if at > now and at >= first and (n := _left(busy, at, at + minutes * B.MIN, v["together"])): out.append({"at": at, "left": n})
    return out

def _service(s: S.ShopStore, sid: str) -> dict:
    v = offer(s); x = next((x for x in v["services"] if x["id"] == sid), None)
    if not v["on"] or not x: raise HTTPException(404, "Not available at this store")
    return x


@router.get("/shop/stores/{sid}/booking/times")
def times(sid: str, service: str = Query(max_length=12), day: date = Query(), people: int = Query(1, ge=1, le=50), marks: str = Query("", max_length=80), table: str | None = Query(None, max_length=40), every: bool = Query(False, alias="all"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = store_for(db, u, sid, PART); x = _service(s, service)
    from . import shop_book_more as X
    return X.times(db, s, x, day, people, wish(marks.split(",")), table, every)      # {"items": free(...)} while tables, rules and special days are not there

def wish(marks) -> list[str]: from .shop_tables import MARKS; return [m for m in MARKS if m in (marks or ())]


def _take(db: Session, s: S.ShopStore, minutes: int, at: int, but: str | None = None, people: int = 1, marks=(), table: str | None = None) -> None:
    """The store row is locked by the caller, so two people can't get the last place or the same table."""
    from .shop_book_more import slots
    d = datetime.fromtimestamp(at / 1000, B.IST).date()
    if not any(x["at"] == at for k in (0, 1) for x in slots(db, s, minutes, d - timedelta(days=k), but, people, marks, table)): raise HTTPException(409, "This time is taken now. Choose another one")


# ---------- a booking ----------
def view(db: Session, r: S.ShopBooking, u: M.User, store: bool) -> dict:
    from . import shop_arrive as V, shop_book_more as X
    from .leaving import gone_for
    s = db.get(S.ShopStore, r.store_id); c = db.get(M.User, r.user_id) if store and r.user_id else None; now = M.now_ms(); d = r.data or {}; who = "store" if store else "customer"; late = now >= r.from_at
    moves = [k for k, w in MOVES.get(r.state, {}).items() if who in w and not (k == "cancelled" and late and r.state in ("yes", "pay")) and not (k == "missed" and not late) and not (k == "yes" and late)]
    return {"id": r.id, "side": "store" if store else "mine", "store": {"id": s.id, "name": s.name, "address": s.address}, "with": (c.name or c.handle) if c and not gone_for(u, c) else None, "what": r.what, "service": d.get("service"), "minutes": d.get("minutes"), "price": d.get("price"), "at": r.from_at, "until": r.until_at, "people": r.people,
            "state": r.state, "why": r.why, "note": r.note, "madeAt": r.at, "remind": d.get("remind") is True, "home": bool(d.get("home")), "code": decrypt(r.code) if not store and r.state == "yes" and r.code else None, "moves": moves, "changeUntil": _until(s, r), "missedBefore": _missed(db, r) if store and r.state in LIVE else 0, "canChange": not store and r.state in ("asked", "yes") and now < _until(s, r) and s.state == "open", **({} if d.get("home") else {**X.view(db, r, u, store), **V.view(db, r, s, u, store)})}

def _missed(db: Session, r: S.ShopBooking) -> int:
    """How often this person didn't come to this same store. Other stores' notes are never shown."""
    return db.scalar(select(func.count()).select_from(S.ShopBooking).where(S.ShopBooking.store_id == r.store_id, S.ShopBooking.user_id == r.user_id, S.ShopBooking.state == "missed")) or 0 if r.user_id else 0

def _until(s: S.ShopStore, r: S.ShopBooking) -> int: return r.from_at - offer(s)["changeHours"] * B.HOUR
def when(ms: int) -> str: t = datetime.fromtimestamp(ms / 1000, B.IST); return f"{t.day} {t:%b}, {t:%I:%M %p}".replace(", 0", ", ")


class NewIn(BaseModel):
    key: str = Field(pattern=r"^[\w-]{8,60}$"); service: str = Field(max_length=12); at: int = Field(gt=0); people: int = Field(default=1, ge=1, le=50); note: str = Field(default="", max_length=300); remind: bool = True
    marks: list[str] = Field(default_factory=list, max_length=6); table: str | None = Field(default=None, max_length=40); code: str | None = Field(default=None, max_length=24); seen: str | None = Field(default=None, max_length=24); agree: bool = False      # what the quote showed (shop_book_more)


@router.post("/shop/stores/{sid}/bookings")
def book(sid: str, b: NewIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    from . import shop_book_more as X, shop_tables as TB
    from .kvutil import kv_lock
    from .routes_meetings import check_words
    from .routes_trust import assert_not_restricted
    kv_lock(db, "shopbook_once", u.id, {})
    if old := db.scalar(select(S.ShopBooking).where(S.ShopBooking.user_id == u.id, S.ShopBooking.key == b.key)): db.commit(); return view(db, old, u, False)
    from .shop_cases import must_buy
    assert_not_restricted(u); must_buy(db, u); s = store_for(db, u, sid, PART)
    if s.owner_id == u.id: raise HTTPException(400, "That's your own store")
    db.get(S.ShopStore, s.id, with_for_update=True, populate_existing=True); x = _service(s, b.service); _take(db, s, x["minutes"], b.at, None, b.people, wish(b.marks), b.table); note = b.note.strip()
    if note: check_words(loose=(note,))
    if db.scalar(select(func.count()).select_from(S.ShopBooking).where(S.ShopBooking.user_id == u.id, S.ShopBooking.store_id == s.id, S.ShopBooking.state.in_(LIVE), S.ShopBooking.from_at > M.now_ms())) >= 5: raise HTTPException(409, "You have 5 open bookings here. Call one off first")
    from .shop_plan_limits import take as in_plan
    if not in_plan(db, s, "bookings"): raise HTTPException(409, "This store can't take new bookings now")
    st, more = X.begin(db, u, s, x, b); r = S.ShopBooking(store_id=s.id, user_id=u.id, key=b.key, what=x["name"], from_at=b.at, until_at=b.at + x["minutes"] * B.MIN, people=b.people, note=note, state=st, code=encrypt(f"{secrets.randbelow(10**6):06d}"),
        data={"service": x["id"], "minutes": x["minutes"], "price": x["price"], "remind": b.remind, **more})
    X.note(r, st, "customer"); db.add(r); db.flush(); TB.give(db, s, r)
    for i in () if st == "pay" else B.people_of(db, s, "orders"): tell(db, i, "New booking", f"{x['name']}, {when(b.at)}", "ShopBookings", r.id)
    audit(db, u.handle, "shop.booking.new", r.id); db.commit(); return view(db, r, u, False)


@router.get("/shop/bookings")
def bookings(side: Literal["mine", "store"] = "mine", storeId: str = Query("", max_length=40), past: bool = False, skip: int = Query(0, ge=0, le=5000), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Coming ones first to happen first; past and ended ones newest first."""
    q = select(S.ShopBooking).where((S.ShopBooking.store_id == B.store_of(db, u, storeId, "orders").id) & (S.ShopBooking.state != "search") if side == "store" else S.ShopBooking.user_id == u.id); edge = M.now_ms() - 12 * B.HOUR
    live = (S.ShopBooking.state.in_((*LIVE, "search"))) & (S.ShopBooking.from_at > edge); q = q.where(~live).order_by(S.ShopBooking.from_at.desc(), S.ShopBooking.id) if past else q.where(live).order_by(S.ShopBooking.from_at, S.ShopBooking.id)
    rows = db.scalars(q.offset(skip).limit(31)).all(); return {"items": [view(db, r, u, side == "store") for r in rows[:30]], "more": len(rows) > 30}


def _mine(db: Session, u: M.User, bid: str, lock: bool = False) -> tuple[S.ShopBooking, bool]:
    r = db.get(S.ShopBooking, bid[:40])
    if r and r.user_id != u.id:
        try: B.store_of(db, u, r.store_id, "orders")
        except HTTPException: r = None
    if not r: raise HTTPException(404, "Booking not found")
    if lock:      # the store first, then the booking: the same order as a new booking
        db.get(S.ShopStore, r.store_id, with_for_update=True, populate_existing=True); r = db.get(S.ShopBooking, r.id, with_for_update=True, populate_existing=True)
    return r, r.user_id != u.id


@router.get("/shop/bookings/{bid}")
def one(bid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): r, store = _mine(db, u, bid); return view(db, r, u, store)


@router.get("/shop/bookings/{bid}/calendar.ics")
def calendar(bid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Only a booking the store said yes to. No code in it: a calendar is often shared."""
    r, store = _mine(db, u, bid); s = db.get(S.ShopStore, r.store_id)
    if r.state != "yes": raise HTTPException(409, "The store has not said yes to this booking")
    f = lambda ms: datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y%m%dT%H%M%SZ")      # noqa: E731
    esc = lambda t: re.sub(r"([\\,;])", r"\\\1", t or "").replace("\r", "").replace("\n", "\\n")      # noqa: E731
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//LoopVib//Bookings//EN", "METHOD:PUBLISH", "BEGIN:VEVENT", f"UID:{r.id}@loopvib", f"SEQUENCE:{r.state_at // 1000 % 2_000_000_000}", f"DTSTAMP:{f(r.state_at)}", f"DTSTART:{f(r.from_at)}", f"DTEND:{f(r.until_at or r.from_at)}",
             f"SUMMARY:{esc(r.what if store else f'{r.what}, {s.name}')}", f"LOCATION:{esc(s.address)}"]
    if (r.data or {}).get("remind") is True or store: lines += ["BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{esc(r.what)}", f"TRIGGER:-PT{_ahead(db, s)}M", "END:VALARM"]
    return Response("\r\n".join(_fold(x) for x in [*lines, "END:VEVENT", "END:VCALENDAR"]) + "\r\n", media_type="text/calendar", headers={"Content-Disposition": 'attachment; filename="booking.ics"', "Cache-Control": "private, no-store"})

def _fold(line: str) -> str:
    """A calendar line has at most 75 bytes; a letter is never cut in two."""
    out, n = "", 0
    for c in line:
        k = len(c.encode())
        if n + k > 73: out += "\r\n "; n = 1
        out += c; n += k
    return out


class MoveIn(BaseModel): why: str = Field(default="", max_length=300); code: str = Field(default="", max_length=12); at: int | None = None

SAID = {"yes": "{s} said yes to your booking", "no": "{s} can't take your booking", "cancelled": "{s} called off your booking", "came": "Thank you for visiting {s}", "missed": "{s} noted that you didn't come"}

@router.post("/shop/bookings/{bid}/{step}")
def move(bid: str, step: Literal["yes", "no", "came", "missed", "cancel", "change"], b: MoveIn | None = None, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    from . import shop_book_more as X, shop_tables as TB
    from .routes_meetings import check_words
    from .shop_wait import serve
    b = b or MoveIn(); r, store = _mine(db, u, bid, lock=True)
    if (r.data or {}).get("home"): raise HTTPException(409, "Open this visit in Home services")      # home_services.move: its own steps, the same row
    s = db.get(S.ShopStore, r.store_id); why = b.why.strip(); to = {"cancel": "cancelled"}.get(step, step)
    team = lambda title: [tell(db, i, title, f"{r.what}, {when(r.from_at)}", "ShopBookings", r.id) for i in B.people_of(db, s, "orders")]      # noqa: E731
    if step == "change":
        if store or r.state not in ("asked", "yes"): raise HTTPException(409, "This booking can't change")
        if M.now_ms() >= _until(s, r): raise HTTPException(409, "It is too late to change the time. You can still call it off")
        if not b.at: raise HTTPException(400, "Choose a time")
        store_for(db, u, s.id, PART); _take(db, s, (r.data or {}).get("minutes") or 30, b.at, r.id, r.people, *TB.asked(r)); X.shift(db, u, s, r, b.at)
        r.until_at = b.at + ((r.data or {}).get("minutes") or 30) * B.MIN; r.from_at = b.at; r.state = X.after_yes(db, s, r) if offer(s)["auto"] and not X.by_hand(db, s, u.id) else "asked"; r.state_at = M.now_ms(); r.data = {k: v for k, v in (r.data or {}).items() if k != "reminded"}; X.note(r, r.state, "customer"); db.flush(); TB.give(db, s, r); serve(db, s)
        team("A booking has a new time"); audit(db, u.handle, "shop.booking.change", r.id); db.commit(); return view(db, r, u, store)
    if r.state == to or (store and to == "yes" and r.state == "pay"): return view(db, r, u, store)
    if ("store" if store else "customer") not in MOVES.get(r.state, {}).get(to, ()): raise HTTPException(409, "This isn't possible for this booking now")
    if to not in view(db, r, u, store)["moves"]: raise HTTPException(409, "The time of this booking has started" if to != "missed" else "Wait until the booked time")
    if store and to in ("no", "cancelled") and len(why) < 3: raise HTTPException(400, "Write why. The customer sees it")
    if why: check_words(loose=(why,))
    if to == "came" and r.user_id:
        tries = int((r.data or {}).get("tries") or 0)
        if tries >= TRIES: raise HTTPException(429, "Too many wrong codes. Ask the customer to write to LoopVib help")
        if not secrets.compare_digest(re.sub(r"\D", "", b.code).encode(), (decrypt(r.code) if r.code else "-").encode()):
            r.data = {**(r.data or {}), "tries": tries + 1}; db.commit(); raise HTTPException(400, "This code is not right")
    if to == "yes": to = X.after_yes(db, s, r)
    r.state, r.state_at, r.why = to, M.now_ms(), why or None; X.note(r, to, "store" if store else "customer"); TB.on_move(db, r, to)
    if to not in ("yes", "pay"): r.code = None
    if to in ("no", "cancelled", "missed"): X.ended(db, r, "store" if store else "customer"); serve(db, s)
    if to == "pay": X.ask_pay(db, s, r)
    elif store: tell(db, r.user_id, SAID[to].format(s=s.name), why or f"{r.what}, {when(r.from_at)}", "ShopBookings", r.id)
    else: team("A booking was called off")
    audit(db, u.handle, f"shop.booking.{to}", r.id); db.commit(); return view(db, r, u, store)


def sweep(db: Session) -> int:
    """Every minute, with the switch off too: the reminder before the visit (the admin's number), and requests nobody answered before their time."""
    from . import shop_book_more as X, shop_tables as TB, shop_wait as W
    from .shop_times import TIMES
    now = M.now_ms(); n = 0; R = S.ShopBooking; stores: dict = {}
    for i, sid, at in db.execute(select(R.id, R.store_id, R.from_at).where(R.state == "yes", R.from_at > now, R.from_at <= now + TIMES["bookRemindMin"][2] * B.MIN, R.data["remind"].as_boolean().is_(True), R.data["reminded"].as_string().is_(None)).order_by(R.from_at).limit(5000)).all():
        if sid not in stores: x = db.get(S.ShopStore, sid); stores[sid] = (x.name, _ahead(db, x) * B.MIN)
        name, lead = stores[sid]
        if at > now + lead or not (r := db.scalar(select(R).where(R.id == i, R.state == "yes", R.from_at == at).with_for_update(skip_locked=True).execution_options(populate_existing=True))): continue
        d = r.data or {}
        if d.get("remind") and not d.get("reminded") and r.state_at < r.from_at - lead: tell(db, r.user_id, f"Your booking at {name}", f"{r.what}, {when(r.from_at)}", "HomeBooking" if d.get("home") else "ShopBookings", r.id); r.data = {**d, "reminded": now}; n += 1
    for r in db.scalars(select(R).where(R.state == "asked", R.from_at <= now).with_for_update(skip_locked=True).limit(500)).all():
        r.state, r.state_at, r.why, r.code = "cancelled", now, "The store didn't answer in time", None; home = bool((r.data or {}).get("home")); tell(db, r.user_id, "Your booking ended", r.why, "HomeBooking" if home else "ShopBookings", r.id); n += 1
        if home: from .home_services import after; after(db, r, "cancelled", True)
        else: X.note(r, "cancelled", "clock"); X.ended(db, r, "clock"); TB.on_move(db, r, "cancelled")
    db.commit(); n += X.sweep(db) + TB.sweep(db) + W.sweep(db)
    from .home_more import sweep as homes
    return n + homes(db)
