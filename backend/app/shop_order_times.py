"""Times and codes of an order (REST_23 section P, owner 16 Dec 18:40; features.shopTimesShown and features.shopHandCode, OFF).

times: {ready, picked, arrive}, each {about: ms | null, at: ms | null, late: minutes}. about is a guess and always said as one, at is when it really happened. What isn't known is null; a guess that has passed is null and only late grows.
needs: {handover, door, collect}: whether a code is asked, never the code.
The rules are written into the order when it is made (ShopOrderPart.quote: rules), so a change by the admin works from the next order.
The hand-over code: made when a driver takes the job, read only by the store on that order's page, typed by the driver at the pick up. Another driver: another code. It is kept sealed (quote: hand), never in a list, a notice, a log, the driver's answer or a staff page.

  POST /shop/stores/{sid}/hand-code/{pid}      the store wants a new code (after wrong tries)"""
import secrets
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, object_session
from . import live_eta as LE, models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_drivers as D, shop_times as T
from .config_resolver import BASE
from .crypto_store import decrypt, encrypt
from .db import get_db
from .feature_registry import META
from .models_shop_drivers import ShopJob
from .ratelimit import write_limit

router = APIRouter(tags=["shop-order-times"]); O, P = S.ShopOrder, S.ShopOrderPart; MIN = 60_000; LIVE_MS = 5 * MIN
PARTS = {"shopTimesShown": ("Times of an order", "Buyer, delivery person and store see when it is ready, picked up and there: about, and then the real time.", "Extras"),
         "shopHandCode": ("Store's hand-over code", "The delivery person types the store's 4 digits at the pick up, so the packet goes to the right one.", "Extras")}
for _k, _v in PARTS.items(): SA.PARTS.setdefault(_k, _v); BASE["features"].setdefault(_k, False); META.setdefault(_k, ("core", "vibeloop6", "normal", [SA.MASTER]))
_SHOWN, _CODES = "Times shown", "Codes"
T.TIMES.update({
    "packQuickMin": (None, 1, 240, "min", "Store has a Quick order ready, about", _SHOWN), "packStandardH": (None, 1, 168, "hours", "Store has other orders ready, about", _SHOWN),
    "pickMin": (None, 1, 180, "min", "Delivery person picks it up after that, about", _SHOWN), "lateFromMin": (5, 1, 120, "min", "“Late” is shown from", _SHOWN),
    "codeHandQuick": (1, 0, 1, "yes", "Hand-over code of the store: Quick", _CODES), "codeHandStandard": (1, 0, 1, "yes", "Hand-over code of the store: Normal", _CODES),
    "codeDoorQuick": (1, 0, 1, "yes", "Code at the buyer's door: Quick", _CODES), "codeDoorStandard": (1, 0, 1, "yes", "Code at the buyer's door: Normal", _CODES), "codeDoorCourier": (1, 0, 1, "yes", "Code at the buyer's door: Courier", _CODES),
    "codeCollect": (1, 0, 1, "yes", "Code when the buyer collects", _CODES)})
_WAY = {"quick": "Quick", "standard": "Standard", "courier": "Courier"}

def rules_for(db: Session, u: M.User, s: S.ShopStore, way: str) -> dict:
    """What holds for this order from now on."""
    w = _WAY.get(way, ""); r = lambda n: T.rule(db, n, s); h = r("packStandardH")
    return {"pack": r("packQuickMin") if way == "quick" else h * 60 if h else None, "pick": r("pickMin"), "late": r("lateFromMin"), "door": bool(w) and r(f"codeDoor{w}") == 1, "collect": way == "collect" and r("codeCollect") == 1,
            "hand": way in ("quick", "standard") and not s.self_delivery and B.on(db, u, "shopHandCode", s) and r(f"codeHand{w}") == 1}
def rules(p: P) -> dict:
    """An order from before has the codes it always had, and no times."""
    return {"pack": None, "pick": None, "late": 5, "hand": False, "door": p.service != "collect", "collect": p.service == "collect", **((p.quote or {}).get("rules") or {})}


# ---------------------------------------------------------------- times
def reckon(*, steps: dict, rule: dict, way: str, trip: int | None, later: int | None, cook: dict | None, job: dict | None, now: int, over: bool) -> dict:
    """Plain counting. steps: {state: ms}; trip: minutes by road; job: {live: {at, left minutes} | None, due: ms | None}."""
    yes, pack, pick, road = steps.get("accepted"), rule["pack"], rule["pick"], None if trip is None else trip * MIN; add = lambda a, b: None if a is None or b is None else a + b
    packed, taken, there = steps.get("packed"), steps.get("picked_up"), steps.get("delivered"); ends = way != "collect"
    said = add(yes, pack * MIN if pack is not None else None) if not later else None      # what was expected when the store said yes
    made = add((cook or {}).get("from"), cook["minutes"] * MIN) if cook and cook.get("minutes") and cook.get("from") is not None else None
    ahead = lambda t: t if t and t > now else None      # a guess that has passed says nothing about the steps after it (the same rule as lift_times.times)
    g_ready = ahead(made or said); g_pick = ahead(add(packed or g_ready, pick * MIN if pick is not None else None)) if ends else None
    live = (job or {}).get("live"); due = (job or {}).get("due")
    g_there = None if not ends else due if due else live["at"] + live["left"] * MIN if live and taken else add(taken or g_pick, road) or later
    first = {"ready": said or made, "picked": add(said or made, pick * MIN if pick is not None else None) if ends else None}; first["arrive"] = later or (add(first["picked"], road) if ends else None)
    out = {}
    for k, real, guess in (("ready", packed, g_ready), ("picked", taken, g_pick), ("arrive", there, g_there)):
        if k != "ready" and not ends: out[k] = {"about": None, "at": None, "late": 0}; continue
        late = 0 if first[k] is None or over and not real else max(0, ((real or max(now, guess or 0)) - first[k]) // MIN)
        out[k] = {"about": guess if not real and not over and guess and guess > now else None, "at": real, "late": late if late >= rule["late"] else 0}
    return out

def last(p: P) -> dict: return {x["to"]: x["at"] for x in p.steps or []}      # it can be packed twice: the last one counts
def of_part(o: O, p: P, s: S.ShopStore, j: ShopJob | None, vehicle: str | None, cook: dict | None, now: int | None = None) -> dict:
    now = now or M.now_ms(); pl = o.place or {}; st = last(p)
    if p.state == "packed": st.pop("picked_up", None)      # it came back and goes out again
    if p.state == "accepted": st.pop("packed", None)
    road = p.service in ("quick", "standard"); trip = D.about(D.metres(s.lat, s.lng, pl.get("lat"), pl.get("lng")), vehicle) if road else None; live = None
    if j and j.state in ("picked", "at_door") and j.live and now - j.live["at"] < LIVE_MS and (m := D.metres(j.live["lat"], j.live["lng"], j.to_lat, j.to_lng)) is not None: live = {"at": now if (r := LE.minutes(j.live, "home", now) if j.state == "picked" else None) else j.live["at"], "left": r or D.about(m, vehicle)}
    told = j and any(x.get("to") == "late" for x in j.steps or [])      # the driver said it will take longer
    return reckon(steps=st, rule=rules(p), way=p.service, trip=trip, later=o.later_at, cook=cook, job={"live": live, "due": j.due_at if told else None} if j else None, now=now, over=p.state in S.OVER)

def cooks(db: Session, ids: list[str]) -> dict: return {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == "shopcook", M.KV.key.in_(ids)))} if ids else {}
def vehicle_of(db: Session, j: ShopJob | None) -> str | None: d = db.get(D.ShopDriver, j.driver_id) if j and j.driver_id else None; return d.vehicle if d else None
def job_of(db: Session, p: P) -> ShopJob | None: return db.scalar(select(ShopJob).where(ShopJob.order_ref == p.id))
def needs(p: P) -> dict: r = rules(p); return {"handover": bool((p.quote or {}).get("hand")), "door": r["door"], "collect": r["collect"]}

def for_store(db: Session, u: M.User, o: O, p: P, s: S.ShopStore) -> dict:
    """On the order's own page. The code only for those who hand packets over, and only while a driver is on the way to the store."""
    j = job_of(db, p); sealed = (p.quote or {}).get("hand"); out = {"times": None, "needs": needs(p), "handCode": None, "handStuck": False, "driver": D.seen_by_store(db, j, u) if j and j.work != "parcels" else None}
    if B.on(db, u, "shopTimesShown", s): out["times"] = of_part(o, p, s, j, vehicle_of(db, j), cooks(db, [p.id]).get(p.id))
    if sealed and p.state == "packed" and j and j.state == "taken" and u.id in B.people_of(db, s, "orders"): out |= {"handCode": decrypt(sealed), "handStuck": p.code_tries >= B.rule(db, "codeTries", s)}
    return out

def for_driver(j: ShopJob) -> dict:
    """Once it is theirs: the order number, the times, and whether a code is asked."""
    db = object_session(j); p = db.get(P, j.order_ref) if db else None
    if not p: return {"number": None, "times": None, "needs": {"handover": False, "door": not no_code(j), "collect": False}}
    o, s, u = db.get(O, p.order_id), db.get(S.ShopStore, p.store_id), db.get(M.User, j.driver_id) if j.driver_id else None
    return {"number": o.number, "times": of_part(o, p, s, j, vehicle_of(db, j), cooks(db, [p.id]).get(p.id)) if u and B.on(db, u, "shopTimesShown", s) else None, "needs": {**needs(p), "door": not no_code(j), "collect": False}}


# ---------------------------------------------------------------- the hand-over code
def no_code(j: ShopJob) -> bool: return bool(j.steps) and j.steps[0].get("code") is False      # said when the job was made: an erased code is not the same
def _hand(db: Session, p: P, new: bool) -> None:
    q = {k: v for k, v in (p.quote or {}).items() if k != "hand"}; p.quote = {**q, "hand": encrypt(f"{secrets.randbelow(10_000):04d}")} if new else q; p.code_tries = 0
def _locked(db: Session, pid: str) -> P | None: return db.scalar(select(P).where(P.id == pid).with_for_update().execution_options(populate_existing=True))

def on_step(db: Session, j: ShopJob, old: str) -> None:
    if j.work == "parcels" or j.state == old: return
    if j.state == "taken":
        if (p := _locked(db, j.order_ref)) and rules(p)["hand"]: _hand(db, p, True)
    elif old == "taken" and (p := _locked(db, j.order_ref)) and (p.quote or {}).get("hand"): _hand(db, p, False)
def before_pick(db: Session, j: ShopJob, code: str | None) -> None:
    """Commits a wrong try, so that it counts."""
    p = _locked(db, j.order_ref) if j.work != "parcels" else None; sealed = (p.quote or {}).get("hand") if p else None
    if not sealed: return
    if p.code_tries >= B.rule(db, "codeTries", db.get(S.ShopStore, p.store_id)): raise HTTPException(409, "Too many wrong codes. Ask the store for a new one")
    if not code or not secrets.compare_digest(code, decrypt(sealed) or ""): p.code_tries += 1; db.commit(); raise HTTPException(400, "That is not the store's code")
D.ON_STEP.append(on_step); D.BEFORE_PICK.append(before_pick); D.MORE.append(for_driver)

@router.post("/shop/stores/{sid}/hand-code/{pid}")
def new_code(sid: str, pid: str, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, "orders"); j = db.scalar(select(ShopJob).where(ShopJob.order_ref == pid).with_for_update().execution_options(populate_existing=True)); p = _locked(db, pid)      # the job first, as everywhere
    if not p or p.store_id != s.id: raise HTTPException(404, "Not found")
    if not j or j.state != "taken" or not (p.quote or {}).get("hand"): raise HTTPException(409, "No delivery person is waiting for a code now")
    _hand(db, p, True); db.flush(); out = for_store(db, u, db.get(O, p.order_id), p, s); db.commit(); return out
