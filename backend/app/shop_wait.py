"""The waiting list of a restaurant (owner's list, 27 Dec: section 36). Table store_waits. Switch tableWait under tablePlan, OFF; the store turns its list on (settings["booking"]["wait"]).

  GET  /shop/stores/{id}/wait/look?people=        is the list open, how many are before me, about how long
  POST /shop/stores/{id}/wait {key, people, marks?, note?}      stand in line, once for each store; the same key again gives the same place
  GET  /shop/waits · POST /shop/waits/{id}/{yes|no|leave}       my places; the answer to an offered table
  GET  /shop/stores/{id}/wait/list · POST …/wait/add {key, name, people} · POST …/wait/{wid}/{offer|seat|no}      the store
waiting → offered (a table is kept for the admin's minutes) → seated | late (no answer, or didn't come) | left (the person) | no (the store, or it closed).
The table goes to the first in line it fits. The time to wait is worked out from how long people really sat at this store; with too few visits it is not known, and then that is said.
Switched OFF: nobody new; who stands in line is still served."""
from statistics import median
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_tables as TB
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .models_food import StoreTable as T, StoreWait as W, TableTake as K
from .ratelimit import write_limit
from .security import audit, current_user
from .shop_print import store_for, tell
from .shop_times import TIMES, rule

KEY = "tableWait"; OPEN = ("waiting", "offered"); KNOWN = 5      # so many real visits before a time is said
SA.PARTS.setdefault(KEY, ("Waiting list for a table", "When a restaurant is full, people stand in line in the app and hear when their table is free.", "Ways to buy"))
BASE["features"].setdefault(KEY, False); META[KEY] = ("core", "vibeloop15", "normal", [SA.MASTER, "shopBookings", TB.KEY])
TIMES.update({"waitOfferMin": (5, 1, 60, "min", "Waiting list: time to answer when a table is free", "Tables"), "waitComeMin": (15, 1, 120, "min", "Waiting list: time to come after the yes", "Tables"), "waitMost": (30, 1, 300, "count", "Waiting list: most parties in line", "Tables")})
router = APIRouter(tags=["shop-wait"]); WRITE = write_limit("shop"); ROUTE = "ShopWait"


# ---------------------------------------------------------------- the sums (no database)
def about(ts: list, ends: dict[str, int], sat: list[tuple[int, int]], ahead: list[int], people: int, now: int) -> int | None:
    """Minutes until these people get a table, in steps of 5; None: not known. ends: table -> when it is free (now or earlier: free already). sat: (people, minutes) of real visits.
    Everybody in front gets the table that fits them and is free first, and keeps it as long as people usually do."""
    def usual(n: int) -> float | None:
        near = [m for p, m in sat if abs(p - n) <= 2]; use = near if len(near) >= KNOWN else [m for _, m in sat]
        return median(use) if len(use) >= KNOWN else None
    if usual(people) is None: return None
    at = dict(ends)
    for n in [*ahead, people]:
        ok = [t for t in ts if n <= t.seats]      # tables that are put together: too uncertain for a time
        if not ok:
            if n == people: return None
            continue
        t = min(ok, key=lambda t: (max(at.get(t.id, now), now), t.seats)); start = max(at.get(t.id, now), now); at[t.id] = start + round(usual(n) * B.MIN); last = start
    return -(-(last - now) // (5 * B.MIN)) * 5


# ---------------------------------------------------------------- reading
def set_on(s: S.ShopStore) -> bool: return ((s.settings or {}).get("booking") or {}).get("wait") is True
def line(db: Session, sid: str) -> list[W]: return list(db.scalars(select(W).where(W.store_id == sid, W.state.in_(OPEN)).order_by(W.at, W.id)))

def real(db: Session, sid: str) -> list[tuple[int, int]]:
    """How long people sat at this store in the last 60 days: only visits where both moments were pressed."""
    q = select(K.people, K.sat_at, K.left_at, K.steps).where(K.store_id == sid, K.state == "over", K.sat_at.isnot(None), K.left_at.isnot(None), K.at > M.now_ms() - 60 * B.DAY).order_by(K.at.desc()).limit(300)
    return [(p, (b - a) // B.MIN) for p, a, b, st in db.execute(q) if b - a >= 5 * B.MIN and not (st or [{}])[-1].get("moved")]

def wait_of(db: Session, s: S.ShopStore, people: int, before: list[int]) -> int | None:
    sat = real(db, s.id)
    if len(sat) < KNOWN: return None
    now = M.now_ms(); usual = round(median(m for _, m in sat)) * B.MIN; ts = [t for t in TB.tables(db, s.id) if not TB.shut(t, now)]; ends: dict = {}
    for k in db.scalars(select(K).where(K.store_id == s.id, K.state.in_(TB.LIVE), K.from_at < now + usual, K.until_at > now - 12 * B.HOUR)):
        e = max(k.sat_at + usual, now + 5 * B.MIN) if k.state == "seated" and k.sat_at else k.until_at; ends[k.table_id] = max(ends.get(k.table_id, 0), e)      # over the usual time: any moment now
    return about(ts, ends, sat, before, people, now)

def shape(db: Session, w: W, s: S.ShopStore, rows: list[W] | None = None, store: bool = False, me: M.User | None = None) -> dict:
    from .leaving import gone_for
    d = w.data or {}; out = {"id": w.id, "store": {"id": s.id, "name": s.name}, "people": w.people, "marks": d.get("marks") or [], "state": w.state, "at": w.at, "coming": d.get("yes") is True, "until": w.offer_until if w.state == "offered" else None, "why": d.get("why") or "", "table": None, "place": None, "about": None}
    if w.state in ("offered", "seated") and d.get("take") and (k := db.get(K, d["take"])): out["table"] = ", ".join(sorted(t.no for x in TB.group(db, k) if (t := db.get(T, x.table_id)))) or None
    if w.state == "waiting":
        rows = line(db, s.id) if rows is None else rows; before = [x for x in rows if x.state == "waiting" and (x.at, x.id) < (w.at, w.id)]; out |= {"place": len(before) + 1, "about": wait_of(db, s, w.people, [x.people for x in before])}
    if store: c = db.get(M.User, w.user_id) if w.user_id else None; out |= {"name": w.name or ((c.name or c.handle) if c and not gone_for(me, c) else None), "note": w.note, "inApp": bool(w.user_id)}
    return out


# ---------------------------------------------------------------- serving the line. The caller holds the store's row and commits
def _end(db: Session, w: W, state: str, why: str = "") -> None:
    """Out of the line: the kept table is free again, and what a walk-in was called goes at once."""
    k = db.get(K, (w.data or {}).get("take") or "")
    if k and state != "seated": TB.let_go(db, [x for x in TB.group(db, k) if x.state == "kept"])
    w.state, w.state_at, w.offer_until, w.name, w.note = state, M.now_ms(), None, "", ""; w.data = {**(w.data or {}), **({"why": why} if why else {})}; db.flush()

def offer_to(db: Session, s: S.ShopStore, w: W, rm: TB.Room) -> bool:
    now = M.now_ms(); end = now + TB.stay_min(s) * B.MIN; got = rm.pick(now, end, w.people, (w.data or {}).get("marks") or ())
    if not got: return False
    ks = TB.keep(db, s, got, now, end, w.people, None, "kept", wait=w.id, g=w.id); mins = rule(db, "waitOfferMin", s) or 5; rm.takes += [(t.id, now, end) for t in got]
    w.state, w.state_at, w.offer_until, w.table_id, w.data = "offered", now, now + mins * B.MIN, got[0].id, {**(w.data or {}), "take": ks[0].id}; db.flush()
    tell(db, w.user_id, f"Your table at {s.name} is free", f"Say yes within {mins} minutes, or the next in line gets it.", ROUTE, w.id); return True

def serve(db: Session, s: S.ShopStore) -> int:
    """Free tables go to the line, the first one in it that fits. Called whenever a table may have become free."""
    db.flush(); rows = [w for w in line(db, s.id) if w.state == "waiting"]
    if not rows or not B.open_now(s)["open"]: return 0
    now = M.now_ms(); rm = TB.room(db, s, now, now + TB.stay_min(s) * B.MIN)
    return sum(offer_to(db, s, w, rm) for w in rows) if rm else 0


# ---------------------------------------------------------------- the person
def _look(db: Session, u: M.User, sid: str) -> S.ShopStore:
    s = store_for(db, u, sid, "shopBookings")
    if not B.on(db, u, KEY, s) or not set_on(s) or not TB.on(db, s) or not TB.tables(db, s.id): raise HTTPException(404, "Not available at this store")
    return s

@router.get("/shop/stores/{sid}/wait/look")
def look(sid: str, people: int = Query(2, ge=1, le=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _look(db, u, sid); rows = line(db, s.id); mine = next((w for w in rows if w.user_id == u.id), None); before = [w for w in rows if w.state == "waiting"]
    return {"store": {"id": s.id, "name": s.name}, "open": B.open_now(s)["open"], "full": len(rows) >= (rule(db, "waitMost", s) or 30), "ahead": len(before), "about": wait_of(db, s, people, [w.people for w in before]), "answerMin": rule(db, "waitOfferMin", s), "most": max((t.seats for t in TB.tables(db, s.id)), default=0),
            "marks": sorted({m for t in TB.tables(db, s.id) for m in t.marks or []}), "mine": shape(db, mine, s, rows) if mine else None}

class WaitIn(BaseModel): key: str = Field(pattern=r"^[\w-]{8,30}$"); people: int = Field(ge=1, le=100); marks: list[Literal["family", "couple", "group", "private", "access", "outdoor"]] = Field(default_factory=list, max_length=6); note: str = Field("", max_length=200)

def _stand(db: Session, s: S.ShopStore, key: str, people: int, note: str, uid: str | None = None, name: str = "", marks: list = ()) -> W:
    from .routes_meetings import check_words
    if old := db.scalar(select(W).where(W.store_id == s.id, W.key == key)): return old
    if words := tuple(x for x in (note.strip(), name.strip()) if x): check_words(loose=words)
    if not B.open_now(s)["open"]: raise HTTPException(409, "The store is closed now")
    rows = line(db, s.id)
    if uid and (had := next((w for w in rows if w.user_id == uid), None)): return had      # one place for each person
    if len(rows) >= (rule(db, "waitMost", s) or 30): raise HTTPException(409, "The waiting list is full. Try again a little later")
    ts = TB.tables(db, s.id)
    if not TB.Room([t for t in ts if t.until or t.state == "open"], []).pick(2**60, 2**60 + 1, people, marks): raise HTTPException(409, "This store has no table like that for so many people")
    w = W(store_id=s.id, user_id=uid, key=key, people=people, note=note.strip(), name=name.strip(), data={"marks": list(marks)} if marks else {}); db.add(w); db.flush(); serve(db, s); return w

@router.post("/shop/stores/{sid}/wait")
def stand(sid: str, b: WaitIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from .routes_trust import assert_not_restricted
    assert_not_restricted(u); s = _look(db, u, sid)
    if s.owner_id == u.id: raise HTTPException(400, "That's your own store")
    db.get(S.ShopStore, s.id, with_for_update=True, populate_existing=True); w = _stand(db, s, f"{u.id}:{b.key}"[:80], b.people, b.note, u.id, marks=b.marks); audit(db, u.handle, "shop.wait.new", w.id); db.commit(); return shape(db, w, s)

@router.get("/shop/waits")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always there for who stands in line. What ended is shown for a day."""
    rows = db.scalars(select(W).where(W.user_id == u.id, W.state.in_(OPEN) | (W.state_at > M.now_ms() - B.DAY)).order_by(W.at.desc()).limit(20)).all(); return {"items": [shape(db, w, db.get(S.ShopStore, w.store_id)) for w in rows]}

def _locked(db: Session, wid: str, sid: str | None = None) -> tuple[W, S.ShopStore]:
    w = db.get(W, wid[:40])
    if not w or (sid and w.store_id != sid): raise HTTPException(404, "Not found")
    s = db.get(S.ShopStore, w.store_id, with_for_update=True, populate_existing=True); return db.get(W, w.id, with_for_update=True, populate_existing=True), s

@router.post("/shop/waits/{wid}/{step}")
def answer(wid: str, step: Literal["yes", "no", "leave"], u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    if (x := db.get(W, wid[:40])) is None or x.user_id != u.id: raise HTTPException(404, "Not found")
    w, s = _locked(db, wid); d = w.data or {}; now = M.now_ms()
    if step == "yes":
        if w.state == "offered" and d.get("yes") or w.state == "seated": return shape(db, w, s)
        if w.state != "offered" or (w.offer_until or 0) <= now: raise HTTPException(409, "This table is no longer kept for you")
        w.offer_until = now + (rule(db, "waitComeMin", s) or 15) * B.MIN; w.data = {**d, "yes": True}
        for i in B.people_of(db, s, "orders"): tell(db, i, "They are coming to their table", f"{w.people} people from the waiting list", "ShopStoreWaits", s.id)
    elif w.state in OPEN: _end(db, w, "left"); serve(db, s)
    audit(db, u.handle, f"shop.wait.{step}", w.id); db.commit(); return shape(db, w, s)


# ---------------------------------------------------------------- the store
def _store(db: Session, u: M.User, sid: str, lock: bool = False, stay: bool = True) -> S.ShopStore:
    s = B.store_of(db, u, sid[:40], "orders", lock=lock)
    if not (B.on(db, u, KEY, s) and set_on(s)) and not (stay and line(db, s.id)): raise HTTPException(404, "Not available")
    return s

def _list(db: Session, s: S.ShopStore, u: M.User) -> dict:
    rows = line(db, s.id); return {"store": {"id": s.id, "name": s.name}, "open": B.open_now(s)["open"], "items": [shape(db, w, s, rows, True, u) for w in rows]}

@router.get("/shop/stores/{sid}/wait/list")
def store_list(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _list(db, _store(db, u, sid), u)

class AddIn(BaseModel): key: str = Field(pattern=r"^[\w-]{8,30}$"); name: str = Field(min_length=1, max_length=60); people: int = Field(ge=1, le=100); note: str = Field("", max_length=200)

@router.post("/shop/stores/{sid}/wait/add")
def add(sid: str, b: AddIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Somebody at the door without the app: the store calls them by the name they gave, and it is emptied when they sit or go."""
    s = _store(db, u, sid, lock=True, stay=False); w = _stand(db, s, f"door:{b.key}", b.people, b.note, name=b.name); audit(db, u.handle, "shop.wait.add", w.id); db.commit(); return _list(db, s, u)

@router.post("/shop/stores/{sid}/wait/{wid}/{step}")
def store_step(sid: str, wid: str, step: Literal["offer", "seat", "no"], u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """offer: a free table now, also out of turn. seat: they are here and sit. no: out of the line."""
    s = _store(db, u, sid); w, s = _locked(db, wid, s.id); now = M.now_ms()
    if step == "no":
        if w.state in OPEN:
            _end(db, w, "late" if (w.data or {}).get("yes") else "no", "The store took you off the list"); tell(db, w.user_id, f"{s.name}: you are off the waiting list", "Stand in line again if you still want a table.", ROUTE, w.id); serve(db, s)
    elif w.state not in OPEN:
        if not (step == "seat" and w.state == "seated"): raise HTTPException(409, "They are not in line any more")
    else:
        if w.state == "waiting":
            rm = TB.room(db, s, now, now + TB.stay_min(s) * B.MIN)
            if not rm or not offer_to(db, s, w, rm): raise HTTPException(409, "No table is free for them now")
        if step == "seat":
            k = db.get(K, w.data["take"]); ks = [x for x in TB.group(db, k) if x.state == "kept"] if k else []
            if not ks: raise HTTPException(409, "No table is kept for them now")
            for x in ks: x.sat_at = now; TB.step(x, "seated")
            _end(db, w, "seated")
    audit(db, u.handle, f"shop.wait.store.{step}", w.id); db.commit(); return _list(db, s, u)


def sweep(db: Session) -> int:
    """Every minute, with the switch off too: offers nobody answered, people who didn't come, and lines of stores that closed."""
    now = M.now_ms(); n = 0
    ids = set(db.scalars(select(W.store_id).where(W.state == "offered", W.offer_until <= now).distinct().limit(500))) | set(db.scalars(select(W.store_id).where(W.state == "waiting").distinct().limit(2000)))
    for sid in sorted(ids):
        s = db.get(S.ShopStore, sid, with_for_update=True, populate_existing=True); is_open = B.open_now(s)["open"]
        for w in db.scalars(select(W).where(W.store_id == sid, W.state.in_(OPEN)).order_by(W.at).with_for_update().execution_options(populate_existing=True)).all():
            if w.state == "offered" and (w.offer_until or 0) <= now: late = (w.data or {}).get("yes"); _end(db, w, "late", "You didn't come in time" if late else "You didn't answer in time"); tell(db, w.user_id, f"Your table at {s.name} went to the next in line", w.data["why"], ROUTE, w.id); n += 1
            elif w.state == "waiting" and (not is_open or w.at < now - 12 * B.HOUR): _end(db, w, "no", "The store is closed now"); tell(db, w.user_id, f"The waiting list of {s.name} ended", "The store is closed now", ROUTE, w.id); n += 1
        n += serve(db, s); db.commit()
    return n

def erase(db: Session, uid: str) -> None:
    """Somebody leaves (shop_erase): out of every line, the kept table is free, their words go. Their own stores' lines end."""
    for w in db.scalars(select(W).where(W.user_id == uid)).all():
        if w.state in OPEN: _end(db, w, "left")
        w.key, w.name, w.note, w.data, w.user_id = f"gone:{w.id}", "", "", {}, None
    for w in db.scalars(select(W).where(W.store_id.in_(select(S.ShopStore.id).where(S.ShopStore.owner_id == uid)), W.state.in_(OPEN))).all(): _end(db, w, "no", "The store closed"); tell(db, w.user_id, "The waiting list ended", "The store closed", ROUTE, w.id)
    db.flush()
