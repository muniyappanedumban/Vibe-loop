"""Tables of a restaurant (owner's list, 27 Dec: section 35). Tables store_tables and table_takes. Switch tablePlan under shop and shopBookings, OFF.

A store that drew its tables gives real tables to its bookings: the smallest free one that fits, tables put together when none is big enough, or the one that was asked for. One table never
has two at a time: everything that takes a table runs behind the lock of the store's row (shop_book._take, sit, move). A store without tables works as before.
  GET/PUT /shop/stores/{id}/tables {was, tables}        the drawing; joins are table numbers. was: the mark of the drawing that was changed, so two managers can't overwrite each other
  POST /shop/stores/{id}/tables/{tid}/state {state, until?, why?, move?}      open | blocked | repair; the bookings on it go to other free tables, and those that can't are named
  GET  /shop/stores/{id}/seating?at=                    every table now: free, kept, seated, blocked, repair; who sits there; today's bookings that have no table
  POST /shop/stores/{id}/seating/sit {key, people, tables?, minutes?} · /seating/{take}/left · /seating/move {take | booking, tables}
  GET  /shop/stores/{id}/booking/tables?service=&at=&people=      a customer: which tables are free then. Never who has the others
Who is at a table is read from the booking; people who walked in have no name here. Switched OFF: tables that are taken stay so until people leave; new bookings are counted as before."""
import hashlib, json
from datetime import datetime
from itertools import combinations
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .models_food import StoreTable as T, TableTake as K
from .ratelimit import write_limit
from .security import audit, current_user
from .shop_times import TIMES, rule

KEY = "tablePlan"; MARKS = ("family", "couple", "group", "private", "access", "outdoor"); KEEP = ("private", "access")      # KEEP: given away last when nobody asked for it
LIVE = ("kept", "seated"); MOST, TOGETHER = 300, 4
SA.PARTS.setdefault(KEY, ("Tables and floor plan", "A restaurant draws its tables. Bookings get a real table, and nobody else gets it at that time.", "Ways to buy"))
BASE["features"].setdefault(KEY, False); META[KEY] = ("core", "vibeloop15", "normal", [SA.MASTER, "shopBookings"])
TIMES.update({"tableOverMin": (60, 0, 360, "min", "A table still counts as taken after its time, while people sit there", "Tables")})
router = APIRouter(tags=["shop-tables"]); WRITE = write_limit("shop")


# ---------------------------------------------------------------- the sums (no database)
def shut(t, a: int) -> bool: return t.state in ("blocked", "repair") and (t.until is None or a < t.until)

def joined(ts: list) -> bool:
    """Do these tables stand together: each can be reached from the first over tables that may be joined?"""
    ids = {t.id: t for t in ts}; seen, todo = set(), [ts[0].id]
    while todo:
        i = todo.pop()
        if i in seen: continue
        seen.add(i); todo += [j for j in ids if j not in seen and (j in (ids[i].joins or []) or i in (ids[j].joins or []))]
    return len(seen) == len(ids)

def fits(t, people: int, marks=()) -> bool: return (t.least or 1) <= people <= t.seats and set(marks) <= set(t.marks or [])

def _spare(ts, marks) -> int: return sum(m not in marks for t in ts for m in KEEP if m in (t.marks or []))

def choose(ts: list, people: int, marks=()) -> list | None:
    """Of the free tables: the smallest that fits; if none, as few as possible put together, with the fewest empty seats. A private or an accessible table goes last when nobody asked for it."""
    one = [t for t in ts if fits(t, people, marks)]
    if one: return [min(one, key=lambda t: (_spare([t], marks), t.seats, t.no))]
    near = [t for t in ts if set(marks) <= set(t.marks or []) and (t.joins or any(t.id in (x.joins or []) for x in ts))]
    if len(near) > 40: near = sorted(near, key=lambda t: -t.seats)[:40]      # the search stays small in a very big hall
    for n in range(2, TOGETHER + 1 if len(near) <= 16 else 3):
        ok = [c for c in combinations(near, n) if sum(t.seats for t in c) >= people > max(t.seats for t in c) and joined(list(c))]
        if ok: return list(min(ok, key=lambda c: (_spare(c, marks), sum(t.seats for t in c), [t.no for t in c])))
    return None

class Room:
    """The tables of a store and when each is taken, for one stretch of time. takes: [(table id, from, until)]."""
    def __init__(self, ts: list, takes: list): self.ts, self.takes = ts, list(takes)
    def free(self, a: int, b: int) -> list:
        gone = {i for i, x, y in self.takes if x < b and y > a}; return [t for t in self.ts if t.id not in gone and not shut(t, a)]
    def pick(self, a: int, b: int, people: int, marks=(), table: str | None = None) -> list | None:
        ts = self.free(a, b)
        if table: return [t for t in ts if t.id == table and people <= t.seats] or None      # asked for by name: also when it is a bit big
        return choose(ts, people, marks)
    def left(self, a: int, b: int, people: int, marks=(), table: str | None = None) -> int:
        """How many more parties of this size get a table then; tables put together count as one."""
        if table: return int(bool(self.pick(a, b, people, marks, table)))
        ts = self.free(a, b); return sum(fits(t, people, marks) for t in ts) or int(bool(choose(ts, people, marks)))


# ---------------------------------------------------------------- reading
def on(db: Session, s: S.ShopStore) -> bool:
    """For the store, whoever asks: two customers must never be counted in two ways."""
    return B.on(db, db.get(M.User, s.owner_id), KEY, s)

def tables(db: Session, sid: str) -> list[T]: return list(db.scalars(select(T).where(T.store_id == sid, T.state != "gone").order_by(T.floor, T.no)))
def ends(k: K, now: int, over: int) -> int:
    """Until when it counts as taken. People who still sit there after their time: a little longer, at most the admin's minutes."""
    return max(k.until_at, min(now + 10 * B.MIN, k.until_at + over * B.MIN)) if k.state == "seated" else k.until_at

def loose(db: Session, sid: str, a: int, b: int, but: str | None = None) -> list[S.ShopBooking]:
    """Bookings of that time without a table: made before the tables were drawn, or while the switch was off."""
    R = S.ShopBooking; from .shop_book import LIVE as OPEN
    has = select(K.id).where(K.booking_id == R.id, K.state.in_(LIVE)).exists()
    q = select(R).where(R.store_id == sid, R.state.in_(OPEN), R.from_at < b, R.from_at > a - B.DAY, func.coalesce(R.until_at, R.from_at) > a, ~has).order_by(R.from_at, R.id)
    return [r for r in db.scalars(q.where(R.id != but) if but else q) if not (r.data or {}).get("home")]

def asked(r: S.ShopBooking) -> tuple[list, str | None]: d = r.data or {}; return d.get("marks") or [], d.get("table")

def room(db: Session, s: S.ShopStore, a: int, b: int, but: str | None = None, but_take: tuple = ()) -> Room | None:
    """None: this store has no tables, or the part is off. Bookings without a table hold the one they would get."""
    if not on(db, s) or not (ts := tables(db, s.id)): return None
    now = M.now_ms(); over = rule(db, "tableOverMin", s) or 0
    q = select(K).where(K.store_id == s.id, K.state.in_(LIVE), K.from_at < b, K.until_at > a - (over + 10) * B.MIN)
    out = Room(ts, [(k.table_id, k.from_at, ends(k, now, over)) for k in db.scalars(q) if k.id not in but_take and not (but and k.booking_id == but)])
    for r in loose(db, s.id, a, b, but):
        marks, t = asked(r); x, y = r.from_at, r.until_at or r.from_at + B.HOUR; got = out.pick(x, y, r.people, marks, t) or out.pick(x, y, r.people)
        out.takes += [(g.id, x, y) for g in got or []]
    return out


# ---------------------------------------------------------------- taking and letting go. The caller holds the store's row
def keep(db: Session, s: S.ShopStore, ts: list, a: int, b: int, people: int, booking: str | None = None, state: str = "kept", **note) -> list[K]:
    now = M.now_ms(); out = [K(store_id=s.id, table_id=t.id, booking_id=booking, from_at=a, until_at=b, people=people, state=state, sat_at=now if state == "seated" else None, steps=[{"to": state, "at": now, **note}]) for t in ts]
    db.add_all(out); db.flush(); return out

def of(db: Session, booking: str) -> list[K]: return list(db.scalars(select(K).where(K.booking_id == booking, K.state.in_(LIVE)).order_by(K.id)))
def group(db: Session, k: K) -> list[K]:
    """The other tables of the same people."""
    if k.booking_id: return of(db, k.booking_id)
    g = ((k.steps or [{}])[0]).get("g"); return [x for x in db.scalars(select(K).where(K.store_id == k.store_id, K.booking_id.is_(None), K.from_at == k.from_at, K.state.in_(LIVE))) if x.id == k.id or (g and ((x.steps or [{}])[0]).get("g") == g)]

def step(k: K, to: str, **more) -> None: k.state = to; k.steps = [*(k.steps or []), {"to": to, "at": M.now_ms(), **more}]
def let_go(db: Session, ks: list[K]) -> None:
    now = M.now_ms()
    for k in ks:
        if k.state == "seated": k.left_at = now
        step(k, "over")
    db.flush()

def adopt(db: Session, s: S.ShopStore, a: int, b: int, but: str | None = None) -> int:
    """Gives the bookings that have no table the best free one; how many still have none."""
    n = 0
    for r in loose(db, s.id, a, b, but):
        rm = room(db, s, r.from_at, r.until_at or r.from_at + B.HOUR, r.id); marks, t = asked(r); y = r.until_at or r.from_at + B.HOUR
        got = rm and (rm.pick(r.from_at, y, r.people, marks, t) or rm.pick(r.from_at, y, r.people))
        if got: keep(db, s, got, r.from_at, y, r.people, r.id)
        else: n += 1
    return n

def give(db: Session, s: S.ShopStore, r: S.ShopBooking) -> None:
    """A booking's table for its time (shop_book.book and change). Nothing for a store without tables."""
    let_go(db, of(db, r.id)); adopt(db, s, r.from_at, r.until_at, r.id); rm = room(db, s, r.from_at, r.until_at, r.id)
    if rm is None: return
    marks, t = asked(r); got = rm.pick(r.from_at, r.until_at, r.people, marks, t)
    if not got: raise HTTPException(409, "No table is free for you at this time. Choose another one")
    keep(db, s, got, r.from_at, r.until_at, r.people, r.id)

def on_move(db: Session, r: S.ShopBooking, to: str) -> None:
    """The booking went on (shop_book.move, its clock): came = they sit, everything that ends it = the table is free again."""
    ks = of(db, r.id)
    if to == "came":
        for k in ks:
            if k.state == "kept": k.sat_at = M.now_ms(); step(k, "seated")
    elif to in ("no", "cancelled", "missed"): let_go(db, ks)


# ---------------------------------------------------------------- the drawing
def mark(ts: list[T]) -> str:
    return hashlib.sha256(json.dumps([[t.id, t.floor, t.area, t.no, t.seats, t.least, t.marks, t.joins, t.x, t.y, t.w, t.h] for t in sorted(ts, key=lambda t: t.id)], sort_keys=True).encode()).hexdigest()[:16]

def pic(t, names: dict[str, str], at: int | None = None) -> dict:
    s = shut(t, at or M.now_ms())
    return {"id": t.id, "no": t.no, "floor": t.floor, "area": t.area, "seats": t.seats, "least": t.least, "marks": t.marks or [], "joins": sorted(names[j] for j in t.joins or [] if j in names), "x": t.x, "y": t.y, "w": t.w, "h": t.h,
            "state": t.state if s else "open", "until": t.until if s else None, "why": t.why if s else ""}

def drawing(db: Session, s: S.ShopStore, role: str | None) -> dict:
    ts = tables(db, s.id); names = {t.id: t.no for t in ts}
    return {"store": {"id": s.id, "name": s.name}, "tables": [pic(t, names) for t in ts], "seats": sum(t.seats for t in ts), "mark": mark(ts), "canEdit": role in ("owner", "manager"), "marks": list(MARKS)}

def mine(db: Session, u: M.User, sid: str, role="orders", lock: bool = False, stay: bool = False) -> S.ShopStore:
    """stay: what already sits at a table can always be finished, with the switch off too."""
    s = B.store_of(db, u, sid[:40], role, lock=lock)
    if not stay and not B.on(db, u, KEY, s): raise HTTPException(404, "Not available")
    return s

@router.get("/shop/stores/{sid}/tables")
def get_tables(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): s = mine(db, u, sid); return drawing(db, s, B.role_in(db, u, s))


class TableIn(BaseModel):
    id: str | None = Field(None, max_length=40); no: str = Field(min_length=1, max_length=8, pattern=r"^\S(.*\S)?$"); floor: str = Field("", max_length=40); area: str = Field("", max_length=40)
    seats: int = Field(ge=1, le=100); least: int = Field(1, ge=1, le=100); marks: list[Literal["family", "couple", "group", "private", "access", "outdoor"]] = Field(default_factory=list, max_length=6); joins: list[str] = Field(default_factory=list, max_length=12)
    x: int = Field(0, ge=0, le=99); y: int = Field(0, ge=0, le=99); w: int = Field(10, ge=2, le=100); h: int = Field(10, ge=2, le=100)

class DrawIn(BaseModel): was: str = Field(max_length=16); tables: list[TableIn] = Field(max_length=MOST)

def write(db: Session, s: S.ShopStore, rows: list[TableIn]) -> int:
    """The whole drawing at once; the caller holds the store's row. A table with people on it or booked can't go or get too small. Returns the bookings that still have no table."""
    from .routes_meetings import check_words
    from .shop_book import when
    old = {t.id: t for t in tables(db, s.id)}; now = M.now_ms()
    if len({r.no.lower() for r in rows}) != len(rows): raise HTTPException(400, "Two tables have the same number")
    if any(r.id and r.id not in old for r in rows) or len({r.id for r in rows if r.id}) != sum(bool(r.id) for r in rows): raise HTTPException(409, "The drawing was changed meanwhile. Open it again")
    for r in rows:
        if r.least > r.seats: raise HTTPException(400, f"Table {r.no}: the fewest people are more than its seats")
        if r.x + r.w > 100 or r.y + r.h > 100: raise HTTPException(400, f"Table {r.no} is outside the floor")
    check_words(loose=tuple({w for r in rows for w in (r.no, r.floor.strip(), r.area.strip()) if w}))
    busy = list(db.scalars(select(K).where(K.store_id == s.id, K.state.in_(LIVE), or_(K.until_at > now, K.state == "seated")).order_by(K.from_at))); stay = {r.id for r in rows if r.id}; seats = {r.id: r.seats for r in rows if r.id}
    for k in busy:
        if k.table_id not in stay: raise HTTPException(409, f"Table {old[k.table_id].no if k.table_id in old else ''} is taken: {when(k.from_at)}. Move them to another table first")
    sets: dict = {}
    for k in busy: sets.setdefault(k.booking_id or ((k.steps or [{}])[0]).get("g") or k.id, []).append(k)
    for ks in sets.values():
        if sum(seats[k.table_id] for k in ks) < ks[0].people <= sum(old[k.table_id].seats for k in ks): raise HTTPException(409, f"Table {old[ks[0].table_id].no} is booked for {ks[0].people} people: {when(ks[0].from_at)}. Move them first")
    for t in old.values():
        if t.id not in stay: t.state = "gone"; t.joins = []; t.why = ""
    for i, t in enumerate(t for t in old.values() if t.id in stay): t.no = f"~{i}"      # numbers may be swapped in one go
    db.flush(); made = []
    for r in rows:
        t = old.get(r.id) if r.id else T(store_id=s.id, no=r.no, seats=r.seats)
        t.no, t.floor, t.area, t.seats, t.least, t.marks, t.x, t.y, t.w, t.h = r.no, r.floor.strip(), r.area.strip(), r.seats, r.least, [m for m in MARKS if m in r.marks], r.x, r.y, r.w, r.h
        if not r.id: db.add(t)
        made.append(t)
    db.flush(); by = {t.no.lower(): t for t in made}
    for t, r in zip(made, rows):
        js = {j.strip().lower() for j in r.joins} - {t.no.lower()}
        if bad := [j for j in js if j not in by]: raise HTTPException(400, f"Table {r.no} is joined to {bad[0]}, which isn't there")
        if any(by[j].floor != t.floor for j in js): raise HTTPException(400, f"Table {r.no} can only be joined to a table on the same floor")
        t.joins = sorted(by[j].id for j in js)
    db.flush(); return adopt(db, s, now, now + 200 * B.DAY)

@router.put("/shop/stores/{sid}/tables")
def put_tables(sid: str, b: DrawIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = mine(db, u, sid, "manager", lock=True)
    if b.was != mark(tables(db, s.id)): raise HTTPException(409, "Somebody changed the drawing meanwhile. Open it again")
    n = write(db, s, b.tables); audit(db, u.handle, "shop.tables.save", f"{s.id}: {len(b.tables)} tables"); _next(db, s); db.commit(); return {**drawing(db, s, B.role_in(db, u, s)), "noTable": n}


class StateIn(BaseModel): state: Literal["open", "blocked", "repair"]; until: int | None = None; why: str = Field("", max_length=200); move: bool = True

def set_state(db: Session, s: S.ShopStore, t: T, state: str, until: int | None, why: str, move: bool = True) -> list[dict]:
    """Closes or opens one table. Returns the bookings that stand on it and found no other table."""
    from .routes_meetings import check_words
    now = M.now_ms(); why = why.strip()
    if state != "open" and until is not None and not now < until <= now + 366 * B.DAY: raise HTTPException(400, "Choose an end in the coming year, or none")
    if why: check_words(loose=(why,))
    t.state, t.until, t.why = state, until if state != "open" else None, why if state != "open" else ""; db.flush(); out = []
    if state == "open": return out
    q = select(K).where(K.table_id == t.id, K.state == "kept", K.until_at > now, *([K.from_at < until] if until else [])).order_by(K.from_at)
    for k in list(db.scalars(q)):
        if k.state != "kept": continue
        ks = group(db, k); rm = room(db, s, k.from_at, k.until_at, k.booking_id, tuple(x.id for x in ks)); r = db.get(S.ShopBooking, k.booking_id) if k.booking_id else None; got = rm and move and (rm.pick(k.from_at, k.until_at, k.people, asked(r)[0] if r else ()) or rm.pick(k.from_at, k.until_at, k.people))
        if got: _swap(db, s, ks, got)
        elif r: out.append({"booking": r.id, "at": r.from_at, "people": r.people})
    return out

@router.post("/shop/stores/{sid}/tables/{tid}/state")
def put_state(sid: str, tid: str, b: StateIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = mine(db, u, sid, lock=True); t = db.get(T, tid[:40])
    if not t or t.store_id != s.id or t.state == "gone": raise HTTPException(404, "Not found")
    stuck = set_state(db, s, t, b.state, b.until, b.why, b.move); audit(db, u.handle, "shop.tables.state", f"{t.id} {b.state}"); _next(db, s); db.commit(); return {**drawing(db, s, B.role_in(db, u, s)), "stuck": stuck}


# ---------------------------------------------------------------- who sits where
def _next(db: Session, s: S.ShopStore) -> None:
    from .shop_wait import serve
    serve(db, s)

def _swap(db: Session, s: S.ShopStore, ks: list[K], to: list[T]) -> list[K]:
    """The same people at other tables, from now on. Both sides stay in the list, so the time at each table is known."""
    now = M.now_ms(); k = ks[0]; seated = k.state == "seated"; first = (k.steps or [{}])[0]; a, sat = (now, k.sat_at) if seated else (k.from_at, None); note = {x: first[x] for x in ("g", "wait", "key") if x in first}
    for x in ks: step(x, "over", moved=True)      # moved: this isn't the end of a visit, so it doesn't count as one
    db.flush(); out = keep(db, s, to, a, max(k.until_at, a + 10 * B.MIN), k.people, k.booking_id, "seated" if seated else "kept", moved=True, **note)
    for x in out: x.sat_at = sat
    db.flush(); return out

def seating(db: Session, s: S.ShopStore, u: M.User, at: int | None = None) -> dict:
    from .leaving import gone_for
    now = M.now_ms(); at = at or now; over = rule(db, "tableOverMin", s) or 0; ts = tables(db, s.id); names = {t.id: t.no for t in ts}
    ks = list(db.scalars(select(K).where(K.store_id == s.id, K.state.in_(LIVE), K.from_at < at + B.DAY, K.until_at > at - B.DAY).order_by(K.from_at))); rs = {r.id: r for r in db.scalars(select(S.ShopBooking).where(S.ShopBooking.id.in_({k.booking_id for k in ks if k.booking_id})))}
    ps = {p.id: p for p in db.scalars(select(M.User).where(M.User.id.in_({r.user_id for r in rs.values() if r.user_id})))}
    def who(k: K) -> dict:
        r = rs.get(k.booking_id); c = ps.get(r.user_id) if r else None; f = (k.steps or [{}])[0]
        return {"take": k.id, "booking": k.booking_id, "name": (c.name or c.handle) if c and not gone_for(u, c) else None, "walkIn": not k.booking_id and not f.get("wait"), "wait": f.get("wait"), "people": k.people, "from": k.from_at, "until": k.until_at, "satAt": k.sat_at, "state": k.state, "with": sorted(names[x.table_id] for x in ks if x.table_id != k.table_id and x.table_id in names and ((k.booking_id and x.booking_id == k.booking_id) or (f.get("g") and ((x.steps or [{}])[0]).get("g") == f["g"])))}
    out = []
    for t in ts:
        mine_ = [k for k in ks if k.table_id == t.id]; here = next((k for k in mine_ if k.state == "seated" and at == now or k.from_at <= at < ends(k, now, over)), None); nxt = next((k for k in mine_ if k.from_at > at), None); p = pic(t, names, at)
        out.append({**p, "now": here.state if here else p["state"] if p["state"] != "open" else "free", "who": who(here) if here else None, "next": who(nxt) if nxt else None})
    day = datetime.fromtimestamp(at / 1000, B.IST).replace(hour=0, minute=0, second=0, microsecond=0); a = int(day.timestamp() * 1000)
    return {"store": {"id": s.id, "name": s.name}, "at": at, "on": on(db, s), "tables": out, "free": sum(x["now"] == "free" for x in out), "seated": sum(x["now"] == "seated" for x in out), "noTable": [{"id": r.id, "at": r.from_at, "people": r.people, "what": r.what} for r in loose(db, s.id, max(a, now - B.HOUR), a + B.DAY)] if ts else []}

@router.get("/shop/stores/{sid}/seating")
def get_seating(sid: str, at: int | None = Query(None, gt=0), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = mine(db, u, sid, stay=True)
    if not B.on(db, u, KEY, s) and not db.scalar(select(K.id).where(K.store_id == s.id, K.state == "seated").limit(1)): raise HTTPException(404, "Not available")
    return seating(db, s, u, at)

def stay_min(s: S.ShopStore) -> int:
    """How long people usually keep a table: the store's first service."""
    from .shop_book import offer
    v = offer(s)["services"]; return max(15, v[0]["minutes"]) if v else 60

def _these(db: Session, s: S.ShopStore, ids: list[str], people: int, a: int, b: int, rm: Room) -> list[T]:
    ts = [t for t in rm.ts if t.id in set(ids)]
    if len(ts) != len(set(ids)): raise HTTPException(404, "This table isn't there")
    ok = {t.id for t in rm.free(a, b)}
    if bad := next((t for t in ts if t.id not in ok), None): raise HTTPException(409, f"Table {bad.no} is not free for this time")
    if len(ts) > 1 and not joined(ts): raise HTTPException(409, "These tables can't be put together")
    if sum(t.seats for t in ts) < people: raise HTTPException(409, f"There are {sum(t.seats for t in ts)} seats for {people} people")
    return ts

class SitIn(BaseModel): key: str = Field(pattern=r"^[\w-]{8,60}$"); people: int = Field(ge=1, le=100); tables: list[str] = Field(default_factory=list, max_length=TOGETHER); minutes: int | None = Field(None, ge=10, le=720)

@router.post("/shop/stores/{sid}/seating/sit")
def sit(sid: str, b: SitIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """People who walked in. The same key again changes nothing."""
    s = mine(db, u, sid, lock=True); now = M.now_ms(); end = now + (b.minutes or stay_min(s)) * B.MIN
    if any(((k.steps or [{}])[0]).get("key") == b.key for k in db.scalars(select(K).where(K.store_id == s.id, K.booking_id.is_(None), K.at > now - B.DAY))): return seating(db, s, u)
    adopt(db, s, now, end); rm = room(db, s, now, end)
    if rm is None: raise HTTPException(409, "Draw your tables first")
    got = _these(db, s, b.tables, b.people, now, end, rm) if b.tables else rm.pick(now, end, b.people)
    if not got: raise HTTPException(409, "No table is free for so many people and so long. Try fewer minutes, or the waiting list")
    keep(db, s, got, now, end, b.people, None, "seated", key=b.key, g=b.key); audit(db, u.handle, "shop.tables.sit", s.id); db.commit(); return seating(db, s, u)

def _take(db: Session, s: S.ShopStore, kid: str) -> list[K]:
    k = db.get(K, kid[:40])
    if not k or k.store_id != s.id: raise HTTPException(404, "Not found")
    return group(db, k) if k.state in LIVE else []

@router.post("/shop/stores/{sid}/seating/{take}/left")
def left(sid: str, take: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """They went: the table is free at once, and who waits hears it. Pressed twice: the same answer."""
    s = mine(db, u, sid, lock=True, stay=True); ks = _take(db, s, take)
    if ks and ks[0].state != "seated": raise HTTPException(409, "Nobody sits here yet")
    let_go(db, ks); audit(db, u.handle, "shop.tables.left", s.id); _next(db, s); db.commit(); return seating(db, s, u)

class GoIn(BaseModel): take: str | None = Field(None, max_length=40); booking: str | None = Field(None, max_length=40); tables: list[str] = Field(min_length=1, max_length=TOGETHER)

def go(db: Session, s: S.ShopStore, take: str | None, booking: str | None, ids: list[str]) -> None:
    from .shop_book import LIVE as OPEN, tell, when
    now = M.now_ms(); r = db.get(S.ShopBooking, booking[:40]) if booking else None; ks = _take(db, s, take) if take else of(db, r.id) if r and r.store_id == s.id else []
    if not ks and not (r and r.store_id == s.id and r.state in OPEN and not (r.data or {}).get("home")): raise HTTPException(404, "Not found")
    a, b, n = (now if ks[0].state == "seated" else ks[0].from_at, max(ks[0].until_at, now + 10 * B.MIN), ks[0].people) if ks else (r.from_at, r.until_at or r.from_at + B.HOUR, r.people)
    r = r or (db.get(S.ShopBooking, ks[0].booking_id) if ks and ks[0].booking_id else None); rm = room(db, s, a, b, r.id if r else None, tuple(k.id for k in ks))
    if rm is None: raise HTTPException(409, "Draw your tables first")
    ts = _these(db, s, ids, n, a, b, rm)
    if {t.id for t in ts} == {k.table_id for k in ks}: return
    if ks: _swap(db, s, ks, ts)
    else: keep(db, s, ts, a, b, n, r.id)
    if r and r.state == "yes" and r.user_id: tell(db, r.user_id, f"Your table at {s.name}", f"Table {', '.join(t.no for t in ts)}, {when(r.from_at)}", "ShopBookings", r.id)

@router.post("/shop/stores/{sid}/seating/move")
def move(sid: str, b: GoIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """A booking, or people who sit already, at another table."""
    if bool(b.take) == bool(b.booking): raise HTTPException(422, "Say who moves")
    s = mine(db, u, sid, lock=True, stay=True); go(db, s, b.take, b.booking, b.tables); audit(db, u.handle, "shop.tables.move", f"{s.id} {b.booking or b.take}"); _next(db, s); db.commit(); return seating(db, s, u)


# ---------------------------------------------------------------- the customer
def named(db: Session, booking: str) -> dict | None:
    """The table of a booking, for its customer and its store."""
    ks = of(db, booking); ts = [t for k in ks if (t := db.get(T, k.table_id))]
    return {"no": ", ".join(sorted(t.no for t in ts)), "floor": ts[0].floor, "area": ts[0].area, "marks": sorted({m for t in ts for m in t.marks or []}), "take": ks[0].id} if ts else None

@router.get("/shop/stores/{sid}/booking/tables")
def free_tables(sid: str, service: str = Query(max_length=12), at: int = Query(gt=0), people: int = Query(1, ge=1, le=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .shop_book import PART, _service, store_for
    s = store_for(db, u, sid, PART); x = _service(s, service); b = at + x["minutes"] * B.MIN; rm = room(db, s, at, b) if B.on(db, u, KEY, s) else None
    if rm is None: return {"items": []}
    ok = {t.id for t in rm.free(at, b)}      # blocked, booked or broken: for a customer all of it is "not free"
    return {"items": [{**{k: v for k, v in pic(t, {}).items() if k not in ("joins", "state", "until", "why")}, "free": t.id in ok, "fits": people <= t.seats} for t in rm.ts]}


def sweep(db: Session) -> int:
    """Every minute, with the switch off too: kept tables whose time is over, and people nobody marked as gone after the admin's minutes. left_at stays empty then: nobody knows when they left."""
    now = M.now_ms(); n = 0; over = {}
    for k in db.scalars(select(K).where(K.state.in_(LIVE), K.until_at <= now).order_by(K.until_at).limit(2000).with_for_update(skip_locked=True)).all():
        if k.store_id not in over: over[k.store_id] = rule(db, "tableOverMin", db.get(S.ShopStore, k.store_id)) or 0
        if k.state == "kept" or k.until_at + over[k.store_id] * B.MIN <= now: step(k, "over", clock=True); n += 1
    db.commit(); return n


# ---------------------------------------------------------------- the desk of our staff
ST = S.ShopStore
@SA.desk("tables", "Tables", area="shop_stores", group="Sellers", part=KEY)
def desk(db: Session, a: M.User, q: SA.Ask) -> dict:
    n = select(T.store_id, func.count().label("n"), func.sum(T.seats).label("seats"), func.count().filter(T.state != "open", or_(T.until.is_(None), T.until > M.now_ms())).label("shut")).where(T.state != "gone").group_by(T.store_id).subquery()
    s = select(ST, n.c.n, n.c.seats, n.c.shut).outerjoin(n, n.c.store_id == ST.id).where(ST.state.in_(("open", "paused")), ST.settings["booking"]["on"].as_boolean().is_(True)).order_by(ST.name, ST.id)
    if (w := q.where.sql(ST.state_code, ST.district)) is not None: s = s.where(w)
    if q.state: s = s.where(ST.state_code == q.state)
    if q.district: s = s.where(ST.district == q.district)
    if q.q: s = s.where(ST.name.icontains(q.q, autoescape=True) | (ST.id == q.q))
    off = int(q.after) if q.after.isdigit() else 0; rows = db.execute(s.offset(off).limit(q.limit + 1)).all()
    return {"head": ["Store", "Town", "Tables", "Seats", "Blocked or in repair"], "rows": [{"id": x.id, "cells": [x.name, x.town, c or 0, int(e or 0), z or 0]} for x, c, e, z in rows[:q.limit]], "next": str(off + q.limit) if len(rows) > q.limit else None}

F_ = [("no", "Table number", "text"), ("floor", "Floor", "text"), ("area", "Area", "text"), ("seats", "Seats", "number"), ("least", "Fewest people", "number"), ("marks", "Marks: family, couple, group, private, access, outdoor", "text"), ("joins", "May be joined with these numbers", "text")]
@SA.one("tables")
def desk_one(db: Session, a: M.User, rid: str) -> dict | None:
    s = db.get(ST, rid)
    if not s: return None
    d = drawing(db, s, "owner"); no = {"key": "no", "name": "Table number", "kind": "text", "value": None, "must": True}; fs = [{"key": k, "name": n, "kind": t, "value": None, **({"must": True} if k in ("no", "seats") else {})} for k, n, t in F_]
    return {"title": s.name, "tags": ["On" if on(db, s) else "Off"], "place": {"state": s.state_code, "district": s.district}, "facts": [["Tables", "", len(d["tables"])], ["Seats", "", d["seats"]]],
            "table": {"head": ["Table", "Floor", "Area", "Seats", "Marks", "Joined with", "State"], "rows": [[t["no"], t["floor"], t["area"], f"{t['least']} to {t['seats']}", ", ".join(t["marks"]), ", ".join(t["joins"]), t["state"] + (f": {t['why']}" if t["why"] else "")] for t in d["tables"]]},
            "actions": [{"key": "add", "name": "Add a table", "fields": fs}, *([{"key": "change", "name": "Change a table", "note": "What stays empty stays as it is", "fields": [{**f, "must": f["key"] == "no"} for f in fs]}, {"key": "gone", "name": "Take a table away", "fields": [no]},
                        {"key": "block", "name": "Block a table", "fields": [no, {"key": "how", "name": "Why", "kind": "choice", "choices": [["blocked", "Blocked"], ["repair", "In repair"]], "value": "blocked"}, {"key": "hours", "name": "For how many hours (empty: until opened)", "kind": "number", "value": None}]}, {"key": "open", "name": "Open a table again", "fields": [no]}] if d["tables"] else [])]}

@SA.act("tables")
def desk_act(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    from pydantic import ValidationError
    s = db.get(ST, rid, with_for_update=True, populate_existing=True); ts = tables(db, s.id); names = {t.id: t.no for t in ts}; no = str(v.get("no") or "").strip(); t = next((t for t in ts if t.no.lower() == no.lower()), None); had = {x.id: {k: y for k, y in pic(x, names).items() if k in TableIn.model_fields} for x in ts}
    if action != "add" and not t: raise HTTPException(404, "This table isn't there")
    if action in ("block", "open"):
        h = v.get("hours")
        if h not in (None, "") and (isinstance(h, bool) or not isinstance(h, int) or not 1 <= h <= 8760): raise HTTPException(422, "Hours: 1 to 8760")
        stuck = set_state(db, s, t, "open" if action == "open" else "repair" if v.get("how") == "repair" else "blocked", M.now_ms() + h * B.HOUR if action == "block" and h else None, "" if action == "open" else "LoopVib staff"); _next(db, s)
        return {"said": f"Saved. {len(stuck)} bookings need another table" if stuck else "Saved"}
    if action == "gone": had.pop(t.id); [x.update(joins=[j for j in x["joins"] if j != t.no]) for x in had.values()]
    else:
        got = {k: ([y.strip() for y in str(v[k]).split(",") if y.strip()] if k in ("marks", "joins") else v[k] if kind == "number" else str(v[k]).strip()) for k, _, kind in F_ if v.get(k) not in (None, "")}
        if action == "add":
            if t: raise HTTPException(409, "This number is there already")
            k = len(ts); had["new"] = {"x": (k % 7) * 14, "y": (k // 7 % 7) * 14, "least": 1, **got}      # beside the others, until somebody moves it on the drawing
        else: had[t.id] = {**had[t.id], **got}
    try: rows = [TableIn(**x) for x in had.values()]
    except ValidationError as e: raise HTTPException(422, f"Look at {e.errors()[0]['loc'][0]} again") from None
    if len(rows) > MOST: raise HTTPException(422, f"At most {MOST} tables")
    n = write(db, s, rows); return {"said": f"Saved. {n} bookings have no table" if n else "Saved"}
