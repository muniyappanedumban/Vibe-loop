"""Homes in one street share one delivery fee (owner 27 Dec, booking list D2; shopStreetFee, OFF). It is the store's street delivery run (more_parts.shopPool) with a fee: neighbours say "me too" for a while,
then the number of homes stands fast and each of them orders in their own cart, as always, with that part of the delivery fee. One trip, one fee; nobody pays for another person.

  gather   the first home opens a run at a store that wants it (the store's own setting streetRun); others with an address close by join. Only numbers are shown, never who or where
  order    the homes are counted once, at the end of gathering, so a price never moves afterwards. Each may order once with the shared fee until the run ends
  over     who joined and didn't order twice in 30 days can't join for that time: the store went for less

Only for the normal delivery of an order through LoopVib that is not planned for later; Quick, courier and collecting stay as they are. The store must bring it itself, or the admin allows it for our drivers too (streetOurs; then
the rest of each trip is LoopVib's cost). The share is made in shop_money.quote; an order keeps what it was placed with. Off: no new runs and no shared fee; orders already placed go on.

  GET|POST|DELETE /shop/stores/{sid}/street   addressId: one of my own addresses with a place on the map

KV shop_street, one row for each store, locked when it changes: {runs: [{id, lat, lng, close, end, told, homes: {person: {home, address, order}}}], missed: {person: [times]}}. Erased with the person."""
import copy, hashlib
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import current_user

PART, NS = "shopStreetFee", "shop_street"; MONTH = 30 * B.DAY; MISSES = 2; WAY = "standard"
SA.PARTS.setdefault(PART, ("One delivery fee for a street", "Homes close to each other order from one store in the same half hour and share one delivery fee. Only numbers are shown.", "Ways to deliver"))
BASE["features"].setdefault(PART, False); META.setdefault(PART, ("core", "vibeloop4", "money", [SA.MASTER]))
B.NUMBERS.update({"streetGatherMin": (30, 5, 240, "One fee for a street: minutes neighbours can join"), "streetOrderMin": (30, 10, 240, "One fee for a street: minutes to order after that"),
                  "streetMetres": (150, 20, 1_000, "One fee for a street: how far a home may be from the first one, in metres"), "streetMost": (5, 2, 20, "One fee for a street: the fee is divided by at most this many homes"),
                  "streetLeast": (0, 0, 100_000, "One fee for a street: least delivery fee for each home, in paise"), "streetOurs": (0, 0, 1, "One fee for a street: also when our drivers bring it (1 = yes; LoopVib pays the rest)")})
router = APIRouter(tags=["shop street"]); WRITE = write_limit("shop")

def wanted(db: Session, u: M.User, s: S.ShopStore) -> bool:
    return bool((s.settings or {}).get("streetRun")) and WAY in (s.services or []) and "loopvib" in (s.order_ways or []) and (bool(s.self_delivery) or B.setting(db, "streetOurs") == 1) and B.on(db, u) and B.on(db, u, PART, s)
def _read(db: Session, sid: str) -> dict:
    r = db.get(M.KV, (NS, sid)); return r.value if r and isinstance(r.value, dict) else {}
def _near(db: Session, run: dict, a: S.ShopAddress) -> bool: d = B.km(run["lat"], run["lng"], a.lat, a.lng); return d is not None and d * 1000 <= B.setting(db, "streetMetres")
def _home(a: S.ShopAddress) -> str:
    """Two people of one home are one home. Only a mark is kept, never the address."""
    t = B.unseal(a.body).get("text", ""); return hashlib.sha256(f"{a.pin}|{''.join(c for c in t.lower() if c.isalnum())}".encode()).hexdigest()[:16]
def homes(run: dict) -> int: return len({h["home"] for h in run["homes"].values()})
def share(db: Session, fee: int, n: int) -> int:
    """One home's part, up to the next paisa, so together it is never less than one fee; not under the admin's least, never above the fee."""
    return min(fee, max(-(-fee // max(1, min(n, B.setting(db, "streetMost")))), B.setting(db, "streetLeast")))

def _free(db: Session, order: str | None) -> bool:
    """The home hasn't used its share: nothing ordered, or that order was called off or not paid."""
    if not order: return True
    rows = db.scalars(select(S.ShopOrderPart.state).where(S.ShopOrderPart.order_id == order)).all(); return all(x in ("cancelled", "refused") for x in rows)

def tag(db: Session, sid: str | None, run: str) -> dict:
    """For who packs and who drives: a short name of the run and how many of its orders are still to be brought or were brought. One that was called off isn't waited for."""
    P = S.ShopOrderPart; n = db.scalar(select(func.count()).select_from(P).where(P.store_id == sid, P.quote["street"]["run"].as_string() == run, P.state.not_in(("cancelled", "refused")))) or 0
    return {"run": run[-4:].upper(), "orders": n}

def for_cart(db: Session, u: M.User, s: S.ShopStore, a: S.ShopAddress | None, now: int) -> dict | None:
    """The run this person is in with this address: {run, phase, homes, at}, homes only when they are counted. None: the fee is as always."""
    if not a or a.lat is None or not (runs := [r for r in _read(db, s.id).get("runs", []) if u.id in r["homes"] and now < r["end"]]) or not wanted(db, u, s): return None
    r = runs[-1]; h = r["homes"][u.id]
    if h["address"] != a.id or not _near(db, r, a) or not _free(db, h.get("order")): return None
    if now < r["close"]: return {"run": r["id"], "phase": "gather", "homes": homes(r), "at": r["close"]}
    return {"run": r["id"], "phase": "order", "homes": n, "at": r["end"]} if (n := homes(r)) > 1 else None

def used(db: Session, uid: str, sid: str, run: str, order: str) -> None:
    """Called where the order is made. Behind the row's lock: the share can't be taken twice."""
    row = kv_lock(db, NS, sid, {}); v = copy.deepcopy(row.value or {}); r = next((r for r in v.get("runs", []) if r["id"] == run and uid in r["homes"]), None)
    if not r or M.now_ms() >= r["end"] or not _free(db, r["homes"][uid].get("order")): raise HTTPException(409, "The street run has just ended. Please look at your cart again")
    r["homes"][uid]["order"] = order; row.value = v; db.flush()

def _clean(db: Session, v: dict, now: int) -> dict:
    """Runs that are over go; who joined and didn't order is remembered for 30 days."""
    miss = {k: x for k, ts in (v.get("missed") or {}).items() if (x := [t for t in ts if now - t < MONTH])}; keep = []
    for r in v.get("runs", []):
        if now < r["end"]: keep.append(r); continue
        for uid, h in r["homes"].items() if homes(r) > 1 else (): miss.update({uid: [*miss.get(uid, []), r["end"]][-5:]} if not h.get("order") else {})
    return {"runs": keep, **({"missed": miss} if miss else {})}

# ---------------------------------------------------------------- joining
def _ask(db: Session, u: M.User, sid: str, aid: str) -> tuple[S.ShopStore, S.ShopAddress]:
    s = db.get(S.ShopStore, sid[:40]); a = db.get(S.ShopAddress, aid[:40])
    if not s or s.state != "open" or B.seller_gone(db, u, s) or not wanted(db, u, s): raise HTTPException(404, "Not available")
    if not a or a.user_id != u.id: raise HTTPException(404, "Address not found")
    return s, a
def _view(db: Session, u: M.User, a: S.ShopAddress, v: dict, now: int) -> dict:
    out = {"needsPlace": a.lat is None, "phase": "none", "homes": 0, "until": None, "joined": False, "ordered": False, "gatherMin": B.setting(db, "streetGatherMin"), "orderMin": B.setting(db, "streetOrderMin"), "most": B.setting(db, "streetMost")}
    live = [r for r in v.get("runs", []) if now < r["end"]] if a.lat is not None else []; mine = next((r for r in live if u.id in r["homes"]), None); r = mine or next((r for r in live if now < r["close"] and _near(db, r, a)), None)
    if not r: return out
    h = r["homes"].get(u.id); gather = now < r["close"]
    return {**out, "phase": "gather" if gather else "order" if homes(r) > 1 else "alone", "homes": homes(r), "until": r["close"] if gather else r["end"], "joined": h is not None, "ordered": bool(h and not _free(db, h.get("order"))), "otherAddress": bool(h and h["address"] != a.id)}

class StreetIn(BaseModel): addressId: str = Field(min_length=3, max_length=40)
@router.get("/shop/stores/{sid}/street")
def look(sid: str, addressId: str = Query(min_length=3, max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s, a = _ask(db, u, sid, addressId); return _view(db, u, a, _read(db, s.id), M.now_ms())
@router.post("/shop/stores/{sid}/street")
def join(sid: str, b: StreetIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """The first one near here opens the run. Pressed twice: nothing happens twice."""
    s, a = _ask(db, u, sid, b.addressId)
    if a.lat is None: raise HTTPException(422, "Set the place of your address on the map first")
    row = kv_lock(db, NS, s.id, {}); now = M.now_ms(); v = _clean(db, copy.deepcopy(row.value or {}), now)
    if not any(u.id in r["homes"] for r in v["runs"]):
        if len((v.get("missed") or {}).get(u.id, [])) >= MISSES: raise HTTPException(409, "You joined twice and didn't order. You can join again later this month")
        if (r := next((r for r in v["runs"] if now < r["close"] and _near(db, r, a)), None)) is None:
            r = {"id": M.nid("st"), "lat": a.lat, "lng": a.lng, "close": now + B.setting(db, "streetGatherMin") * B.MIN, "end": now + (B.setting(db, "streetGatherMin") + B.setting(db, "streetOrderMin")) * B.MIN, "homes": {}}; v["runs"].append(r)
        r["homes"][u.id] = {"home": _home(a), "address": a.id}
    row.value = v; db.flush(); out = _view(db, u, a, v, now); db.commit(); return out
@router.delete("/shop/stores/{sid}/street")
def leave(sid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Only while neighbours are still joining; the homes are counted afterwards. Works while the switch is off, too."""
    row = kv_lock(db, NS, sid[:40], {}); now = M.now_ms(); v = _clean(db, copy.deepcopy(row.value or {}), now); r = next((r for r in v["runs"] if u.id in r["homes"]), None)
    if r and now >= r["close"]: raise HTTPException(409, "The homes are counted already")
    if r: del r["homes"][u.id]; v["runs"] = [x for x in v["runs"] if x["homes"]]
    if v["runs"] or v.get("missed"): row.value = v
    else: db.delete(row)
    db.commit(); return {"ok": True}

def sweep(db: Session, now: int | None = None) -> int:
    """When the homes are counted each one hears it once, also that nobody else joined."""
    now = now or M.now_ms(); n = 0
    for sid in db.scalars(select(M.KV.key).where(M.KV.ns == NS)).all():
        row = db.get(M.KV, (NS, sid), with_for_update={"skip_locked": True}, populate_existing=True)
        if not row: continue
        v = _clean(db, copy.deepcopy(row.value or {}), now); s = db.get(S.ShopStore, sid)
        for r in v["runs"]:
            if r.get("told") or now < r["close"]: continue
            r["told"] = True; k = homes(r)
            for uid in r["homes"]:
                if not s or not (u := db.get(M.User, uid)) or not wanted(db, u, s): continue
                n += 1; B.tell(db, uid, f"{k} homes share the delivery" if k > 1 else "Nobody else joined", f"{s.name}: order in the next {max(1, (r['end'] - now) // B.MIN)} minutes" if k > 1 else f"{s.name}: you can order as always", "ShopStorePage", sid)
        if v["runs"] or v.get("missed"): row.value = v
        else: db.delete(row)
        db.commit()
    return n

def erase(db: Session, uid: str) -> None:
    """Out of every run. A home that was counted stays in the number, so nobody else's price moves."""
    for sid in db.scalars(select(M.KV.key).where(M.KV.ns == NS)).all():
        row = db.get(M.KV, (NS, sid), with_for_update=True, populate_existing=True)
        if not row or uid not in str(row.value): continue
        v = copy.deepcopy(row.value); (v.get("missed") or {}).pop(uid, None)
        for r in v.get("runs", []):
            if (h := r["homes"].pop(uid, None)) and M.now_ms() >= r["close"]: r["homes"][M.nid("gone")] = {"home": h["home"], "address": "", "order": "gone"}
        row.value = v
