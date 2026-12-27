"""Pages for people who drive (vibeloop15, 27 Dec; owner's package, step 71). Nothing here sets a price or opens a place: it only says what staff set.

  driverTown  GET /me/driver/town: what a driver can do around their own PIN code, with the reason when something isn't there, and how a lift's fare is made, line by line. Prices nobody typed are not shown.
  driverCash  GET|PUT /me/driver/cash {no}: jobs where cash is taken aren't offered to this person (KV driver_cash/<uid>). A store's own delivery people bring what their store asks.
  driverKeep  the app keeps a step that couldn't be sent and sends it again (mobile/src/shop/keepStep.ts). The server takes the same step twice as one."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import city_fare as CF, city_zone as CZ, lift as F, models as M, models_lift as L, shop_admin as SA, shop_base as B, shop_drivers as D
from .city_base import day_of, kv, on, part
from .db import get_db
from .kvutil import kv_lock
from .models_shop_drivers import ShopDriver, ShopJob
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["driver-pages"]); NS = "driver_cash"; WORK = {"stores": ("quick", "standard"), "food": ("quick",), "parcels": ("parcel",), "rides": ("bike", "auto", "car", "way")}
for k in ("driverTown", "driverCash", "driverKeep"): part(k, [])
part("chatGo", [])      # a lift, a visit or a parcel begun from a chat (mobile/src/chat/ChatGo.tsx): it opens the pages that are there, so each needs its own part on too


# ---------------------------------------------------------------- my town, and how a fare is made
def _shut(db: Session, u: M.User, s: str, p: dict) -> str | None:
    """Why this can't be done around here, in words for the driver; None: it can."""
    st, di = p["state"] or None, p["district"] or None
    if s in CZ.RIDES:
        k = F.SWITCH[s]
        if not F.on(db, u) or not on(db, k): return "Not open yet"
        if not F.open_at(db, k, st, di): return "Not open in your place yet"
        if not F.paper_ok(db, s, st): return "Waits for the permission of your state"
        if not F.limits(db, s, st, di): return "No price is set for your place yet"
    else:
        k = B.PART_OF[s]
        if not SA.live(db, k): return "Not open yet"
        if not SA.open_at(db, k, st, di): return "Not open in your place yet"
        if not D._places(db, u): return "Places aren't open on LoopVib yet, so no job can come"      # the same words as going on duty (shop_drivers.online)
    x = CZ.why(db, s, p["lat"], p["lng"], p["state"], p["district"], p["pin"]); return x[0] if x else None

def fare_of(db: Session, u: M.User, s: str, p: dict, now: int) -> dict | None:
    """The numbers a fare is made of today. The driver chooses the price of a km between least and most."""
    st, di = p["state"] or None, p["district"] or None; lim = F.limits(db, s, st, di)
    if not lim: return None
    t = CF.timed(db, lim, s, st, di, 0, now); r = (CF.row_of(db, s, st, di, now) or {}) if s != "way" and on(db, "rideFares") else {}; w = CF.before(db, u, s, st, di, now).get("waits"); today = day_of(now)
    return {"start": t["start"], "least": t["least"], "most": t["most"], "minute": r.get("minute") or 0, "floor": r.get("floor") or 0, "night": {"pct": r["night"]["pct"], "from": r["night"]["hours"][0], "until": r["night"]["hours"][1]} if r.get("night") else None,
            "days": [{"day": d["day"], "name": d["name"], "pct": d["pct"]} for d in sorted(r.get("days") or [], key=lambda d: d["day"]) if d["day"] >= today][:5], "waits": w}

@router.get("/me/driver/town")
def town(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    d = db.get(ShopDriver, u.id)
    if not on(db, "driverTown", u) or not d or not (D.on(db, u) or F.on(db, u)): raise HTTPException(404, "Not available")
    p = CZ.place_of(db, d.pin) if d.pin else None
    if not p: return {"pin": d.pin or "", "town": d.town, "work": [], "fares": []}
    now = M.now_ms(); kinds = set(db.scalars(select(L.LiftVehicle.kind).where(L.LiftVehicle.user_id == u.id, L.LiftVehicle.state == "open"))); mine = [s for w in D.WORKS if w in (d.works or []) for s in WORK.get(w, ()) if w != "rides" or s == "way" or s in kinds]
    out, fares = [], []
    for s in dict.fromkeys(mine):
        no = _shut(db, u, s, p); out.append({"service": s, "ok": no is None, "why": no})
        if no is None and s in CZ.RIDES and (f := fare_of(db, u, s, p, now)): fares.append({"service": s, **f})
    return {"pin": d.pin, "town": d.town, "work": out, "fares": fares, "duty": D._places(db, u)}      # duty: going on duty needs places; planned lifts come without it


# ---------------------------------------------------------------- jobs with cash
def _refuse(db: Session) -> set[str]:
    """Everybody who said no cash; read once for each request."""
    if (x := db.info.get(NS)) is None: x = db.info[NS] = set(db.scalars(select(M.KV.key).where(M.KV.ns == NS)))
    return x
def fits(db: Session, d: ShopDriver, j: ShopJob) -> bool: return not j.cash_paise or bool(d.store_id) or not on(db, "driverCash") or d.user_id not in _refuse(db)
D.FITS.append(fits)

class CashIn(BaseModel): no: bool
def _mine(db: Session, u: M.User) -> ShopDriver:
    d = db.get(ShopDriver, u.id)
    if not on(db, "driverCash", u) or not d or not D.on(db, u): raise HTTPException(404, "Not available")
    return d
@router.get("/me/driver/cash")
def cash(u: M.User = Depends(current_user), db: Session = Depends(get_db)): d = _mine(db, u); return {"no": bool(kv(db, NS, u.id)), "store": bool(d.store_id)}
@router.put("/me/driver/cash")
def set_cash(b: CashIn, u: M.User = Depends(write_limit("shop_driver")), db: Session = Depends(get_db)):
    d = _mine(db, u)
    if d.store_id: raise HTTPException(409, "Your store decides which orders you bring")
    r = kv_lock(db, NS, u.id, {}); r.value = {"at": M.now_ms()}
    if not b.no: db.delete(r)
    db.commit(); db.info.pop(NS, None); return {"no": b.no, "store": False}
