"""OneTap: orders and rides inside LoopVib (features.oneTapOrders + oneTapFood / oneTapRide: all OFF; known adults only; by zone through the config layers).

PLACE, in this order and no other: (1) no connection -> refused before anything is written. (2) The row is written with the app's own key (ON CONFLICT DO NOTHING) and COMMITTED as "unknown".
Only who got the row calls. (3) The other server is called WITHOUT any lock. (4) The answer: the person's row first, then the order, read again. A lost answer leaves "unknown": it is asked
for by its key and never placed again by itself. The same key with other contents is 409.

States only go forward; done, cancelled and refused are ends."""
import hashlib, json, logging
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .models_onetap import OneTapEvent, OneTapOrder as O
from .onetap_connect import APPS, Answer, Changed, NotConnectedError, Refused
from . import onetap_connect as K
from .security import current_user, audit
from .ratelimit import write_limit
from .perms import perm
from .adult import is_known_adult

log = logging.getLogger("vibeloop.onetap"); router = APIRouter()
from .log_safe import one_line
App = Literal["food", "ride"]
KEY = {"food": "oneTapFood", "ride": "oneTapRide"}
RANK = {"unknown": 0, "placed": 1, "accepted": 2, "on_the_way": 3, "done": 9, "cancelled": 9, "refused": 9}
DAY = 86_400_000

def on(db: Session, u: M.User, app: str) -> bool:
    from .realtime import feature      # both keys are in feature_registry (OFF, oneTap above them)
    return feature(db, u, "oneTapOrders", "glow") is True and (feature(db, u, "oneTapFood", "glow") if app == "food" else feature(db, u, "oneTapRide", "glow")) is True and is_known_adult(u)

def need(db: Session, u: M.User, app: str):
    if not on(db, u, app) or not in_area(db, u, app): raise HTTPException(404, "Not found")

def areas(db: Session, app: str) -> list[str]:
    """The states staff opened this partner in; none listed = everywhere its switch is on. A row nobody can read opens nowhere."""
    r = db.get(M.KV, ("onetap", "areas")); v = (r.value if r else {})
    v = v.get(app, []) if isinstance(v, dict) else ["-"]
    return [str(x) for x in v] if isinstance(v, list) else ["-"]

def in_area(db: Session, u: M.User, app: str) -> bool:
    """New orders, ride prices and the partner's entry follow the person's state. Orders already placed can still be looked at and asked about."""
    a = areas(db, app); return not a or (u.state or "").upper() in a

FINAL = ("delivered", "done", "cancelled", "refused")


def _keep_days(db) -> int:
    from .user_app import limit
    return limit(db, "limits.onetapKeepDays", 90, 1, 3650)     # the owner may set the real number (NOT-DONE: retention to confirm)


def partner_ref(app: str, uid: str) -> str:
    """vibeloop5 LOW: the partner never gets our internal user id — a per-partner pseudonym, so partners can't correlate people across apps or with us."""
    from .hmac_keys import mac
    return mac(f"onetap.{app}", uid.encode(), 24)


def may_move(old: str, new: str) -> bool: return new in RANK and RANK.get(old, 9) < 9 and RANK[new] > RANK[old]

def out(o: O, text: bool = False) -> dict:
    d = {"id": o.id, "app": o.app, "state": o.state, "total": o.total_minor, "currency": o.currency, "ref": o.remote_ref, "at": o.at, "updatedAt": o.updated_at}
    d["url"] = None
    if text:
        from .crypto_store import decrypt
        d["text"] = decrypt(o.text_enc) if o.text_enc else None
        if o.state == "link": d["url"], d["text"] = d["text"], None
    return d

def take(db: Session, oid: str, a: Answer) -> O | None:
    """The other server's answer. Person first, then the order: the order of an erasure. Gone person: the state only, no text."""
    from .crypto_store import encrypt
    uid = db.scalar(select(O.user_id).where(O.id == oid)); u = db.get(M.User, uid, with_for_update=True, populate_existing=True) if uid else None
    o = db.get(O, oid, with_for_update=True, populate_existing=True)
    if not o: return None
    if may_move(o.state, a.state): o.state = a.state
    if o.state in FINAL and o.purge_at is None: o.purge_at = M.now_ms() + _keep_days(db) * DAY   # vibeloop2 LOW-5: a finished order's text goes after the retention days
    here = u is not None and o.user_id == u.id and not (u.settings or {}).get("deletedAt")
    o.remote_ref = o.remote_ref or a.ref[:80]; o.total_minor, o.currency, o.updated_at = int(a.total_minor), a.currency[:3], M.now_ms()
    if here: o.text_enc = encrypt(a.text[:4000])
    return o


class PlaceIn(BaseModel):
    key: str = Field(pattern=r"^[A-Za-z0-9_-]{16,40}$"); items: list[dict] = Field(min_length=1, max_length=50); agreedTotal: int = Field(ge=0, le=100_000_000); currency: str = Field(default="INR", pattern=r"^[A-Z]{3}$")

@router.post("/onetap/{app}/orders")
def place(app: App, b: PlaceIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .routes_reviews import may_write
    need(db, u, app); may_write(db, u); c = K.connector(app)
    if not c.connected: raise HTTPException(503, str(NotConnectedError(app)))      # before anything is written
    raw = json.dumps([b.items, b.agreedTotal, b.currency], sort_keys=True, ensure_ascii=False)
    if len(raw) > 20_000: raise HTTPException(413, "That order is too long")
    h = hashlib.sha256(raw.encode()).hexdigest(); uid = u.id
    got = db.execute(insert(O).values(id=M.nid("oto"), user_id=uid, app=app, client_key=b.key, asked_hash=h, state="unknown", at=M.now_ms(), updated_at=M.now_ms())
                     .on_conflict_do_nothing(constraint="uq_onetap_once").returning(O.id)).scalar()
    if got is None:
        o = db.scalar(select(O).where(O.user_id == uid, O.app == app, O.client_key == b.key))
        if o is None: raise HTTPException(409, "Please try again")
        if o.asked_hash != h: raise HTTPException(409, "This was already sent with other contents. Nothing new was placed.")
        return out(o, True)
    audit(db, u.handle, "onetap.place", f"{app} {got}"); db.commit()      # it exists before the other server hears of it
    try: a = c.place(key=b.key, user=partner_ref(app, uid), items=b.items, agreed_total=b.agreedTotal, currency=b.currency)
    except (Refused, Changed) as e:
        db.rollback(); db.execute(update(O).where(O.id == got, O.state == "unknown").values(state="refused", updated_at=M.now_ms(), purge_at=M.now_ms() + _keep_days(db) * DAY)); db.commit()
        raise HTTPException(409, {"message": str(e), **({"total": e.total_minor, "currency": e.currency} if isinstance(e, Changed) else {})})
    except Exception as e:
        db.rollback(); log.error("onetap %s: no answer (%s)", one_line(app), type(e).__name__); o = db.get(O, got, populate_existing=True); return out(o) if o else {"id": got, "state": "gone"}      # unknown: asked by its key
    o = take(db, got, a); db.commit(); return out(o, True) if o else {"id": got, "state": "gone"}      # erased meanwhile: the other app has it, LoopVib keeps nothing

class Spot(BaseModel): lat: float = Field(ge=-90, le=90); lng: float = Field(ge=-180, le=180)
class RideIn(BaseModel):
    start: Spot = Field(alias="from"); to: Spot

@router.post("/onetap/ride/quote")      # POST: an address never stands in a web server's log
def ride_quote(b: RideIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    """What the ride partner asks for this trip. Nothing is kept, nothing is ordered and no price is made up here."""
    need(db, u, "ride"); c = K.connector("ride")
    if not c.connected: raise HTTPException(503, str(NotConnectedError("ride")))
    name = K.name_of(db, "ride"); db.rollback()      # no connection to the database is held while the other server thinks
    try:
        rows = c.quote(start=(b.start.lat, b.start.lng), to=(b.to.lat, b.to.lng))
        opts = [{"partner": name, **{k: r[k] for k in ("product", "etaMin", "priceMinor", "currency", "asOf")}} for r in rows[:20]]
    except Refused as e: raise HTTPException(409, str(e))
    except Exception as e: log.error("onetap ride: quote failed (%s)", type(e).__name__); raise HTTPException(502, f"{name} didn't answer. Please try again.")
    return {"options": opts}

@router.post("/onetap/orders/{oid}/ask")
def ask(oid: str, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    """What became of it. Works after a switch-off too. Never places anything."""
    o = db.get(O, oid)
    if not o or o.user_id != u.id: raise HTTPException(404, "Not found")
    if o.state == "link": return out(o, True)      # the person's own shared link: nothing is asked
    if o.client_key.startswith("in-"): raise HTTPException(409, "This one tells us by itself when something changes")      # placed in the other app (own_apps)
    c = K.connector(o.app); key = o.client_key; app = o.app
    if not c.connected: raise HTTPException(503, str(NotConnectedError(app)))
    db.rollback()
    try: a = c.ask(key=key)
    except Exception as e: log.error("onetap %s: ask failed (%s)", app, type(e).__name__); raise HTTPException(502, f"{K.name_of(db, app)} didn't answer. Please try again, or look in the {APPS[app]} app.")
    if a is None:
        o = db.get(O, oid, populate_existing=True)
        if o is None: raise HTTPException(404, "Not found")
        return out(o, True)      # the other server doesn't know it (yet): stays unknown, isn't placed again
    o = take(db, oid, a); db.commit()
    if o is None: raise HTTPException(404, "Not found")
    return out(o, True)

@router.get("/onetap/status")
def status(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return {"apps": [{"app": a, "name": K.name_of(db, a), "connected": bool(K.connector(a).connected)} for a in APPS if on(db, u, a) and in_area(db, u, a)]}

@router.get("/onetap/orders")
def mine(before: int | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """One's own, also after a switch-off. Count and list are the same rows."""
    q = select(O).where(O.user_id == u.id); n = db.scalar(select(func.count()).select_from(O).where(O.user_id == u.id, O.state.not_in(("unknown", "refused", "link")))) or 0
    rows = db.scalars((q.where(O.at < before) if before else q).order_by(O.at.desc(), O.id).limit(50)).all()
    return {"count": n, "unknown": db.scalar(select(func.count()).select_from(O).where(O.user_id == u.id, O.state == "unknown")) or 0, "items": [out(o, True) for o in rows], "next": rows[-1].at if len(rows) == 50 else None}

class LinkIn(BaseModel): app: str = Field(pattern=r"^[a-z][a-z0-9]{1,30}$"); url: str = Field(min_length=10, max_length=600)
@router.post("/onetap/links")
def add_link(b: LinkIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    """The person's own "share tracking" link of one of our apps, kept in their list. Nothing is fetched from it."""
    from . import own_apps as OA
    from .crypto_store import encrypt
    OA.need(db, u); a = OA.row_of(db, b.app); url = b.url.strip()
    if not OA.ours(a, url): raise HTTPException(422, f"This isn't a link of {a['name']}")
    if (db.scalar(select(func.count()).select_from(O).where(O.user_id == u.id, O.state == "link")) or 0) >= 50: raise HTTPException(409, "You have 50 links already. Take one away first")
    h = hashlib.sha256(url.encode()).hexdigest(); now = M.now_ms(); app = OA.CODE.get(b.app, b.app)[:12]
    db.execute(insert(O).values(id=M.nid("oto"), user_id=u.id, app=app, client_key=f"link-{h[:34]}", asked_hash=h, state="link", text_enc=encrypt(url), at=now, updated_at=now, purge_at=now + _keep_days(db) * DAY).on_conflict_do_nothing(constraint="uq_onetap_once")); db.commit()
    return {**out(db.scalar(select(O).where(O.user_id == u.id, O.app == app, O.client_key == f"link-{h[:34]}")), True), "name": a["name"]}

@router.delete("/onetap/orders/{oid}")
def forget(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Away from LoopVib; the other app keeps its own. One whose result isn't known stays until it is: else it could be ordered twice."""
    o = db.get(O, oid, with_for_update=True, populate_existing=True)
    if not o or o.user_id != u.id: raise HTTPException(404, "Not found")
    if RANK.get(o.state, 9) < 9: raise HTTPException(409, "This one isn't finished yet")
    o.user_id, o.text_enc = None, None; audit(db, u.handle, "onetap.forget", oid); db.commit(); return {"ok": True}


def incoming(db: Session, app: str, event_id: str, ref: str, a: Answer) -> str:
    """A message the CONNECTOR has already checked. Taken once; about an order we don't know: dropped and counted in the log."""
    if db.execute(insert(OneTapEvent).values(app=app, event_id=event_id[:80], at=M.now_ms()).on_conflict_do_nothing().returning(OneTapEvent.event_id)).scalar() is None: return "again"
    oid = db.scalar(select(O.id).where(O.app == app, O.remote_ref == ref[:80]))
    if not oid: db.commit(); log.warning("onetap %s: event about an unknown order", app); return "unknown order"
    o = take(db, oid, a); db.commit(); return "taken" if o else "unknown order"

def purge(db: Session) -> int:
    n = db.execute(delete(OneTapEvent).where(OneTapEvent.at < M.now_ms() - 90 * DAY)).rowcount
    db.execute(update(O).where(O.purge_at.is_not(None), O.purge_at <= M.now_ms()).values(user_id=None, text_enc=None, purge_at=None)); db.commit(); return n


def onetap_loop(stop, every_sec: int = 3600):
    """Events older than 90 days and orders whose time is over. Runs whether the feature is on or off: what is kept must go either way; with nothing there it does nothing."""
    from .db import SessionLocal
    while not stop.wait(every_sec):
        try:
            with SessionLocal() as db: purge(db)
            from .onetap_requests import purge as requests_purge
            with SessionLocal() as db: requests_purge(db)
            from .own_apps import sweep as own_sweep
            with SessionLocal() as db: own_sweep(db)
            from .shop_print import sweep as prints_sweep      # the files of print jobs: hourly too
            with SessionLocal() as db: prints_sweep(db)
            from .lift_parcels import sweep as parcels_sweep      # photos of parcels that ended
            with SessionLocal() as db: parcels_sweep(db)
            from .more_parts import sweep_notes      # notes and the photo of the spot, of lifts that are over
            with SessionLocal() as db: sweep_notes(db)
        except Exception as e: log.error("onetap purge failed (%s)", type(e).__name__)


# ---------- admin ----------
READ = perm("support.read")
@router.get("/admin/onetap")
def admin_view(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    """Counts of rows only; while nothing is connected there is no number, not a zero."""
    by: dict = {}
    for app, st, n, p in db.execute(select(O.app, O.state, func.count(), func.count(func.distinct(O.user_id))).group_by(O.app, O.state)): by.setdefault(app, {})[st] = n
    people = dict(db.execute(select(O.app, func.count(func.distinct(O.user_id))).where(O.state.not_in(("unknown", "refused"))).group_by(O.app)).all())
    return {"apps": [{"app": k, "name": n, "connected": bool(K.connector(k).connected), "counts": by.get(k) if K.connector(k).connected or by.get(k) else None, "people": people.get(k) if by.get(k) else None, "registered": None, "states": areas(db, k)} for k, n in APPS.items()]}

class AreaIn(BaseModel):
    states: list[str] = Field(default_factory=list, max_length=60); reason: str = Field(min_length=5, max_length=300)

@router.put("/admin/onetap/{app}/areas")
def put_areas(app: App, b: AreaIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    """Owner 13 Dec: each partner on or off per state. Its own switch (oneTapFood / oneTapRide) still comes first."""
    from .geo_india import STATES
    from .kvutil import kv_lock
    want = sorted({s.strip().upper() for s in b.states}); bad = [s for s in want if s not in {x[0] for x in STATES}]
    if bad: raise HTTPException(400, f"Unknown state: {', '.join(bad)}")
    r = kv_lock(db, "onetap", "areas"); v = dict(r.value) if isinstance(r.value, dict) else {}
    old = v.get(app, []); v[app] = want; r.value = v
    audit(db, a.handle, "onetap.areas", f"{app}: {old} -> {want}: {b.reason.strip()}"); db.commit()
    return {"app": app, "states": want}

@router.get("/admin/onetap/orders")
def admin_orders(app: App | None = None, state: str | None = Query(default=None, max_length=12), limit: int = Query(50, ge=1, le=100), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    q = select(O).order_by(O.at.desc(), O.id).limit(limit)
    if app: q = q.where(O.app == app)
    if state: q = q.where(O.state == state)
    rows = db.scalars(q).all(); us = {x.id: x.handle for x in db.scalars(select(M.User).where(M.User.id.in_({o.user_id for o in rows if o.user_id} or {""})))}
    def masked(h): h = (h or "").lstrip("@"); return "@" + h[:1] + "•••" if h else "—"
    return [{**out(o), "person": masked(us.get(o.user_id))} for o in rows]

class WhyIn(BaseModel): reason: str = Field(min_length=5, max_length=300)
@router.post("/admin/onetap/orders/{oid}/details")
def admin_details(oid: str, b: WhyIn, a: M.User = Depends(perm("support")), db: Session = Depends(get_db)):
    """POST: the reason is kept, and what was read. Not of one's own."""
    o = db.get(O, oid)
    if not o: raise HTTPException(404, "Not found")
    if o.user_id == a.id: raise HTTPException(403, "Somebody else has to look at your own order")
    audit(db, a.handle, "onetap.details", f"{oid} {b.reason.strip()[:200]}"); db.commit(); return out(o, True)
