"""Fair queue (features.fairQueue, OFF; owner yes 26 Dec 2026, engine 29): a waiting room in front of a flash sale (shop_flash.py, which it extends; no second sale and no second price).

Everybody who comes before the sale starts has the same chance: the order among them is mixed once, at the start, with a secret whose code was shown before. Who comes later stands
behind them, in the order they came. A few people at a time get their turn, for some minutes; only then the sale price is theirs (shop_view.Look.flash asks turn()). Who misses the
turn may go to the end of the line. One place for each account, and an account made a moment ago has to wait: a hundred new accounts win nothing.

  GET/PUT /shop/stores/{sid}/products/{pid}/room {on, atOnce, minutes}   the store, beside its flash sale
  GET     /shop/products/{pid}/room                                      my place, or my turn (this look also lets the next ones in)
  POST    /shop/products/{pid}/room · DELETE                             stand in line · leave it
KV shoproom {pid} {on, atOnce, minutes, from, code, key (encrypted), last, served, waiting, mixed}; shoproomin {pid}:{uid} {at, no, until, used, sale}."""
import hashlib, secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session
from . import models as M, near_base as N, shop_admin as SA, shop_base as B, shop_flash as F
from .crypto_store import decrypt, encrypt
from .db import get_db
from .kvutil import kv_lock, kv_ms
from .ratelimit import write_limit
from .security import current_user

KEY, NS, IN = "fairQueue", "shoproom", "shoproomin"; WRITE = write_limit("shop")
router = APIRouter(tags=["fair-queue"])
SA.PARTS.setdefault(KEY, ("Waiting room for flash sales", "Everybody who comes before the sale starts has the same chance, and a few people at a time get their turn to buy at the sale price.", "Who sells"))
EARLY = 60 * 60_000      # the room opens an hour before the sale


def _room(db: Session, pid: str) -> dict: v = N.get(db, NS, pid); return v if v.get("on") else {}
def _sale(db: Session, pid: str) -> dict | None:
    f = F.rows(db, [pid]).get(pid); return f if f and f.get("until", 0) > M.now_ms() and f["sold"] < f["pieces"] else None
def _me(db: Session, pid: str, uid: str, sale: dict) -> dict:
    v = N.get(db, IN, f"{pid}:{uid}"); return v if v.get("sale") == sale["from"] else {}      # a place in the line of an older sale is no place

def _begin(db: Session, pid: str, r: M.KV, sale: dict) -> dict:
    """A new sale gets a new line: the secret is made and its code shown before anybody stands in it."""
    v = dict(r.value)
    if v.get("from") != sale["from"]: k = secrets.token_hex(32); v |= {"from": sale["from"], "key": encrypt(k), "code": hashlib.sha256(k.encode()).hexdigest(), "last": 0, "served": 0, "waiting": 0, "mixed": False}; r.value = v
    return v

def _mix(db: Session, pid: str, v: dict) -> int:
    """At the start: one number for each person who came early, in an order nobody could know."""
    q = text("""update kv set value = (kv.value::jsonb || jsonb_build_object('no', s.n))::json from (select key, row_number() over (order by md5(key || :salt)) n from kv
                where ns = :ns and key like :like and value ->> 'sale' = :sale and value ->> 'no' is null) s where kv.ns = :ns and kv.key = s.key""")
    return db.execute(q, {"salt": decrypt(v["key"]) or "", "ns": IN, "like": f"{pid}:%", "sale": str(v["from"])}).rowcount

def let_in(db: Session, pid: str) -> list[str]:
    """Gives the next people their turn while places are free. The room's row is locked, so two looks at once give no place twice."""
    sale = _sale(db, pid); now = M.now_ms()
    if not sale or sale["from"] > now or (was := N.get(db, NS, pid)).get("from") == sale["from"] and was.get("next", 0) > now: return []      # looked at a moment ago: nobody waits for the lock
    r = kv_lock(db, NS, pid, {}); v = dict(r.value)
    if not v.get("on"): db.rollback(); return []
    v = _begin(db, pid, r, sale)
    if v.get("next", 0) > now: db.rollback(); return []      # looked at a moment ago: thousands of phones ask, once in two seconds is enough
    if not v["mixed"]: db.flush(); v |= {"mixed": True, "last": v["last"] + _mix(db, pid, v)}
    mine = (M.KV.ns == IN, M.KV.key.startswith(f"{pid}:", autoescape=True), M.KV.value["sale"].as_string() == str(sale["from"]))
    busy = db.scalar(select(func.count()).select_from(M.KV).where(*mine, kv_ms("until") > now, M.KV.value["used"].as_string() == "false")) or 0
    free = min(v["atOnce"], sale["pieces"] - sale["sold"]) - busy; told = []
    if free > 0:
        for x in db.scalars(select(M.KV).where(*mine, M.KV.value["until"].as_string().is_(None), kv_ms("no") > 0).order_by(kv_ms("no")).limit(free)):
            x.value = {**x.value, "until": now + v["minutes"] * 60_000, "used": False}; v["served"] = max(v["served"], x.value["no"]); v["waiting"] = max(0, v["waiting"] - 1); told.append(x.key.split(":", 1)[1])
    r.value = {**v, "next": now + 2000}; db.commit()
    return told

def turn(db: Session, uid: str, pid: str, sale: dict) -> bool:
    """May this person have the sale price now?"""
    m = _me(db, pid, uid, sale); return bool(m) and not m.get("used") and m.get("until", 0) > M.now_ms()

def closed(db: Session, uid: str, ids: list[str]) -> set[str]:
    """Of these products, the ones whose sale price is behind a room this person has no turn in. Asked once for a page of products."""
    rooms = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_(ids))) if (r.value or {}).get("on")} if ids else {}
    if not rooms: return set()
    fl = F.rows(db, rooms); return {i for i in rooms if fl.get(i) and not turn(db, uid, i, fl[i])}

def used(db: Session, uid: str, pid: str) -> None:
    """At an order with the sale price: the turn is over, the next person comes in."""
    r = db.get(M.KV, (IN, f"{pid}:{uid}"))
    if r and r.value.get("until") and not r.value.get("used"): r.value = {**r.value, "used": True}

def _why(db: Session, pid: str, now: int) -> str:
    """No waiting room now: the last sale is sold out, its time is over, or none is planned (or the store let it go)."""
    f = F.rows(db, [pid]).get(pid)
    return "none" if not f or not f.get("until") else "sold" if f["sold"] >= f["pieces"] else "ended" if f["until"] <= now else "none"

def show(db: Session, u: M.User, pid: str) -> dict:
    sale = _sale(db, pid); v = _room(db, pid); now = M.now_ms()
    if not sale or not v: return {"open": False, "why": _why(db, pid, now), "now": now}
    m = _me(db, pid, u.id, sale); same = v.get("from") == sale["from"]; on = not m.get("used") and m.get("until", 0) > now
    state = "none" if not m else "done" if m.get("used") else "turn" if on else "missed" if m.get("until") else "wait"
    return {"open": True, "from": sale["from"], "until": sale["until"], "started": sale["from"] <= now, "opens": sale["from"] - EARLY, "price": sale["price"], "left": sale["pieces"] - sale["sold"], "waiting": v.get("waiting", 0) if same else 0, "now": now, "atOnce": v["atOnce"], "minutes": v["minutes"],
            "code": v.get("code") if same else None, "secret": decrypt(v["key"]) if same and v.get("mixed") else None, "state": state, "turnUntil": m["until"] if on else None,
            "ahead": max(0, m["no"] - v.get("served", 0) - 1) if state == "wait" and m.get("no") else None, "again": 5 if sale["from"] <= now + 60_000 else 20}


def _open(db: Session, u: M.User, pid: str) -> str:
    from .shop_view import one
    x = one(db, u, pid[:40])
    if not x or not B.on(db, u, "shopFlash", x[2]) or not B.on(db, u, KEY, x[2]): raise HTTPException(404, "Not available")
    return x[0].product_id

@router.get("/shop/products/{pid}/room")
def look(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = _open(db, u, pid); told = let_in(db, p); name = db.get(M.Product, p).title
    for uid in told: N.tell(uid, "It is your turn", f"{name}: the sale price is yours for some minutes", "ShopProduct", {"id": p})
    return show(db, u, p)

@router.post("/shop/products/{pid}/room")
def join(pid: str, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    p = _open(db, u, pid); sale = _sale(db, p); now = M.now_ms()
    if not sale or not _room(db, p): raise HTTPException(409, "There is no waiting room now")
    if sale["from"] - EARLY > now: raise HTTPException(409, "The waiting room opens one hour before the sale")
    hours = N.count(db, u, "limits.fairQueueAgeHours", 24, 0, 720)
    if (u.created_at or 0) > now - hours * N.HOUR: raise HTTPException(403, f"New accounts can stand in line after {hours} hours. This keeps the line fair")
    r = kv_lock(db, NS, p, {}); v = _begin(db, p, r, sale); k = f"{p}:{u.id}"; m = _me(db, p, u.id, sale)
    if m and not (m.get("until") and not m.get("used") and m["until"] <= now): return db.commit() or show(db, u, p)      # already in line, has the turn, or bought
    if v["last"] >= N.count(db, u, "limits.fairQueueMost", 20_000, 10, 500_000): raise HTTPException(409, "The waiting room is full")
    late = v["mixed"]; no = v["last"] + 1 if late else None
    r.value = {**v, "waiting": v.get("waiting", 0) + 1, **({"last": no} if late else {})}
    db.merge(M.KV(ns=IN, key=k, value={"at": now, "sale": sale["from"], **({"no": no} if late else {})})); db.commit(); return look(p, u, db)

@router.delete("/shop/products/{pid}/room")
def leave(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    k = (IN, f"{pid[:40]}:{u.id}")
    if not db.get(M.KV, k): return {"ok": True}
    r = kv_lock(db, NS, pid[:40], {}); x = db.get(M.KV, k, populate_existing=True)
    if x and not x.value.get("used"):
        if not x.value.get("until") and x.value.get("sale") == r.value.get("from"): r.value = {**r.value, "waiting": max(0, r.value.get("waiting", 1) - 1)}
        db.delete(x)
    db.commit(); return {"ok": True}


class RoomIn(BaseModel): on: bool; atOnce: int = Field(20, ge=1, le=1000); minutes: int = Field(5, ge=2, le=30)

def _own(db: Session, u: M.User, sid: str, pid: str):
    from .routes_shop_store import _own
    s = B.store_of(db, u, sid, "products"); _own(db, s, pid, False)
    if not B.on(db, u, KEY, s): raise HTTPException(404, "Not available")

@router.get("/shop/stores/{sid}/products/{pid}/room")
def store_look(sid: str, pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _own(db, u, sid, pid); v = N.get(db, NS, pid); x = show(db, u, pid); return {"on": bool(v.get("on")), "atOnce": v.get("atOnce", 20), "minutes": v.get("minutes", 5), "waiting": x.get("waiting", 0)}

@router.put("/shop/stores/{sid}/products/{pid}/room")
def store_set(sid: str, pid: str, b: RoomIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    _own(db, u, sid, pid); r = kv_lock(db, NS, pid, {}); sale = _sale(db, pid)
    if sale and sale["from"] <= M.now_ms() and bool(r.value.get("on")) != b.on: raise HTTPException(409, "The sale is running. The waiting room can be changed before it starts")
    r.value = {**r.value, "on": b.on, "atOnce": b.atOnce, "minutes": b.minutes}; db.commit(); return store_look(sid, pid, u, db)

def sweep(db: Session) -> int:
    """The clock: lines of sales that ended are taken away after a day; while one runs, the next people are let in even when no phone asks."""
    n = 0
    for r in list(db.scalars(select(M.KV).where(M.KV.ns == NS))):
        pid = r.key; f = F.rows(db, [pid]).get(pid)
        if f and f.get("from", 0) <= M.now_ms() < f.get("until", 0) and r.value.get("on"):
            name = getattr(db.get(M.Product, pid), "title", "")
            for uid in let_in(db, pid): N.tell(uid, "It is your turn", f"{name}: the sale price is yours for some minutes", "ShopProduct", {"id": pid}); n += 1
        elif r.value.get("last") is not None and (not f or f.get("until", 0) < M.now_ms() - N.DAY):
            from sqlalchemy import delete
            n += db.execute(delete(M.KV).where(M.KV.ns == IN, M.KV.key.startswith(f"{pid}:", autoescape=True))).rowcount; r = kv_lock(db, NS, pid, {}); r.value = {k: x for k, x in r.value.items() if k in ("on", "atOnce", "minutes")}; db.commit()
    return n
