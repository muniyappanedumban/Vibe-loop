"""Food, Catering & Events, part 2: the routes (contract: .coord/CATERING_28DEC.md section C). The engine, switches and fee kinds are catering.py.
A provider is a shop_stores row of kind catering or event_plan (a restaurant switches catering on in its setup); its setup lives in the store's settings["catering"]. An event is a shop_bookings
row, data.cater = {kind, event, style, guests, menu, items, staff, diet, services, place (sealed), km, price (frozen), quotes[], pay, deadlines, history[], papers[], review, refund}.
States (≤10 letters): asked → quoteNeed → quoteSent → pay → paying → yes → prep → ready → going → came; cancelAsk → cancelled | refundDue → refunded; disputed; no.
The customer pays the provider directly (owner 28 Dec): "paid" is the customer's word, "got" the provider's; LoopVib's own lines leave the provider's wallet when the event is done
(catering_money.on_done, vibeloop9). Chat, tickets and notices: catering_talk (vibeloop3). RAJI: catering_raji (vibeloop10). Nothing here is a ledger.

  GET  /catering/start · GET /catering/providers · GET /catering/providers/{sid} · GET …/days?month= · POST …/price · POST …/book
  GET  /catering/bookings · GET /catering/bookings/{bid} · POST /catering/bookings/{bid}/{step} · GET /catering/compare?ids= · GET|PUT /catering/saved
  GET  /catering/bookings/{bid}/papers · GET …/papers/{kind}.pdf          GET|PUT /catering/stores/{sid} · GET /catering/stores/{sid}/desk
  GET  /admin/catering/overview · providers · kinds (GET|PUT) · bookings · POST /admin/catering/bookings/{bid}/{step} · GET …/bookings/{bid}/papers/{kind}.pdf · money?month= · audit"""
import calendar
import secrets
from datetime import date, datetime, timedelta
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import catering as C, models as M, models_shop as S, shop_base as B, shop_book as K, shop_money as MO, shop_papers as PA, shop_pay as SP
from .crypto_store import decrypt, encrypt
from .db import get_db
from .kvutil import kv_lock
from .ratelimit import write_limit
from .perms import perm
from .security import audit, current_user
from .shop_print import anywhere, store_for, tell
from .shop_times import rule

router = APIRouter(tags=["catering"]); WRITE = write_limit("shop"); BK = S.ShopBooking; ST = S.ShopStore; NS = "catering"
LIVE = ("asked", "quoteNeed", "quoteSent", "pay", "paying", "yes", "prep", "ready", "going"); OVER = ("came", "cancelled", "refundDue", "refunded", "disputed", "no", "missed")
PAID_FROM = ("yes", "prep", "ready", "going", "came")      # the balance may be said paid and confirmed in any of these
# state -> step -> (who may, the state after; None = decided in move())
MOVES = {"asked": {"yes": ("store", None), "no": ("store", "no"), "quote": ("store", "quoteSent"), "cancel": ("customer", "cancelled")},
         "quoteNeed": {"quote": ("store", "quoteSent"), "no": ("store", "no"), "cancel": ("customer", "cancelled")},
         "quoteSent": {"accept": ("customer", None), "change": ("customer", "quoteNeed"), "quote": ("store", "quoteSent"), "no": ("store", "no"), "cancel": ("customer", "cancelled")},
         "pay": {"paid": ("customer", "paying"), "cancel": ("customer", "cancelAsk"), "no": ("store", None)},
         "paying": {"got": ("store", "yes"), "gotNo": ("store", "pay"), "cancel": ("customer", "cancelAsk")},
         "yes": {"prep": ("store", "prep"), "paid": ("customer", "yes"), "got": ("store", "yes"), "cancel": ("customer", "cancelAsk"), "no": ("store", None)},
         "prep": {"ready": ("store", "ready"), "paid": ("customer", "prep"), "got": ("store", "prep"), "cancel": ("customer", "cancelAsk")},
         "ready": {"start": ("store", "going"), "paid": ("customer", "ready"), "got": ("store", "ready")},
         "going": {"done": ("store", "came"), "paid": ("customer", "going"), "got": ("store", "going")},
         "came": {"paid": ("customer", "came"), "got": ("store", "came"), "review": ("customer", "came"), "reply": ("store", "came"), "dispute": ("customer", "disputed")},
         "cancelAsk": {"cancelYes": ("store", None), "cancelNo": ("store", None)},
         "refundDue": {"refunded": ("store", "refunded"), "dispute": ("customer", "disputed")}}
STEPS = tuple(sorted({k for v in MOVES.values() for k in v}))
SAYS = {"asked": "Asked", "quoteNeed": "Quote needed", "quoteSent": "Quote sent", "pay": "Advance due", "paying": "Payment said, provider to confirm", "yes": "Confirmed", "prep": "In preparation", "ready": "Ready",
        "going": "In progress", "came": "Completed", "cancelAsk": "Cancellation asked", "cancelled": "Cancelled", "refundDue": "Refund pending", "refunded": "Refunded", "disputed": "Disputed", "no": "The provider can't", "missed": "Missed"}
PAPERS = ("quotation", "confirmation", "proforma", "invoice", "receipt_advance", "receipt_final", "settlement", "credit_note", "refund")
CODES = {"quotation": "QUO", "confirmation": "CON", "proforma": "PRO", "invoice": "INV", "receipt_advance": "RCA", "receipt_final": "RCF", "settlement": "SET", "credit_note": "CRN", "refund": "RFD"}      # the plain number while gst_series numbering is off
ADMIN_STEPS = ("outsideYes", "outsideNo", "refund", "refunded", "disputeClose", "cancel")


# ---------------------------------------------------------------- switches, kinds, the provider's setup
def on(db: Session, u: M.User | None, s: ST | None = None) -> bool: return B.on(db, u, "shop", s) and B.on(db, u, "catering", s)
def part(db: Session, u: M.User | None, key: str, s: ST | None = None) -> bool: return on(db, u, s) and B.on(db, u, C.PARTS[key], s)
def parts(db: Session, u: M.User | None, s: ST | None = None) -> dict: return {k: part(db, u, k, s) for k in C.PARTS}
def need(db: Session, u: M.User, s: ST | None = None) -> None:
    if not on(db, u, s): raise HTTPException(404, "Not available")

def kinds(db: Session) -> dict:
    """What the admin typed over the base lists (names only, never money)."""
    r = db.get(M.KV, (NS, "kinds")); own = r.value if r and isinstance(r.value, dict) else {}
    out = {k: ({**v, **own[k]} if isinstance(v, dict) and isinstance(own.get(k), dict) else own[k] if k in own else v) for k, v in C.KINDS_BASE.items()}
    for k in ("licences", "footer", "staffing"): out[k] = {m: {**(C.KINDS_BASE[k].get(m) or {}), **(v if isinstance(v, dict) else {})} for m, v in {**C.KINDS_BASE[k], **(own.get(k) or {})}.items()}
    return out

def module_of(s: ST) -> str: return "event_plan" if s.kind == "event_plan" else "catering" if is_cater(s) else "restaurant" if s.kind == "restaurant" else "shop"
def licences(db: Session, s: ST, ks: dict | None = None) -> list[dict]:
    """The checked papers a customer may see on this page: only kinds the admin shows for this module, only when they stand right. Never the file, never a number."""
    from . import shop_needs as N
    ks = ks or kinds(db); shown = ks["licences"].get(module_of(s)) or {}
    return [{"paper": p["paper"], "name": p["name"], "verified": True, "ends": p.get("until"), "checkedAt": p.get("at")} for p in N.look(db, s)["papers"] if shown.get(p["paper"]) and p["state"] == "right"]
def notice(db: Session, s: ST, ks: dict | None = None) -> dict | None:
    f = (ks or kinds(db))["footer"].get(module_of(s)) or {}; return {"text": f["text"]} if f.get("on") and f.get("text") else None

def setup_of(s: ST) -> dict: return (s.settings or {}).get("catering") or {}
def is_cater(s: ST | None) -> bool: return bool(s) and (s.kind in C.KINDS or bool(setup_of(s).get("on")))
def kind_of(s: ST) -> str: return "event_plan" if s.kind == "event_plan" else "catering"
def c_of(r: BK) -> dict: return (r.data or {}).get("cater") or {}
def put(r: BK, **v) -> None: r.data = {**(r.data or {}), "cater": {**c_of(r), **v}}
def times_of(db: Session, s: ST | None) -> dict: return {k: rule(db, k, s) for k in C.TIMES_KEYS}
def gst_bps(db: Session, s: ST) -> int | None:
    """The provider's own GST rate: only with a GST number; the admin's rate for catering, else what the provider typed."""
    from .tax_rules import rate_for
    if not B.gst_no(db, s): return None
    r = rate_for(db, "catering"); return r if r is not None else setup_of(s).get("gstBps")

def where_of(s: ST, uid: str, event: str | None = None, style: str | None = None) -> dict: return {**SP.where_of(s, uid), "category": [x for x in (kind_of(s), event, style) if x]}
def rules_at(db: Session, at: int) -> list[dict]: return [{**x, "until": None} for x in SP.rules(db) if MO._live(x, at)]
def _day(ms: int) -> date: return datetime.fromtimestamp(ms / 1000, B.IST).date()
def _ms(d: date, hhmm: str = "00:00") -> int: h, m = (int(x) for x in hhmm.split(":")); return int(datetime(d.year, d.month, d.day, h, m, tzinfo=B.IST).timestamp() * 1000)

def _count(db: Session, s: ST, d: date, but: str | None = None) -> int:
    a, z = _ms(d), _ms(d + timedelta(days=1))
    return db.scalar(select(func.count()).select_from(BK).where(BK.store_id == s.id, BK.state.in_(LIVE), BK.from_at >= a, BK.from_at < z, *([BK.id != but] if but else []))) or 0

def per_day(db: Session, s: ST) -> int: return int(setup_of(s).get("perDay") or rule(db, "caterPerDay", s) or 1)
def free_day(db: Session, s: ST, d: date, now: int, but: str | None = None) -> tuple[bool, str]:
    if d.isoformat() in (setup_of(s).get("blocked") or []): return False, "The provider is not free that day"
    if _ms(d, "23:59") - now < (rule(db, "caterAheadH", s) or 0) * C.HOUR and not setup_of(s).get("urgentOk"): return False, "Too soon for this provider"
    if _count(db, s, d, but) >= per_day(db, s): return False, "The provider is fully booked that day"
    return True, ""


class ItemIn(BaseModel): id: str | None = Field(None, max_length=40); name: str = Field(min_length=2, max_length=80); group: str = Field("other", max_length=20); amount: int = Field(ge=0, le=MO.MOST); per: Literal[C.PER] = "event"; veg: bool | None = None; about: str = Field("", max_length=300)
class MenuIn(BaseModel): id: str | None = Field(None, max_length=40); name: str = Field(min_length=2, max_length=80); kind: Literal["veg", "nonveg", "mixed"] = "mixed"; items: list[str] = Field(default_factory=list, max_length=60); perGuest: dict = Field(default_factory=dict); slabs: list[dict] = Field(default_factory=list, max_length=12); includes: list[str] = Field(default_factory=list, max_length=20); about: str = Field("", max_length=300)
class RateIn(BaseModel): perHour: int | None = Field(None, ge=0, le=MO.MOST); minHours: int | None = Field(None, ge=0, le=24); overtimeAfterH: int | None = Field(None, ge=1, le=24); overtimeBps: int | None = Field(None, ge=0, le=20_000); meals: int | None = Field(None, ge=0, le=MO.MOST)
class TravelIn(BaseModel): perKm: int | None = Field(None, ge=0, le=MO.MOST); fixed: int | None = Field(None, ge=0, le=MO.MOST); freeKm: int | None = Field(None, ge=0, le=1000); vehicle: int | None = Field(None, ge=0, le=MO.MOST); outstationPerDay: int | None = Field(None, ge=0, le=MO.MOST); stayPerNight: int | None = Field(None, ge=0, le=MO.MOST)
class TeamIn(BaseModel): role: str = Field(max_length=20); name: str = Field(min_length=2, max_length=60); photo: str | None = Field(None, max_length=200); experience: str = Field("", max_length=120); skills: list[str] = Field(default_factory=list, max_length=12); languages: list[str] = Field(default_factory=list, max_length=6); areas: list[str] = Field(default_factory=list, max_length=20); phone: str | None = Field(None, max_length=16)
class PictureIn(BaseModel): kind: str = Field(max_length=12); url: str = Field(max_length=200); caption: str = Field("", max_length=120)
class SetupIn(BaseModel):
    on: bool | None = None; type: Literal[C.TYPES] | None = None; cuisines: list[str] | None = Field(None, max_length=20); events: list[str] | None = Field(None, max_length=20); styles: list[str] | None = Field(None, max_length=10); diets: list[str] | None = Field(None, max_length=12); services: list[str] | None = Field(None, max_length=10)
    guests: dict | None = None; minValue: int | None = Field(None, ge=0, le=MO.MOST); aheadDays: int | None = Field(None, ge=0, le=60); perDay: int | None = Field(None, ge=1, le=50); travelKm: int | None = Field(None, ge=1, le=2000); areas: list[str] | None = Field(None, max_length=60); urgentOk: bool | None = None
    menus: list[MenuIn] | None = Field(None, max_length=40); packages: list[MenuIn] | None = Field(None, max_length=40); items: list[ItemIn] | None = Field(None, max_length=120); rates: dict | None = None; slabs: list[dict] | None = Field(None, max_length=12); gstOnTop: bool | None = None; gstBps: int | None = Field(None, ge=0, le=4000)
    staffRates: dict[str, RateIn] | None = None; travel: TravelIn | None = None; prep: dict | None = None; blocked: list[str] | None = Field(None, max_length=120); team: list[TeamIn] | None = Field(None, max_length=60); gallery: list[PictureIn] | None = Field(None, max_length=80); policy: dict | None = None; about: str | None = Field(None, max_length=600)

def _ids(rows: list[dict], prefix: str) -> list[dict]: return [{**x, "id": x.get("id") or M.nid(prefix)} for x in rows]
def _money_dict(d: dict | None, keys: tuple, most: int = MO.MOST) -> dict:
    out = {}
    for k in keys:
        v = (d or {}).get(k)
        if v is not None: out[k] = MO.whole(v, k, 0, most)
    return out
def _slabs(ss: list[dict]) -> list[dict]:
    out = []
    for x in ss:
        if not isinstance(x, dict) or x.get("from") is None: raise HTTPException(422, "A slab is: from, to, and the prices")
        out.append({"from": MO.whole(x["from"], "From", 1, 100_000), "to": MO.whole(x["to"], "To", 1, 100_000) if x.get("to") is not None else None, **_money_dict(x, ("veg", "nonveg", "perGuest"))})
    if any(a["to"] is not None and a["to"] < a["from"] for a in out): raise HTTPException(422, "A slab ends before it starts")
    return out

def clean(db: Session, s: ST, b: SetupIn) -> dict:
    """The setup as it is kept: lists checked against the admin's kinds, every amount a whole number of paise, ids given to menus and items."""
    ks = kinds(db); have = setup_of(s); d = b.model_dump(exclude_none=True)
    for key, name in (("events", "events"), ("styles", "styles"), ("diets", "diets"), ("services", "services")):
        if key in d and (bad := set(d[key]) - set(ks[name])): raise HTTPException(422, f"Unknown {name[:-1]}: {sorted(bad)[0]}")
    if "cuisines" in d and (bad := set(d["cuisines"]) - set(ks["cuisines"])): raise HTTPException(422, f"Unknown cuisine: {sorted(bad)[0]}")
    if "guests" in d: d["guests"] = {k: MO.whole(v, k, 1, 100_000) for k, v in d["guests"].items() if k in ("least", "most") and v is not None}; (lambda g: g.get("least") and g.get("most") and g["least"] > g["most"] and (_ for _ in ()).throw(HTTPException(422, "Smallest more than biggest")))(d["guests"])
    if "rates" in d: d["rates"] = _money_dict(d["rates"], ("veg", "nonveg", "mixed"))
    if "slabs" in d: d["slabs"] = _slabs(d["slabs"])
    for key in ("menus", "packages"):
        if key in d:
            for m in d[key]: m["perGuest"] = _money_dict(m.get("perGuest"), ("veg", "nonveg")); m["slabs"] = _slabs(m.get("slabs") or [])
            d[key] = _ids(d[key], "cm")
    if "items" in d:
        if bad := {x["group"] for x in d["items"]} - set(C.GROUPS): raise HTTPException(422, f"Unknown group: {sorted(bad)[0]}")
        d["items"] = _ids(d["items"], "ci")
    if "staffRates" in d and (bad := set(d["staffRates"]) - set(ks["roles"])): raise HTTPException(422, f"Unknown role: {sorted(bad)[0]}")
    if "team" in d and (bad := {x["role"] for x in d["team"]} - set(ks["roles"]) - {"owner"}): raise HTTPException(422, f"Unknown role: {sorted(bad)[0]}")
    if "gallery" in d and (bad := {x["kind"] for x in d["gallery"]} - set(ks["galleryKinds"])): raise HTTPException(422, f"Unknown kind of picture: {sorted(bad)[0]}")
    if "blocked" in d:
        for x in d["blocked"]: date.fromisoformat(x)
    if "prep" in d: d["prep"] = {k: MO.whole(v, k, 0, 720) for k, v in d["prep"].items() if k in ("menuFinalH", "guestsFinalH", "advanceH", "finalH", "prepH", "arriveMin", "setupMin", "cleanupMin") and v is not None}
    if "policy" in d: d["policy"] = {k: str(v)[:1000] for k, v in d["policy"].items() if k in ("cancel", "terms")}
    if "on" in d and s.kind not in C.KINDS and s.kind != "restaurant": raise HTTPException(422, "Only a restaurant switches catering on; others are caterers or planners by kind")
    return {**have, **d}

def public_setup(x: dict, owner: bool) -> dict:
    """What a customer sees: no phone numbers, no money settings the engine alone uses."""
    team = [{k: v for k, v in t.items() if owner or k != "phone"} for t in x.get("team") or []]
    return {**{k: v for k, v in x.items() if owner or k not in ("gstBps", "urgentOk")}, "team": team}

def desk_of(db: Session, s: ST) -> dict:
    rows = list(db.scalars(select(BK).where(BK.store_id == s.id, BK.data["cater"].is_not(None)).order_by(BK.from_at.desc()).limit(500))); by: dict = {}
    for r in rows: by[r.state] = by.get(r.state, 0) + 1
    owed = sum(c_of(r).get("price", {}).get("owed", 0) for r in rows if r.state == "came" and not c_of(r).get("settled"))
    try:
        from . import catering_money as CM
        owed = CM.owed(db, s.id)
    except ImportError: pass
    plan = db.scalar(select(S.ShopPlanUse).join(S.ShopPlan, S.ShopPlan.id == S.ShopPlanUse.plan_id).where(S.ShopPlanUse.store_id == s.id, S.ShopPlan.side == "catering", S.ShopPlanUse.until_at > M.now_ms()).order_by(S.ShopPlanUse.until_at.desc()).limit(1))
    rv = reviews_of(rows)
    return {"enquiries": by.get("asked", 0) + by.get("quoteNeed", 0), "quotes": by.get("quoteSent", 0) + by.get("approval", 0), "byState": by, "next": [r.id for r in sorted((r for r in rows if r.state in ("yes", "prep", "ready", "going")), key=lambda r: r.from_at)[:5]], "owed": owed,
            "plan": {"name": db.get(S.ShopPlan, plan.plan_id).name, "until": plan.until_at} if plan else None, "reviews": {"count": rv["count"], "stars": rv["stars"]}, "fees": []}

def reviews_of(rows: list[BK]) -> dict:
    rs = [c_of(r)["review"] for r in rows if c_of(r).get("review")]; asp: dict = {}
    for v in rs:
        for k, n in (v.get("stars") or {}).items(): asp.setdefault(k, []).append(n)
    return {"count": len(rs), "stars": round(sum(asp.get("overall", [])) / len(asp["overall"]), 1) if asp.get("overall") else None, "aspects": {k: round(sum(v) / len(v), 1) for k, v in asp.items()}}

def stars_done(db: Session, ids: list[str]) -> tuple[dict, dict]:
    if not ids: return {}, {}
    done = dict(db.execute(select(BK.store_id, func.count()).where(BK.store_id.in_(ids), BK.state == "came").group_by(BK.store_id)).all())
    rows = list(db.scalars(select(BK).where(BK.store_id.in_(ids), BK.state == "came"))); by: dict = {}
    for r in rows: by.setdefault(r.store_id, []).append(r)
    return {sid: reviews_of(xs)["stars"] for sid, xs in by.items()}, done

def per_guest_from(x: dict) -> int | None:
    ps = [v for m in (x.get("menus") or []) + (x.get("packages") or []) for v in (m.get("perGuest") or {}).values() if v] + [v for v in (x.get("rates") or {}).values() if v]
    return min(ps) if ps else None

def card(db: Session, s: ST, x: dict, stars, done, km: float | None, free: bool | None = None) -> dict:
    g = x.get("guests") or {}
    return {"id": s.id, "kind": kind_of(s), "name": s.name, "logo": s.logo, "type": x.get("type"), "cuisines": x.get("cuisines") or [], "events": x.get("events") or [], "styles": x.get("styles") or [], "diets": x.get("diets") or [], "guests": {"least": g.get("least"), "most": g.get("most")},
            "perGuestFrom": per_guest_from(x), "minValue": x.get("minValue"), "km": round(km, 1) if km is not None else None, "lat": s.lat, "lng": s.lng, "stars": stars, "done": done, "free": free, "travelKm": x.get("travelKm"), "town": s.town, "district": s.district, "site": s.site_url, "loopvibSite": (s.settings or {}).get("siteUrl"), "about": x.get("about") or s.about}

def _providers(db: Session, kind: str | None = None) -> list[ST]:
    q = select(ST).where(ST.state == "open")
    rows = db.scalars(q.where(ST.kind.in_(tuple(C.KINDS))) if kind is None else q.where(ST.kind == kind) if kind == "event_plan" else q.where(ST.kind.in_(("catering", "restaurant")))).all()
    return [s for s in rows if is_cater(s) and (kind is None or kind_of(s) == kind)]


# ---------------------------------------------------------------- customer: find
@router.get("/catering/start")
def start(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What is on, the lists some open provider has, the person's own provider pages and saved providers."""
    if not on(db, u): return {"on": False}
    ks = kinds(db); have = [s for s in _providers(db) if on(db, u, s)]; got = lambda key: {v for s in have for v in setup_of(s).get(key) or []}      # noqa: E731
    from .map_shapes import map_tiles
    mine = [s.id for s in db.scalars(select(ST).where(ST.owner_id == u.id)) if s.kind in C.KINDS or s.kind == "restaurant"]; r = db.get(M.KV, (NS, f"saved:{u.id}"))
    return {"on": True, "parts": parts(db, u), "kinds": [{"id": k, "name": v} for k, v in ks["kinds"].items()], "events": [{"id": k, "name": v} for k, v in ks["events"].items() if k in got("events")], "cuisines": sorted(got("cuisines")),
            "styles": [{"id": k, "name": v} for k, v in ks["styles"].items() if k in got("styles")], "diets": [{"id": k, "name": v} for k, v in ks["diets"].items() if k in got("diets")], "services": [{"id": k, "name": v} for k, v in ks["services"].items()], "mine": mine, "saved": (r.value or {}).get("ids", []) if r else [], "map": map_tiles(db)}

@router.get("/catering/providers")
def providers(kind: str = Query("", max_length=12), q: str = Query("", max_length=60), pin: str = Query("", max_length=6), lat: float | None = Query(None, ge=-90, le=90), lng: float | None = Query(None, ge=-180, le=180), event: str = Query("", max_length=20), cuisine: str = Query("", max_length=40),
              diet: str = Query("", max_length=20), style: str = Query("", max_length=20), guests: int = Query(0, ge=0, le=100_000), veg: Literal["", "veg", "nonveg", "mixed"] = "", day: date | None = None, budget: int = Query(0, ge=0, le=MO.MOST), sort: Literal["near", "price", "stars"] = "near",
              u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    anywhere(db, u, "catering"); now = M.now_ms(); out = []
    for s in _providers(db, kind or None):
        if not on(db, u, s): continue
        x = setup_of(s); g = x.get("guests") or {}; km = B.km(lat, lng, s.lat, s.lng) if lat is not None and lng is not None else None
        if q and q.lower() not in f"{s.name} {s.town} {' '.join(x.get('cuisines') or [])} {' '.join(x.get('events') or [])}".lower(): continue
        if pin and pin not in (x.get("areas") or []) and s.pin != pin: continue
        if km is not None and x.get("travelKm") and km > x["travelKm"]: continue
        if event and event not in (x.get("events") or []) or cuisine and cuisine not in (x.get("cuisines") or []) or diet and diet not in (x.get("diets") or []) or style and style not in (x.get("styles") or []): continue
        if guests and (g.get("least") and guests < g["least"] or g.get("most") and guests > g["most"]): continue
        if veg in ("nonveg", "mixed") and kind_of(s) == "catering" and not any((m.get("perGuest") or {}).get("nonveg") for m in (x.get("menus") or []) + (x.get("packages") or [])) and not (x.get("rates") or {}).get("nonveg"): continue
        p = per_guest_from(x)
        if budget and p is not None and p > budget: continue
        out.append((s, x, km, free_day(db, s, day, now)[0] if day else None))
    stars, done = stars_done(db, [s.id for s, *_ in out]); rows = [card(db, s, x, stars.get(s.id), done.get(s.id, 0), km, fr) for s, x, km, fr in out]
    key = {"near": lambda c: (c["km"] is None, c["km"] or 0), "price": lambda c: (c["perGuestFrom"] is None, c["perGuestFrom"] or 0), "stars": lambda c: (-(c["stars"] or 0), -c["done"])}[sort]
    return {"rows": sorted(rows, key=key)[:100]}

@router.get("/catering/providers/{sid}")
def one_provider(sid: str, lat: float | None = Query(None, ge=-90, le=90), lng: float | None = Query(None, ge=-180, le=180), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = store_for(db, u, sid, "catering")
    if not is_cater(s): raise HTTPException(404, "Not available at this store")
    x = setup_of(s); stars, done = stars_done(db, [s.id]); rows = list(db.scalars(select(BK).where(BK.store_id == s.id, BK.state == "came").order_by(BK.from_at.desc()).limit(200)))
    portfolio = [{"event": c_of(r).get("eventName"), "guests": (c_of(r).get("guests") or {}).get("billed"), "day": r.from_at, "photos": (c_of(r).get("portfolio") or {}).get("photos", [])} for r in rows if (c_of(r).get("portfolio") or {}).get("share")][:30]
    rv = reviews_of(rows); recent = [{"stars": c_of(r)["review"].get("stars"), "text": c_of(r)["review"].get("text", ""), "at": c_of(r)["review"].get("at"), "reply": c_of(r)["review"].get("reply")} for r in rows if c_of(r).get("review")][:20]
    return {**card(db, s, x, stars.get(s.id), done.get(s.id, 0), B.km(lat, lng, s.lat, s.lng) if lat is not None and lng is not None else None), **{k: v for k, v in public_setup(x, False).items() if k in ("areas", "services", "menus", "packages", "items", "team", "gallery", "policy", "staffRates", "travel", "prep", "gstOnTop")},
            "portfolio": portfolio, "reviews": {**rv, "recent": recent}, "canChat": s.owner_id != u.id and not B.seller_gone(db, u, s), "parts": parts(db, u, s), "hours": s.hours, "licences": licences(db, s), "notice": notice(db, s)}

@router.get("/catering/licences/{sid}")
def store_licences(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Badges and the footer line for any open store's page (caterer, planner, restaurant, shop): what the admin shows, only when checked."""
    need(db, u); s = db.get(ST, sid[:40])
    if not s or s.state != "open": raise HTTPException(404, "Store not found")
    return {"module": module_of(s), "licences": licences(db, s), "notice": notice(db, s)}

@router.get("/catering/providers/{sid}/days")
def days(sid: str, month: str = Query(pattern=r"^20\d\d-(0[1-9]|1[0-2])$"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = store_for(db, u, sid, "catering"); y, m = (int(x) for x in month.split("-")); now = M.now_ms(); out = []; earliest = None
    for d in range(1, calendar.monthrange(y, m)[1] + 1):
        dd = date(y, m, d); ok, why = free_day(db, s, dd, now); out.append({"day": dd.isoformat(), "free": ok, "why": why or None})
        if ok and earliest is None: earliest = dd.isoformat()
    return {"days": out, "earliest": earliest, "perDay": per_day(db, s)}


# ---------------------------------------------------------------- customer: price and book
class StaffIn(BaseModel): role: str = Field(max_length=20); count: int = Field(ge=1, le=500); hours: int = Field(4, ge=1, le=24)
class ExtraIn(BaseModel): name: str = Field(min_length=2, max_length=80); amount: int = Field(ge=0, le=MO.MOST)
class Need(BaseModel):
    event: str = Field(max_length=20); day: date; from_: str = Field("18:00", alias="from", pattern=r"^([01]\d|2[0-3]):[0-5]\d$"); until: str = Field("22:00", pattern=r"^([01]\d|2[0-3]):[0-5]\d$"); lat: float | None = Field(None, ge=-90, le=90); lng: float | None = Field(None, ge=-180, le=180); pin: str = Field("", max_length=6); address: str = Field("", max_length=300)
    guests: dict = Field(default_factory=dict); menuId: str | None = Field(None, max_length=40); packageId: str | None = Field(None, max_length=40); custom: list[dict] = Field(default_factory=list, max_length=60); items: list[dict] = Field(default_factory=list, max_length=60); diet: list[str] = Field(default_factory=list, max_length=12)
    style: str | None = Field(None, max_length=20); services: list[str] = Field(default_factory=list, max_length=10); staff: list[StaffIn] = Field(default_factory=list, max_length=12); extras: list[ExtraIn] = Field(default_factory=list, max_length=20); code: str | None = Field(None, max_length=24); note: str = Field("", max_length=600)
    model_config = {"populate_by_name": True}
class BookIn(Need): key: str = Field(pattern=r"^[\w-]{8,60}$"); total: int = Field(ge=0, le=MO.MOST); quote: bool = False; remind: bool = True

def _at(b: Need) -> tuple[int, int]:
    a, z = _ms(b.day, b.from_), _ms(b.day, b.until)
    return a, z if z > a else z + C.DAY

def _offer(db: Session, u: M.User, s: ST, goods: int, w: dict, now: int, code: str | None) -> dict | None:
    if not B.on(db, u, "shopOffers", s): return None
    os_ = [o for o in B.offers(db) if o["by"] == "store" and (o["scope"] or {}).get("store") == s.id]; used, off, _ = MO._offer(os_, goods, 0, w, now, (code or "").strip().upper() or None)
    if code and not any((o.get("code") or "") == code.strip().upper() for o in os_): raise HTTPException(404, "This code isn't valid here")
    return {"off": off, "name": used.get("name") if used else None, "id": used["id"] if used else None} if off else None

def quote_for(db: Session, u: M.User, s: ST, b: Need, now: int, fixed: int | None = None, discount: int = 0, at: int | None = None) -> dict:
    """The engine with everything of this store and this person read in: rules, switches, times, distance, GST and the offer."""
    ks = kinds(db); x = setup_of(s); a, z = _at(b)
    if b.event not in (x.get("events") or []) and b.event not in ks["events"]: raise HTTPException(422, "Choose an event from the list")
    if b.style and b.style not in ks["styles"]: raise HTTPException(422, "Choose a style from the list")
    if bad := set(b.diet) - set(ks["diets"]): raise HTTPException(422, f"Unknown diet: {sorted(bad)[0]}")
    km = B.km(b.lat, b.lng, s.lat, s.lng) if b.lat is not None and b.lng is not None else None
    if km is not None and x.get("travelKm") and km > x["travelKm"]: raise HTTPException(409, f"This provider comes up to {x['travelKm']} km")
    w = where_of(s, u.id, b.event, b.style); rs = rules_at(db, at or now); ps = parts(db, u, s); need_ = {**b.model_dump(by_alias=True, exclude={"key", "total", "quote", "remind"}), "at": a, "until": z, "extras": [e.model_dump() for e in b.extras], "staff": [t.model_dump() for t in b.staff]}
    food_guess = 0; off = None
    q = C.price(x, need_, rs, w, a, now, km=km, gst_bps=gst_bps(db, s), fixed=fixed, discount=discount, parts={"staff": ps["staff"], "travel": ps["travel"], "fees": ps["fees"]}, times=times_of(db, s), kinds=ks, estimated=not c_of_km_fixed(x), offer=None)
    if o := _offer(db, u, s, q["total"], w, now, b.code): off = o; q = C.price(x, need_, rs, w, a, now, km=km, gst_bps=gst_bps(db, s), fixed=fixed, discount=discount, parts={"staff": ps["staff"], "travel": ps["travel"], "fees": ps["fees"]}, times=times_of(db, s), kinds=ks, estimated=not c_of_km_fixed(x), offer=o)
    del food_guess; return {**q, "offer": off, "eventName": ks["events"].get(b.event, b.event), "kind": kind_of(s), "at": a, "until": z, "rulesAt": at or now}
def c_of_km_fixed(x: dict) -> bool: return False      # a distance is estimated from the map until the provider confirms it (catering_routes.move: "yes" with km)

@router.post("/catering/providers/{sid}/price")
def price(sid: str, b: Need, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = store_for(db, u, sid, "catering")
    if not is_cater(s): raise HTTPException(404, "Not available at this store")
    now = M.now_ms(); q = quote_for(db, u, s, b, now); a, _ = _at(b); ok, why = free_day(db, s, b.day, now)
    return {**q, "free": ok, "why": why or None, "urgent": q["deadlines"]["urgent"]}

def make(db: Session, u: M.User, s: ST, b: BookIn, q: dict, state: str) -> BK:
    a, z = _at(b); now = M.now_ms(); sealed = encrypt(B.json.dumps({"address": b.address, "pin": b.pin, "lat": b.lat, "lng": b.lng})) if b.address or b.lat is not None else None
    c = {"kind": kind_of(s), "event": b.event, "eventName": q["eventName"], "style": b.style, "guests": q["guests"], "menu": {"menuId": b.menuId, "packageId": b.packageId, "custom": b.custom}, "items": b.items, "staff": [t.model_dump() for t in b.staff], "diet": b.diet, "services": b.services, "extras": [e.model_dump() for e in b.extras],
         "place": sealed, "pin": b.pin, "km": q["km"], "estimated": q["estimated"], "price": q, "asked": q, "quotes": [], "pay": {"said": {}, "confirmed": {}, "outside": True}, "deadlines": q["deadlines"], "history": [{"state": state, "at": now, "by": "customer", "why": None}], "papers": [], "need": b.model_dump(by_alias=True, exclude={"key", "total", "quote", "remind"}, mode="json")}
    r = BK(store_id=s.id, user_id=u.id, key=b.key, what=f"{'Event' if kind_of(s) == 'event_plan' else 'Catering'}: {q['eventName']}"[:120], from_at=a, until_at=z, people=min(q["guests"]["billed"], 2_000_000_000), note=b.note.strip(), state=state, code=encrypt(f"{secrets.randbelow(10**6):06d}"), data={"cater": c, "remind": b.remind, "minutes": (z - a) // C.MIN})
    db.add(r); db.flush(); return r

@router.post("/catering/providers/{sid}/book")
def book(sid: str, b: BookIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    from .routes_meetings import check_words
    from .routes_trust import assert_not_restricted
    from .shop_cases import must_buy
    from .shop_plan_limits import take as in_plan
    kv_lock(db, "shopbook_once", u.id, {})
    if old := db.scalar(select(BK).where(BK.user_id == u.id, BK.key == b.key)): db.commit(); return view(db, old, u, False)
    assert_not_restricted(u); must_buy(db, u); s = store_for(db, u, sid, "catering")
    if not is_cater(s): raise HTTPException(404, "Not available at this store")
    if s.owner_id == u.id: raise HTTPException(400, "That's your own page")
    if b.quote and not part(db, u, "quotes", s): raise HTTPException(404, "Quotes aren't open here")
    if b.note: check_words(loose=(b.note, b.address))
    s = db.get(ST, s.id, with_for_update=True, populate_existing=True); now = M.now_ms(); a, _ = _at(b)
    if a <= now: raise HTTPException(422, "That time is past")
    C.lead_ok(times_of(db, s), a, now, bool(setup_of(s).get("urgentOk")))
    ok, why = free_day(db, s, b.day, now)
    if not ok: raise HTTPException(409, why)
    if db.scalar(select(func.count()).select_from(BK).where(BK.user_id == u.id, BK.store_id == s.id, BK.state.in_(LIVE))) >= 5: raise HTTPException(409, "You have 5 open bookings here. Call one off first")
    if not in_plan(db, s, "bookings"): raise HTTPException(409, "This provider can't take new bookings now")
    q = quote_for(db, u, s, b, now)
    if not b.quote and q["total"] != b.total: raise HTTPException(409, {"code": "price_changed", "message": "The price is different now. Look at it again", "price": q})
    r = make(db, u, s, b, q, "quoteNeed" if b.quote else "asked"); told(db, r, s, "quoteNeed" if b.quote else "asked", "store", f"{r.what}, {K.when(a)}")
    audit(db, u.handle, "cater.book", f"{r.id} store={s.id} >{r.state}"); db.commit(); return view(db, r, u, False)


# ---------------------------------------------------------------- the booking
def _ours(db: Session, u: M.User, bid: str, lock: bool = False) -> tuple[BK, bool]:
    r, store = K._mine(db, u, bid, lock=lock)
    if not c_of(r): raise HTTPException(404, "Booking not found")
    return r, store

def told(db: Session, r: BK, s: ST, step: str, side: str, body: str = "") -> None:
    """One notice for a step, through catering_talk when it is there (keyed, once), else the plain notice path."""
    try:
        from . import catering_talk as T
        T.notify(db, r, step, {"store": "p", "customer": "c", "both": "b"}.get(side, "auto")); return
    except ImportError: pass
    who = [r.user_id] if side == "customer" else B.people_of(db, s, "orders") if side == "store" else [r.user_id, *B.people_of(db, s, "orders")]
    for i in who:
        if i: tell(db, i, SAYS.get(step, step.capitalize()), body or f"{r.what}, {K.when(r.from_at)}", "CateringBooking", r.id)

def moves_of(db: Session, r: BK, store: bool) -> list[str]:
    who = "store" if store else "customer"; c = c_of(r); now = M.now_ms(); out = []
    for step, (w, _) in MOVES.get(r.state, {}).items():
        if w != who: continue
        if step == "review" and (c.get("review") or now > (r.until_at or r.from_at) + (rule(db, "caterReviewD", None) or 14) * C.DAY): continue
        if step == "reply" and not (c.get("review") and not c["review"].get("reply")): continue
        if step == "paid" and r.state in PAID_FROM and (c.get("pay") or {}).get("said", {}).get("final"): continue
        if step == "got" and r.state in PAID_FROM and not ({"advance", "final"} & set((c.get("pay") or {}).get("said", {})) - set((c.get("pay") or {}).get("confirmed", {}))): continue
        if step == "accept" and r.state == "quoteSent" and (c.get("quotes") or [{}])[-1].get("until", now + 1) < now: continue
        if step in ("cancel",) and r.state in ("prep",) and now > r.from_at: continue
        out.append(step)
    return out

def view(db: Session, r: BK, u: M.User, store: bool) -> dict:
    from .leaving import gone_for
    s = db.get(ST, r.store_id); c = c_of(r); cu = db.get(M.User, r.user_id) if store and r.user_id else None; now = M.now_ms(); pay = c.get("pay") or {}; price_ = c.get("price") or {}
    place = None
    if c.get("place") and (store and r.state in PAID_FROM or not store):
        try: place = B.json.loads(decrypt(c["place"]))
        except Exception: place = None
    return {"id": r.id, "storeId": s.id, "kind": c.get("kind"), "store": {"name": s.name, "logo": s.logo, "phoneOk": False}, "customer": {"name": (cu.name or cu.handle) if cu and not gone_for(u, cu) else None} if store else None, "event": c.get("event"), "eventName": c.get("eventName"), "day": _day(r.from_at).isoformat(), "from": r.from_at, "until": r.until_at,
            "guests": c.get("guests"), "menu": c.get("menu"), "style": c.get("style"), "services": c.get("services"), "staff": c.get("staff"), "diet": c.get("diet"), "items": c.get("items"), "extras": c.get("extras"), "place": place, "km": c.get("km"), "estimated": c.get("estimated"), "note": r.note,
            "state": r.state, "says": SAYS.get(r.state, r.state), "history": c.get("history") or [], "price": price_ if store else {k: v for k, v in price_.items() if k != "owed"} | {"lines": [l for l in price_.get("lines", []) if l.get("payer") != "provider" or store]},
            "quotes": c.get("quotes") or [], "pay": {"advance": price_.get("advance"), "balance": price_.get("balance"), "said": pay.get("said", {}), "confirmed": pay.get("confirmed", {}), "outside": True, "outsideOk": pay.get("outsideOk")}, "deadlines": c.get("deadlines"), "chatId": f"cvc_{r.id}"[:40],
            "papers": [{k: v for k, v in p.items() if k != "lines"} for p in c.get("papers") or []], "moves": moves_of(db, r, store), "canReview": "review" in moves_of(db, r, store), "review": c.get("review"), "refund": c.get("refund"), "code": decrypt(r.code) if not store and r.state in ("yes", "prep", "ready", "going") and r.code else None, "madeAt": r.at, "now": now}

@router.get("/catering/bookings")
def bookings(side: Literal["mine", "store"] = "mine", storeId: str = Query("", max_length=40), past: bool = False, skip: int = Query(0, ge=0, le=5000), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u); now = M.now_ms(); q = select(BK).where(BK.data["cater"].is_not(None))
    if side == "mine": q = q.where(BK.user_id == u.id)
    else:
        s = db.get(ST, storeId[:40])
        if not s or (s.owner_id != u.id and not B.role_in(db, u, s)): raise HTTPException(404, "Store not found")
        q = q.where(BK.store_id == s.id)
    q = q.where(BK.until_at < now if past else BK.until_at >= now).order_by(BK.from_at.asc() if not past else BK.from_at.desc()).offset(skip).limit(50)
    return {"rows": [view(db, r, u, side == "store") for r in db.scalars(q)]}

@router.get("/catering/bookings/{bid}")
def one(bid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): r, store = _ours(db, u, bid); return view(db, r, u, store)

class StepIn(BaseModel):
    note: str = Field("", max_length=600); which: Literal["advance", "final"] | None = None; amount: int | None = Field(None, ge=0, le=MO.MOST); how: Literal["upi", "cash", "bank", "card", "other"] | None = None; photos: list[str] = Field(default_factory=list, max_length=5)
    discount: int | None = Field(None, ge=0, le=MO.MOST); extras: list[ExtraIn] = Field(default_factory=list, max_length=20); guests: dict | None = None; km: float | None = Field(None, ge=0, le=5000); stars: dict | None = None; text: str = Field("", max_length=1000); share: bool = False

def _hist(r: BK, to: str, by: str, why: str | None = None) -> None:
    c = c_of(r); put(r, history=[*(c.get("history") or []), {"state": to, "at": M.now_ms(), "by": by, "why": why}][-60:]); r.state, r.state_at = to, M.now_ms()
    if why: r.why = why[:300]

def _after(q: dict) -> str: return "pay" if q.get("advance") else "yes"
def _paid(c: dict) -> int: return sum(int(x.get("amount") or 0) for x in (c.get("pay") or {}).get("confirmed", {}).values())

def paper(db: Session, r: BK, s: ST, kind: str, q: dict | None = None, title: str | None = None) -> dict | None:
    """A numbered paper from a frozen price; never changed once written. Through gst_series when numbering is on, else a plain number of this booking."""
    from .gst_series import assign
    c = c_of(r); v = sum(1 for p in c.get("papers") or [] if p["kind"] == kind) + 1; now = M.now_ms(); q = q or c.get("price") or {}
    try: no = assign(db, f"cater:{r.id}:{kind}:{v}"[:80], "cn" if kind in ("credit_note", "refund") else "inv", now, False)
    except Exception: no = None
    no = no or f"{CODES[kind]}-{r.id[-6:].upper()}-{v}"
    rows = [[l["name"], l["basis"], l["amount"], l.get("payer"), l.get("to"), l.get("tax", 0)] for l in q.get("lines", []) if not l.get("info")]
    p = {"kind": kind, "no": no, "at": now, "v": v, "title": title or kind.replace("_", " ").capitalize(), "provider": {"name": s.name, "gstin": B.gst_no(db, s), "address": s.address}, "customer": r.user_id, "booking": r.id, "event": f"{r.what}, {K.when(r.from_at)}", "total": q.get("total", 0), "fees": q.get("fees", 0), "tax": sum(x[5] for x in rows), "lines": rows,
         **({"refund": c.get("refund")} if kind in ("refund", "credit_note") else {}), **({"paid": c.get("pay", {}).get("confirmed", {})} if kind.startswith("receipt") or kind == "invoice" else {})}
    put(r, papers=[*(c.get("papers") or []), p]); return p

def papers_on(db: Session, u: M.User | None, s: ST) -> bool: return part(db, u, "pdfs", s)

@router.post("/catering/bookings/{bid}/{step}")
def move(bid: str, step: Literal[STEPS], b: StepIn | None = None, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """A running booking goes on when the switch is off. What may be done now is `moves`, and asked again here."""
    from .routes_meetings import check_words
    b = b or StepIn(); r, store = _ours(db, u, bid, lock=True); s = db.get(ST, r.store_id); c = c_of(r); now = M.now_ms(); note = b.note.strip()
    if step not in moves_of(db, r, store): raise HTTPException(409, "This isn't possible for this booking now")
    if note or b.text: check_words(loose=tuple(x for x in (note, b.text) if x))
    who = "provider" if store else "customer"; to = MOVES[r.state][step][1]; w = where_of(s, r.user_id or "", c.get("event"), c.get("style")); pdfs = papers_on(db, u, s)
    if step == "yes":
        q = c.get("price") or {}
        if b.km is not None: put(r, km=b.km, estimated=False)      # the provider confirms the distance: the frozen price stands, the mark goes
        to = _after(q); put(r, yesAt=now, deadlines={**(c.get("deadlines") or {}), "advanceBy": now + (rule(db, "caterAdvanceH", s) or 24) * C.HOUR})      # the price the customer saw stands; a changed price goes as a quote
        if pdfs: paper(db, r, s, "confirmation", title="Booking confirmation")
    elif step == "quote":
        if len(c.get("quotes") or []) >= (rule(db, "caterQuotesMost", s) or 6): raise HTTPException(409, "No more versions: talk in the chat and the provider sends a fresh booking")
        nb = Need.model_validate(c["need"]); nb.extras = [*nb.extras, *b.extras]; q = quote_for(db, db.get(M.User, r.user_id), s, nb, now, discount=b.discount or 0, at=(c.get("price") or {}).get("rulesAt"))
        v = len(c.get("quotes") or []) + 1; qs = [{**x, "state": "old"} if x.get("state") == "sent" else x for x in c.get("quotes") or []]
        put(r, quotes=[*qs, {"v": v, "at": now, "by": who, "price": q, "total": q["total"], "perGuest": q["perGuest"], "note": note, "state": "sent", "until": now + (rule(db, "caterQuoteH", s) or 72) * C.HOUR}])
        if pdfs: paper(db, r, s, "quotation", q, "Quotation" if v == 1 else f"Revised quotation {v}")
    elif step == "accept":
        qs = c.get("quotes") or []
        if r.state == "quoteSent":
            if not qs or qs[-1].get("state") != "sent": raise HTTPException(409, "There is no quote to accept")
            if qs[-1].get("until", now + 1) < now: raise HTTPException(409, "This quote has run out. Ask for a fresh one")
            put(r, price=qs[-1]["price"], quotes=[*qs[:-1], {**qs[-1], "state": "accepted"}], guests=qs[-1]["price"]["guests"])
        to = _after(c_of(r)["price"]); put(r, yesAt=now, deadlines={**(c.get("deadlines") or {}), "advanceBy": now + (rule(db, "caterAdvanceH", s) or 24) * C.HOUR})
        if pdfs: paper(db, r, s, "confirmation", title="Booking confirmation")
    elif step == "change":
        if len(note) < 3: raise HTTPException(400, "Write what should change")
        qs = c.get("quotes") or []; put(r, quotes=[*qs[:-1], {**qs[-1], "state": "changed", "change": note}] if qs else [], changeAsk=note)
    elif step == "paid":
        if not b.which: raise HTTPException(422, "Which payment: the advance or the balance?")
        if b.which == "advance" and r.state not in ("pay",) and (c.get("pay") or {}).get("said", {}).get("advance"): raise HTTPException(409, "The advance was said already")
        said = {**(c.get("pay") or {}).get("said", {}), b.which: {"at": now, "amount": b.amount if b.amount is not None else (c["price"]["advance"] if b.which == "advance" else c["price"]["balance"]), "how": b.how or "other", "note": note, "photos": b.photos[:5]}}
        put(r, pay={**(c.get("pay") or {}), "said": said}); to = "paying" if r.state == "pay" else r.state
        try:
            from . import catering_money as CM
            CM.outside(db, r, b.which, said[b.which], by=u.handle)
        except (ImportError, HTTPException): pass      # the customer's word is kept on the booking either way; the money module's row is extra
    elif step == "got":
        pay = c.get("pay") or {}; open_ = [k for k in ("advance", "final") if k in pay.get("said", {}) and k not in pay.get("confirmed", {})]; which = b.which if b.which in open_ else (open_[0] if open_ else None)
        if not which: raise HTTPException(409, "Nothing was said paid")
        put(r, pay={**pay, "confirmed": {**pay.get("confirmed", {}), which: {"at": now, "amount": b.amount if b.amount is not None else pay["said"][which]["amount"]}}}); to = "yes" if r.state == "paying" else r.state
        if pdfs: paper(db, r, s, f"receipt_{which}", title=f"Receipt: {'advance' if which == 'advance' else 'balance'}")
        if r.state == "paying" and pdfs: paper(db, r, s, "proforma", title="Pro forma invoice")
    elif step == "gotNo": put(r, pay={**(c.get("pay") or {}), "said": {k: v for k, v in (c.get("pay") or {}).get("said", {}).items() if k != "advance"}, "noWhy": note})
    elif step == "no":
        if len(note) < 3: raise HTTPException(400, "Write why. The customer sees it")
        to = to or ("refundDue" if _paid(c) else "cancelled")
        if _paid(c): put(r, refund={"paid": _paid(c), "keeps": 0, "back": _paid(c), "why": "The provider called it off"})
    elif step == "cancel":
        if r.state in ("pay", "paying", "yes", "prep"): put(r, was=r.state, cancelWhy=note)
    elif step == "cancelYes":
        paid = _paid(c); hours = max(0.0, (r.from_at - now) / C.HOUR); rf = C.refund_for((c.get("price") or {}).get("total", 0), paid, hours, rules_at(db, (c.get("price") or {}).get("rulesAt") or now), w, r.from_at)
        put(r, refund={**rf, "hoursBefore": round(hours, 1), "at": now}); to = "refundDue" if rf["back"] > 0 else "cancelled"
        if pdfs and paid: paper(db, r, s, "credit_note", title="Credit note")
    elif step == "cancelNo": to = c.get("was") or "yes"; put(r, cancelNo=note)
    elif step == "refunded":
        put(r, refund={**(c.get("refund") or {}), "paidAt": now, "how": b.how or "other", "note": note})
        if pdfs: paper(db, r, s, "refund", title="Refund")
    elif step == "done":
        put(r, portfolio={"share": b.share, "photos": b.photos[:5]}, doneAt=now)
        if pdfs: paper(db, r, s, "invoice", title="Tax invoice" if B.gst_no(db, s) else "Invoice")
        try:
            from . import catering_money as CM
            put(r, settledNote=CM.on_done(db, r))
        except ImportError: pass
        except HTTPException as e: put(r, settledNote={"why": str(e.detail)[:200]})      # the wallet or payments are not open: finance follows the receivable, the event is still done
    elif step == "review":
        ks = kinds(db); stars = {k: int(v) for k, v in (b.stars or {}).items() if k in ks["aspects"] and isinstance(v, int) and 1 <= v <= 5}
        if "overall" not in stars: raise HTTPException(422, "Give the overall stars")
        put(r, review={"stars": stars, "text": b.text.strip(), "at": now}); db.add(M.Review(type="visit", author_id=u.id, target_id=s.id, rating=stars["overall"], text=b.text.strip(), context="catering", verified_purchase=True))
    elif step == "reply": put(r, review={**(c.get("review") or {}), "reply": b.text.strip(), "replyAt": now})
    elif step == "dispute":
        if len(b.text.strip()) < 3 and len(note) < 3: raise HTTPException(400, "Write what went wrong")
        put(r, was=r.state, dispute={"text": b.text.strip() or note, "at": now, "by": who})
        try:
            from . import catering_talk as T
            T.ticket(db, u, r, b.text.strip() or note, "catering")
        except ImportError: pass
    elif step in ("prep", "ready", "start"): pass
    old = r.state
    if to and to != r.state: _hist(r, to, who, note or None)
    if to == "pay" and old != "pay":      # LoopVib's own customer-side lines go through the usual payment rails (catering_money, vibeloop9); the provider's money never passes through us
        try:
            from . import catering_money as CM
            if (fo := CM.fees_order(db, db.get(M.User, r.user_id), r)) is not None: put(r, pay={**(c_of(r).get("pay") or {}), "fees": fo})
        except ImportError: pass
        except HTTPException as e: put(r, pay={**(c_of(r).get("pay") or {}), "fees": {"state": "later", "why": str(e.detail)[:200]}})      # payments not open yet (owner: nothing about payment unless the admin opens it): the booking goes on, the fee stays an open receivable
    elif step in ("quote", "paid", "got", "review", "reply", "gotNo", "change") and to == r.state: put(r, history=[*(c_of(r).get("history") or []), {"state": r.state, "at": now, "by": who, "why": step}][-60:])
    told(db, r, s, step if to == old else to, "customer" if store else "store", note or f"{r.what}, {K.when(r.from_at)}")
    audit(db, u.handle, f"cater.{step}", f"{r.id} store={s.id} {old}>{r.state}" + (f" · Why: {note}" if note else "")); db.commit(); return view(db, r, u, store)

@router.get("/catering/compare")
def compare(ids: str = Query(max_length=400), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not part(db, u, "quotes"): raise HTTPException(404, "Not available")
    rows = []
    for bid in [x for x in ids.split(",") if x][:8]:
        r = db.get(BK, bid[:40])
        if not r or r.user_id != u.id or not c_of(r): continue
        s = db.get(ST, r.store_id); c = c_of(r); q = (c.get("quotes") or [{}])[-1].get("price") or c.get("price") or {}; x = setup_of(s); stars, _ = stars_done(db, [s.id])
        rows.append({"bid": r.id, "provider": {"id": s.id, "name": s.name, "logo": s.logo}, "state": r.state, "total": q.get("total"), "perGuest": q.get("perGuest"), "fees": q.get("fees"), "menu": c.get("menu"), "services": c.get("services"), "delivery": next((l["amount"] for l in q.get("lines", []) if l["key"] in ("delivery", "travel")), 0),
                     "free": free_day(db, s, _day(r.from_at), M.now_ms(), r.id)[0], "cancel": (x.get("policy") or {}).get("cancel"), "stars": stars.get(s.id), "quoteV": (c.get("quotes") or [{}])[-1].get("v"), "until": (c.get("quotes") or [{}])[-1].get("until")})
    return {"rows": rows}

class SavedIn(BaseModel): ids: list[str] = Field(max_length=100)
@router.get("/catering/saved")
def saved(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u); r = db.get(M.KV, (NS, f"saved:{u.id}")); return {"ids": (r.value or {}).get("ids", []) if r else []}
@router.put("/catering/saved")
def put_saved(b: SavedIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    need(db, u); ids = [x[:40] for x in dict.fromkeys(b.ids) if db.get(ST, x[:40])]; r = kv_lock(db, NS, f"saved:{u.id}"); r.value = {"ids": ids}; db.commit(); return {"ids": ids}

@router.get("/catering/bookings/{bid}/papers")
def papers(bid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r, store = _ours(db, u, bid); return [{k: v for k, v in p.items() if k != "lines"} for p in c_of(r).get("papers") or []]

def _pdf(r: BK, kind: str, v: int, mine: bool) -> Response:
    """The paper as a PDF from its frozen rows. mine: the provider's or the admin's copy, with the lines the provider pays."""
    from .invoice_pdf import render_table
    ps = [p for p in c_of(r).get("papers") or [] if p["kind"] == kind]
    if not ps: raise HTTPException(404, "There is no such paper yet")
    p = next((x for x in ps if x["v"] == v), ps[-1])
    rows = [[n, basis, {"customer": "Customer", "provider": "Provider"}.get(payer, ""), {"provider": "To the provider", "loopvib": "To LoopVib"}.get(to, ""), PA.rupees(a)] for n, basis, a, payer, to, _ in p["lines"] if mine or payer != "provider"]
    below = [f"{p['title']} {p['no']}", f"Booking {p['booking']}", "The customer pays the provider directly. LoopVib's own fees are shown as such.", *( [f"GST inside: ₹{PA.rupees(p['tax'])}"] if p.get("tax") else ["No GST was taken"]), *([f"Refund: ₹{PA.rupees(p['refund']['back'])} of ₹{PA.rupees(p['refund']['paid'])}"] if p.get("refund") else [])]
    pdf = render_table({"title": f"{p['title']}: {p['event']}", "header": ["What", "Basis", "Who pays", "To whom", "Amount (₹)"], "rows": rows, "total": ["Total to the provider", "", "", "", PA.rupees(p["total"])], "above": [p["provider"]["name"], *( [f"GSTIN {p['provider']['gstin']}"] if p["provider"].get("gstin") else []), p["provider"].get("address") or ""], "below": below})
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{kind}-{p["no"]}.pdf"', "Cache-Control": "private, no-store"})

@router.get("/catering/bookings/{bid}/papers/{kind}.pdf")
def paper_pdf(bid: str, kind: Literal[PAPERS], v: int = Query(0, ge=0, le=99), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r, store = _ours(db, u, bid); return _pdf(r, kind, v, store)

@router.get("/admin/catering/bookings/{bid}/papers/{kind}.pdf")
def admin_paper_pdf(bid: str, kind: Literal[PAPERS], v: int = Query(0, ge=0, le=99), a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    """Staff read any paper of a booking (requirement 15: history for customer, provider and admin); the read is in the audit."""
    r = db.get(BK, bid[:40])
    if not r or not c_of(r): raise HTTPException(404, "Booking not found")
    audit(db, a.handle, "cater.admin.paper", f"{r.id} store={r.store_id} {kind}"); db.commit(); return _pdf(r, kind, v, True)


# ---------------------------------------------------------------- the provider's own page
def owner_store(db: Session, u: M.User, sid: str) -> ST:
    s = db.get(ST, sid[:40])
    if not s or (s.owner_id != u.id and B.role_in(db, u, s) not in ("manager", "owner")): raise HTTPException(404, "Store not found")
    if s.kind not in C.KINDS and s.kind != "restaurant": raise HTTPException(404, "This store takes no catering")
    if not on(db, u, s): raise HTTPException(404, "Not available")
    return s

@router.get("/catering/stores/{sid}")
def my_setup(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import shop_needs as N
    s = owner_store(db, u, sid); ks = kinds(db); return {"setup": public_setup(setup_of(s), True), "kinds": ks, "parts": parts(db, u, s), "kind": kind_of(s), "state": s.state, "reason": s.reason or None, "times": times_of(db, s), "papers": N.look(db, s), "shown": ks["licences"].get(module_of(s)) or {}, "notice": notice(db, s, ks)}

@router.put("/catering/stores/{sid}")
def put_setup(sid: str, b: SetupIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from .routes_meetings import check_words
    s = owner_store(db, u, sid); s = db.get(ST, s.id, with_for_update=True, populate_existing=True); new = clean(db, s, b)
    check_words(loose=tuple(x for x in (new.get("about"), *(m["name"] for m in new.get("menus") or []), *(i["name"] for i in new.get("items") or []), *((new.get("policy") or {}).values())) if x))
    old = setup_of(s); s.settings = {**(s.settings or {}), "catering": new}; audit(db, u.handle, "cater.setup", f"store={s.id} " + ", ".join(sorted(k for k in new if new[k] != old.get(k)))[:200]); db.commit()
    return {"setup": public_setup(new, True)}

@router.get("/catering/stores/{sid}/desk")
def desk(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): s = owner_store(db, u, sid); return desk_of(db, s)


# ---------------------------------------------------------------- admin
def _admin_on(db: Session) -> None:
    if not B.on(db, None, "catering"): raise HTTPException(404, "Catering is off")

def _month(month: str) -> tuple[int, int]:
    y, m = (int(x) for x in month.split("-")); a = _ms(date(y, m, 1)); z = _ms(date(y + (m == 12), m % 12 + 1, 1)); return a, z

def _row(db: Session, s: ST) -> dict:
    from . import shop_needs as N
    x = setup_of(s); plan = db.scalar(select(S.ShopPlanUse).join(S.ShopPlan, S.ShopPlan.id == S.ShopPlanUse.plan_id).where(S.ShopPlanUse.store_id == s.id, S.ShopPlan.side == "catering", S.ShopPlanUse.until_at > M.now_ms()).limit(1))
    return {"id": s.id, "kind": kind_of(s), "name": s.name, "owner": s.owner_id, "state": s.state, "reason": s.reason or None, "type": x.get("type"), "town": s.town, "district": s.district, "stateCode": s.state_code, "events": x.get("events") or [], "cuisines": x.get("cuisines") or [], "guests": x.get("guests") or {}, "team": len(x.get("team") or []),
            "menus": len(x.get("menus") or []) + len(x.get("packages") or []), "items": len(x.get("items") or []), "papers": N.look(db, s)["papers"], "fees": [], "plan": {"id": plan.plan_id, "until": plan.until_at} if plan else None, "site": s.site_url, "loopvibSite": (s.settings or {}).get("siteUrl"), "gstin": B.gst_no(db, s), "at": s.at}

@router.get("/admin/catering/overview")
def overview(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    ps = [s for s in db.scalars(select(ST).where(ST.kind.in_((*C.KINDS, "restaurant")))) if is_cater(s)]; by: dict = {}
    for s in ps: by[s.state] = by.get(s.state, 0) + 1
    rows = list(db.scalars(select(BK).where(BK.data["cater"].is_not(None)))); bs: dict = {}
    for r in rows: bs[r.state] = bs.get(r.state, 0) + 1
    a0, z0 = _month(datetime.now(B.IST).strftime("%Y-%m")); done = [r for r in rows if r.state == "came" and a0 <= r.state_at < z0]
    return {"on": B.on(db, None, "catering"), "parts": {k: B.on(db, None, v) for k, v in C.PARTS.items()}, "providers": by, "bookings": bs, "month": {"fees": sum((c_of(r).get("price") or {}).get("fees", 0) for r in done), "commission": sum((c_of(r).get("price") or {}).get("owed", 0) for r in done), "subscriptions": 0, "owed": sum((c_of(r).get("price") or {}).get("owed", 0) for r in rows if r.state == "came" and not c_of(r).get("settled"))},
            "open": {"disputes": bs.get("disputed", 0), "outside": sum(1 for r in rows if (c_of(r).get("pay") or {}).get("said") and not (c_of(r).get("pay") or {}).get("outsideOk")), "refunds": bs.get("refundDue", 0)}}

@router.get("/admin/catering/providers")
def admin_providers(kind: str = Query("", max_length=12), state: str = Query("", max_length=10), q: str = Query("", max_length=60), skip: int = Query(0, ge=0, le=5000), a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    ps = [s for s in db.scalars(select(ST).where(ST.kind.in_((*C.KINDS, "restaurant"))).order_by(ST.at.desc())) if is_cater(s) and (not kind or kind_of(s) == kind) and (not state or s.state == state) and (not q or q.lower() in f"{s.name} {s.town} {s.district}".lower())]
    return {"rows": [_row(db, s) for s in ps[skip:skip + 50]], "total": len(ps)}

class KindsIn(BaseModel): kinds: dict
@router.get("/admin/catering/kinds")
def admin_kinds(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)): return {"kinds": kinds(db), "base": C.KINDS_BASE}
@router.put("/admin/catering/kinds")
def put_kinds(b: KindsIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    """Names and lists only: nothing here is money. A key the base has not got is refused; a dict key is a name, a list key a list of names, staffing numbers of guests, slabs bands."""
    new = {}
    for k, v in b.kinds.items():
        if k not in C.KINDS_BASE or k == "kinds": raise HTTPException(422, f"Unknown list: {k}")
        base = C.KINDS_BASE[k]
        if isinstance(base, dict) and k not in ("staffing", "licences", "footer"):
            if not isinstance(v, dict) or any(not isinstance(x, str) or not 1 <= len(x) <= 40 for x in v.values()) or any(not isinstance(x, str) or not 1 <= len(x) <= 20 for x in v): raise HTTPException(422, f"{k}: id → name, short")
        elif k == "licences":
            if not isinstance(v, dict) or any(m not in C.LICENCES or not isinstance(d, dict) or any(not isinstance(x, str) or not 1 <= len(x) <= 40 or not isinstance(y, bool) for x, y in d.items()) for m, d in v.items()): raise HTTPException(422, "licences: module → paper → shown yes/no")
        elif k == "footer":
            if not isinstance(v, dict) or any(m not in C.LICENCES or not isinstance(d, dict) or set(d) - {"text", "on"} or not isinstance(d.get("text", ""), str) or len(d.get("text", "")) > 600 or not isinstance(d.get("on", False), bool) for m, d in v.items()): raise HTTPException(422, "footer: module → {text, on}")
        elif k == "staffing":
            if not isinstance(v, dict) or any(not isinstance(d, dict) or any(not isinstance(n, int) or not 0 <= n <= 10_000 for n in d.values()) for d in v.values()): raise HTTPException(422, "staffing: style → role → guests for one")
        elif k == "slabs":
            if not isinstance(v, list) or not 1 <= len(v) <= 20 or any(not isinstance(x, list) or len(x) != 2 or not isinstance(x[0], int) or not (x[1] is None or isinstance(x[1], int) and x[1] >= x[0]) for x in v): raise HTTPException(422, "slabs: [[from, to], …], the last to may be empty")
        elif not isinstance(v, list) or any(not isinstance(x, str) or not 1 <= len(x) <= 40 for x in v) or len(v) > 60: raise HTTPException(422, f"{k}: a list of names")
        new[k] = v
    r = kv_lock(db, NS, "kinds"); old = r.value or {}; r.value = {**old, **new}; audit(db, a.handle, "cater.kinds", ", ".join(sorted(new))[:200], before=old, after=r.value); db.commit(); return {"kinds": kinds(db)}

@router.get("/admin/catering/bookings")
def admin_bookings(kind: str = Query("", max_length=12), state: str = Query("", max_length=10), q: str = Query("", max_length=60), storeId: str = Query("", max_length=40), from_: int | None = Query(None, alias="from"), until: int | None = None, skip: int = Query(0, ge=0, le=5000), a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    qq = select(BK).where(BK.data["cater"].is_not(None)).order_by(BK.from_at.desc())
    if state: qq = qq.where(BK.state == state)
    if storeId: qq = qq.where(BK.store_id == storeId)
    if from_: qq = qq.where(BK.from_at >= from_)
    if until: qq = qq.where(BK.from_at < until)
    rows = [r for r in db.scalars(qq.limit(2000)) if (not kind or c_of(r).get("kind") == kind) and (not q or q.lower() in f"{r.what} {r.id}".lower())]
    out = []
    for r in rows[skip:skip + 50]:
        s = db.get(ST, r.store_id); c = c_of(r); p = c.get("price") or {}
        out.append({"id": r.id, "kind": c.get("kind"), "store": {"id": s.id, "name": s.name}, "customer": r.user_id, "what": r.what, "from": r.from_at, "until": r.until_at, "guests": c.get("guests"), "state": r.state, "says": SAYS.get(r.state), "total": p.get("total"), "fees": p.get("fees"), "owed": p.get("owed"), "pay": c.get("pay"), "refund": c.get("refund"), "dispute": c.get("dispute"),
                    "quotes": len(c.get("quotes") or []), "papers": [{k: v for k, v in x.items() if k != "lines"} for x in c.get("papers") or []], "history": c.get("history"), "madeAt": r.at})
    return {"rows": out, "total": len(rows)}

@router.post("/admin/catering/bookings/{bid}/{step}")
def admin_step(bid: str, step: Literal[ADMIN_STEPS], b: StepIn | None = None, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    b = b or StepIn(); r = db.get(BK, bid[:40], with_for_update=True, populate_existing=True)
    if not r or not c_of(r): raise HTTPException(404, "Booking not found")
    c = c_of(r); s = db.get(ST, r.store_id); now = M.now_ms(); note = b.note.strip(); old = r.state
    if step in ("outsideYes", "outsideNo"):
        if not (c.get("pay") or {}).get("said"): raise HTTPException(409, "Nothing was said paid")
        put(r, pay={**c["pay"], "outsideOk": step == "outsideYes", "outsideBy": a.handle, "outsideAt": now, "outsideWhy": note})
    elif step == "refund":
        if r.state not in ("cancelled", "came", "disputed", "cancelAsk"): raise HTTPException(409, "A refund is for a cancelled, disputed or finished booking")
        paid = _paid(c); back = b.amount if b.amount is not None else paid
        if back > paid: raise HTTPException(422, "More than was paid")
        put(r, refund={"paid": paid, "keeps": paid - back, "back": back, "by": a.handle, "why": note, "at": now}); _hist(r, "refundDue", "admin", note or None)
    elif step == "refunded":
        if r.state != "refundDue": raise HTTPException(409, "No refund is due")
        put(r, refund={**(c.get("refund") or {}), "paidAt": now, "by": a.handle, "note": note}); _hist(r, "refunded", "admin", note or None)
        if B.on(db, None, "cateringPdfs"): paper(db, r, s, "refund", title="Refund")
    elif step == "disputeClose":
        if r.state != "disputed": raise HTTPException(409, "Not disputed")
        if len(note) < 3: raise HTTPException(400, "Write how it was settled")
        put(r, dispute={**(c.get("dispute") or {}), "closedAt": now, "by": a.handle, "how": note}); _hist(r, c.get("was") or "came", "admin", note)
    elif step == "cancel":
        if r.state in OVER: raise HTTPException(409, "Already over")
        if len(note) < 3: raise HTTPException(400, "Write why")
        paid = _paid(c); put(r, refund={"paid": paid, "keeps": 0, "back": paid, "by": a.handle, "why": note, "at": now} if paid else c.get("refund")); _hist(r, "refundDue" if paid else "cancelled", "admin", note)
    told(db, r, s, step if r.state == old else r.state, "both", note or f"{r.what}, {K.when(r.from_at)}")
    audit(db, a.handle, f"cater.admin.{step}", f"{r.id} store={s.id} {old}>{r.state}" + (f" · Why: {note}" if note else "")); db.commit(); return {"id": r.id, "state": r.state, "pay": c_of(r).get("pay"), "refund": c_of(r).get("refund"), "history": c_of(r).get("history")}

@router.get("/admin/catering/money")
def admin_money(month: str = Query(pattern=r"^20\d\d-(0[1-9]|1[0-2])$"), kind: str = Query("", max_length=12), a: M.User = Depends(perm("shop_money.read")), db: Session = Depends(get_db)):
    a0, z0 = _month(month); rows = [r for r in db.scalars(select(BK).where(BK.data["cater"].is_not(None), BK.state == "came", BK.state_at >= a0, BK.state_at < z0)) if not kind or c_of(r).get("kind") == kind]
    fees, comm, outside = [], [], []
    for r in rows:
        c = c_of(r); p = c.get("price") or {}
        for l in p.get("lines", []):
            if l.get("to") == "loopvib" and l["amount"]: (fees if l["payer"] == "customer" else comm).append({"bid": r.id, "storeId": r.store_id, "key": l["key"], "name": l["name"], "amount": l["amount"], "tax": l.get("tax", 0), "at": r.state_at})
        if (c.get("pay") or {}).get("said"): outside.append({"bid": r.id, "storeId": r.store_id, "said": c["pay"]["said"], "confirmed": c["pay"].get("confirmed", {}), "ok": c["pay"].get("outsideOk"), "owed": p.get("owed", 0)})
    owed: dict = {}
    for r in db.scalars(select(BK).where(BK.data["cater"].is_not(None), BK.state == "came")):
        if not c_of(r).get("settled"): owed[r.store_id] = owed.get(r.store_id, 0) + (c_of(r).get("price") or {}).get("owed", 0)
    subs = [{"storeId": x.store_id, "planId": x.plan_id, "from": x.from_at, "until": x.until_at, "state": x.state} for x in db.scalars(select(S.ShopPlanUse).join(S.ShopPlan, S.ShopPlan.id == S.ShopPlanUse.plan_id).where(S.ShopPlan.side == "catering", S.ShopPlanUse.from_at >= a0, S.ShopPlanUse.from_at < z0))]
    return {"fees": fees, "commission": comm, "subscriptions": subs, "owed": [{"storeId": k, "amount": v} for k, v in owed.items() if v], "outside": outside, "sums": {"fees": sum(x["amount"] for x in fees), "commission": sum(x["amount"] for x in comm), "owed": sum(owed.values())}}

@router.get("/admin/catering/audit")
def admin_audit(storeId: str = Query("", max_length=40), bid: str = Query("", max_length=40), skip: int = Query(0, ge=0, le=5000), a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    rows = list(db.scalars(select(M.Audit).where(M.Audit.action.like("cater.%")).order_by(M.Audit.at.desc()).limit(3000))); out = []
    for x in rows:
        d = x.detail or ""; parts_ = d.split(" · Why: ", 1); head = parts_[0].split(); why = parts_[1] if len(parts_) > 1 else None
        b_ = head[0] if head and head[0].startswith(("sbk_", "bk_")) or (head and len(head[0]) > 8 and "=" not in head[0] and ">" not in head[0]) else None; sid = next((h[6:] for h in head if h.startswith("store=")), None); ch = next((h for h in head if ">" in h), None); old, new = (ch.split(">", 1) if ch else (None, None))
        if storeId and sid != storeId or bid and b_ != bid: continue
        out.append({"at": x.at, "who": x.actor, "what": x.action, "storeId": sid, "bid": b_, "old": old or None, "new": new or None, "reason": why})
    return {"rows": out[skip:skip + 100], "total": len(out)}
