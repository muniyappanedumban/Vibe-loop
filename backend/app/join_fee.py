"""The joining fee (owner, 17 Dec): a new account pays once before its home page. Names and answers: .coord/JOIN_API.md. Everything is OFF and no amount is set.

Only an account made while the switch is on gets a row: KV ("join", uid) {state: wait|open, why, kind, place, channel, order, amount, at, orders, back}. No row = open, so nobody who was here
before is asked for anything and nothing is migrated. It opens from the verified payment only (routes_money.mark_paid -> on_paid), once, and then stays open: a later price, place or switch never
closes it, and what happens after a refund is decided by staff. Nothing here is a ledger: orders, receipts, GST, refunds and reports are the existing ones, with the kinds in KINDS.

  GET  /me/join           what this account has to do, if anything          PUT /me/join/place      once
  POST /me/join/coupon    POST /me/join/pay {amount, coupon}                GET /me/join/access     the four things that stay apart, for "Account and payments"
  GET  /admin/join        GET /admin/join/people                            POST /admin/join/people/{uid} {to, reason}"""
import time
from typing import Callable, Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .india_types import INState
from .kvutil import kv_lock
from .perms import perm
from .pay_orders import PayError
from .security import audit, current_user, current_user_any

SWITCH = {"join": "joinFee", "second": "joinSecond", "creator": "joinEditions", "brand": "joinEditions"}
NAME = {"join": "Verification amount", "second": "Verification for another account", "creator": "Creator edition", "brand": "Brand edition"}
CODE = {"join": "join.joining_fee", "second": "join.another_account", "creator": "join.creator_edition", "brand": "join.brand_edition"}
KINDS = {"join": "join_fee", "second": "join_second", "creator": "edition_fee", "brand": "edition_fee"}      # what the order is called in the books
for _k in ("joinFee", "joinSecond", "joinEditions", "joinCoupons"): BASE["features"].setdefault(_k, False); META[_k] = ("core", "vibeloop5", "high", [])
NS, TEXTS = "join", ("subscription-policy", "refund-policy")
WAIT = "Pay the verification amount to open your account"
router = APIRouter(tags=["join"])

class Say(PayError):
    """Words for the person, the code for the app: in the answer and in the header."""
    def __init__(self, status: int, words: str, code: str): super().__init__(status, words, code); self.headers = {"X-Error-Code": code}
def shut() -> Say: return Say(403, WAIT, "join_fee")
def _val(r) -> dict: return r.value if r is not None and isinstance(r.value, dict) else {}      # a row nobody can read never closes an account

# ---------------------------------------------------------------- the gate: ONE list. What isn't here is closed while an account waits
FREE = ("/auth", "/app-config", "/config", "/me/config/effective", "/health", "/i18n", "/client-errors",                      # signing in and out, the app's own words
        "/me/join", "/pay", "/me/orders", "/me/invoices", "/me/refunds", "/me/refund-requests", "/raji/why",                   # paying, receipts, money back, why it is closed
        "/me/birth-date", "/me/signup-id", "/me/trust/docs", "/me/trust/files", "/me/consents", "/legal",                      # what has to be proved or read first
        "/me/phone", "/me/email", "/me/sessions", "/me/step-up", "/me/export", "/me/delete", "/me/standing",                   # the account itself: number, data, leaving
        "/support", "/speakup", "/me/emergency-info", "/me/help-now", "/help-now", "/addons/safe-arrival")                     # help, complaints, emergency

def free(path: str) -> bool: return path == "/me" or any(path == p or path.startswith(p + "/") for p in FREE)

_first: dict = {"at": 0.0, "ms": None}      # when the first account was asked to pay: everybody older is never looked up. Read again every few seconds
_open: dict[str, float] = {}

def _since(db: Session) -> int | None:
    if time.monotonic() - _first["at"] > 5:
        r = db.get(M.KV, (NS, "since"), populate_existing=True); _first.update(at=time.monotonic(), ms=_val(r).get("at"))
    return _first["ms"]

def closed(db: Session, u: M.User, path: str = "") -> bool:
    """Asked at every signed-in request (security._auth, signed_in) and by the websocket. True: this account waits and the address isn't on the list."""
    if u.role != "creator" or (path and free(path)): return False
    since = _since(db)
    if since is None or (u.created_at or 0) < since or _open.get(u.id, 0) > time.monotonic(): return False
    r = db.get(M.KV, (NS, u.id))
    if _val(r).get("state") == "wait" and _by_itself(db, u, r.value) is None: return True
    if len(_open) > 50_000: _open.clear()
    _open[u.id] = time.monotonic() + 30; return False

# ---------------------------------------------------------------- who, how much
def _on(db: Session, u: M.User | None, kind: str) -> bool:
    from .money_pauses import shown
    from .realtime import feature
    return feature(db, u, SWITCH[kind]) is True and shown(db, u, KINDS[kind])      # paid kinds need payments to be active too

def payable(db: Session) -> bool:
    """Can anybody pay at this moment? Live payments stopped, every gateway off or without keys: nobody can, so nobody is kept waiting for it."""
    from . import connect, sandbox
    from .routes_money import checkout_provider, usable
    from .pay_direct import can
    return can(db, None, KINDS["join"]) or usable(db, checkout_provider(db)) or sandbox.enabled() and not connect.global_state(db).get("emergencyOff")

def missing(db: Session) -> list[dict]:
    """The words nobody has published yet. While there is one, no fee is taken from anybody."""
    from .legal_versions import published_version
    out = []
    for s in TEXTS:
        p = db.get(M.Page, s)
        if published_version(db, s) is None or not p or "[DRAFT" in (p.body or ""): out.append({"slug": s, "title": (p.title if p else "") or s.replace("-", " ").capitalize(), "words": f"{(p.title if p else '') or s} is not written and published yet"})
    return out

def may_turn_on(db: Session, before: dict | None, after: dict | None) -> None:
    """Asked by every settings change (routes_config): these switches go on only when the words are there. OFF always goes."""
    old, new = ((x or {}).get("features") or {} for x in (before, after))
    if any(new.get(k) is True and old.get(k) is not True for k in set(SWITCH.values())) and (m := missing(db)):
        raise HTTPException(409, f"The joining fee can't be turned on yet. {'. '.join(x['words'] for x in m)}. See Company and legal")

def turned_off(db: Session, layer: str, before: dict | None, after: dict | None) -> None:
    """A switch went OFF: who waits at this moment is open for good, also when it goes on again before they look in. Only the time is kept; _by_itself reads it."""
    from .money_pauses import MAIN
    old, new = ((x or {}).get("features") or {} for x in (before, after)); now = M.now_ms()
    ks = [k for k in (MAIN, "joinFee", "joinSecond", "pay_join_fee", "pay_join_second") if old.get(k, BASE["features"][k] if layer == "base" else None) is True and new.get(k, BASE["features"][k] if layer == "base" else None) is not True]
    if ks and _since(db) is not None: r = kv_lock(db, NS, "off"); r.value = {**(r.value or {}), **{k: {**(r.value or {}).get(k, {}), layer: now} for k in ks}}

def _was_off(db: Session, u: M.User, kind: str, at: int) -> bool:
    v = _val(db.get(M.KV, (NS, "off")))
    if not v: return False
    hits = {l for k in ("payments", SWITCH[kind], f"pay_{KINDS[kind]}") for l, t in (v.get(k) or {}).items() if t >= at}
    if "base" in hits or f"user:{u.id}" in hits: return True
    if not hits: return False
    from .config_resolver import resolve
    w = resolve(db, u).get("resolvedFor", {}); return any(l.partition(":")[2] == str(w.get(l.partition(":")[0], "\0")) for l in hits)

# ---------------------------------------------------------------- what the admin decides (Z2 point 6)
PLACES = {"states": "state", "zones": "zone", "districts": "district", "cities": "city", "pins": "area"}
DEFAULTS = {"store": False, "minors": False, "refund": None, "places": {"all": False, **{k: [] for k in PLACES}}, "placeCounts": "says"}

def settings(db: Session) -> dict:
    v = _val(db.get(M.KV, (NS, "settings"))); return {**DEFAULTS, **{k: v[k] for k in DEFAULTS if k in v}, "places": {**DEFAULTS["places"], **(v.get("places") or {})}}

def asked(s: dict, w: dict) -> bool:
    """Is the fee asked at this place? Nothing chosen = nowhere."""
    return s["places"]["all"] or any(str(w.get(f) or "").casefold() in {str(x).casefold() for x in s["places"][k]} for k, f in PLACES.items() if w.get(f))

def place_fields(db: Session, s: dict, kind: str) -> list[str]:
    """What has to be known about the place before a price can be said; empty = the place changes nothing."""
    from . import price_book as PB
    rs = [] if s["placeCounts"] == "one" else PB.rules(db, CODE[kind]); pl = s["places"]; out = set()
    if not pl["all"]: out |= {PLACES[k] for k in PLACES if pl[k]}
    for r in rs: out |= {PB.OWN[k][0] for k in ("areas", "cities", "districts") if r.get(k)} | ({"state"} if r.get("states") else set()) | ({"zone"} if r.get("zones") else set())
    return [f for f in ("state", "district", "city", "pin") if f in {"pin" if x == "area" else "state" if x == "zone" else x for x in out} or f == "state" and out]

def kind_of(db: Session, u: M.User) -> str:
    from . import phone_accounts as PA
    f = PA.first_of(db, u) if PA.on(db) else None
    return "second" if f is not None and f.id != u.id else "join"

def _zone(db: Session, st: str, p: dict) -> str:
    from . import config_resolver as R
    return R.zone_for("IN", R.zones(db), st, p.get("district", ""), p.get("pin", ""))

def _where(db: Session, u: M.User, place: dict | None) -> dict:
    p = place or {}; st = p.get("state") or ((u.profile or {}).get("state") or getattr(u, "state", "") or "").strip().upper()
    return {"person": u.id, "state": st, "district": p.get("district", ""), "city": p.get("city", ""), "area": p.get("pin", ""), "zone": _zone(db, st, p), "now": M.now_ms()}

def amount(db: Session, u: M.User, kind: str, place: dict | None = None) -> int:
    """Paise, GST inside, for this person and place: a rule counts even when the general price is off. 0 = free."""
    from . import price_book as PB
    if not _on(db, u, kind): return 0
    i = db.get(PB.PriceItem, CODE[kind]); w = _where(db, u, place); s = settings(db); general = i.price if i and i.active else 0
    if kind in ("join", "second") and not asked(s, w): return 0
    if s["placeCounts"] == "one": w = {**w, "state": "", "district": "", "city": "", "area": "", "zone": ""}      # one price for all; a price for one person still counts
    r = PB.rule_for(db, CODE[kind], w)
    return r["price"] if r else general

def _cheaper(db: Session, u: M.User, kind: str, place: dict | None, s: dict) -> bool:
    """Would the place they said make it cheaper, or free, than elsewhere? Then staff look first (placeCounts "checked")."""
    from . import price_book as PB
    i = db.get(PB.PriceItem, CODE[kind]); rs = PB.rules(db, CODE[kind])
    if any(u.id in (r.get("people") or []) for r in rs): return False
    most = max([i.price if i and i.active else 0, *(r["price"] for r in rs if not r.get("people"))]); return amount(db, u, kind, place) < most

def _need(db: Session, u: M.User, kind: str) -> str | None:
    from .adult import birth_of, is_minor
    from .signup_id import state as idp
    s = settings(db)
    if not is_minor(u) and birth_of(u) is None: return "birthDate"      # nobody under 18 pays, so the age comes before the price
    if idp(db, u) != "open": return "idProof"
    if kind == "join" and not _on(db, u, "join"):                       # only another account costs something: whose number it is decides which one this is
        from . import phone_accounts as PA
        if PA.on(db) and not PA.has_mobile(db, u): return "phone"
    if is_minor(u):
        from .routes_trust import gc_json
        g = gc_json(db, u)
        if g["required"] and g["status"] != "granted": return "parentConsent"
    v = _val(db.get(M.KV, (NS, u.id))); p = v.get("place"); fs = place_fields(db, s, kind)
    if fs and not p and (fs != ["state"] or not _where(db, u, None)["state"]): return "place"
    if fs and s["placeCounts"] == "checked" and not v.get("placeOk") and _cheaper(db, u, kind, p, s): return "placeCheck"
    return None

def _by_itself(db: Session, u: M.User, v: dict, kind: str | None = None) -> str | None:
    """Why a waiting account is open without paying, or None."""
    from .adult import is_minor
    s = settings(db)
    if is_minor(u) and not s["minors"]: return "minor"
    if v.get("channel") == "play" and not s["store"]: return "store"
    if not (_on(db, u, "join") or _on(db, u, "second")) or missing(db) or not payable(db): return "off"
    kind = kind or kind_of(db, u)
    if _was_off(db, u, kind, v.get("at") or 0): return "off"
    if not _on(db, u, kind):      # each account follows its own kind; only a number that isn't known yet can still make it another account
        return None if _need(db, u, kind) == "phone" else "off"
    return None if _need(db, u, kind) or amount(db, u, kind, v.get("place")) > 0 else "free"

# ---------------------------------------------------------------- the account
def mark_new(db: Session, u: M.User, channel: str | None = None) -> None:
    """From the sign-up routes, after the account has its id. Nothing is written while the switches are off or a text is missing. Doesn't commit."""
    if u.role != "creator" or not (_on(db, u, "join") or _on(db, u, "second")) or missing(db) or not payable(db): return
    r = kv_lock(db, NS, u.id)
    if not r.value: r.value = {"state": "wait", "at": M.now_ms(), "channel": "play" if channel == "play" else "", "orders": {}}
    s = kv_lock(db, NS, "since"); at = u.created_at or M.now_ms(); s.value = {"at": min(at, (s.value or {}).get("at", at))}; db.flush()

def channel_of(req: Request | None) -> str: return "play" if req is not None and (req.headers.get("x-app-channel") or "").strip().lower() == "play" else ""

def _settle(db: Session, u: M.User) -> dict:
    """The row as it is now; opened for good when nothing has to be paid. Commits when it writes."""
    r = db.get(M.KV, (NS, u.id), populate_existing=True); v = dict(_val(r)) or {"state": "open", "why": "old"}
    if v.get("state") != "wait" or not (why := _by_itself(db, u, v)): return v
    r = kv_lock(db, NS, u.id); v = dict(r.value)
    if v["state"] == "wait": v = {**v, "state": "open", "why": why, "openAt": M.now_ms(), "kind": kind_of(db, u)}; r.value = v; audit(db, u.handle, "join.open", f"{u.id} {why}")
    db.commit(); return v

def state(db: Session, u: M.User) -> str:
    if u.suspended: return "stopped"
    r = db.get(M.KV, (NS, u.id)); return "wait" if u.role == "creator" and _val(r).get("state") == "wait" and _by_itself(db, u, r.value) is None else "open"

def _tax(db: Session, n: int) -> tuple[int | None, float | None]:
    from . import gst
    from .tax_rules import rate_for
    if not gst.on(db) or (bps := rate_for(db, "join_fee")) is None: return None, None
    return gst.split_inclusive(n, bps)[1], bps / 100

def _last(db: Session, u: M.User, v: dict) -> M.Order | None:
    ids = list(v.get("orders") or {}); return db.scalar(select(M.Order).where(M.Order.id.in_(ids), M.Order.user_id == u.id).order_by(M.Order.at.desc()).limit(1)) if ids else None

def _texts(db: Session, u: M.User) -> list[dict]:
    from .legal_versions import ACC, published_version
    out = []
    for s in TEXTS: n = published_version(db, s); a = db.get(M.KV, (ACC, f"{s}:{u.id}")); out.append({"slug": s, "title": db.get(M.Page, s).title, "version": n, "accepted": bool(a and a.value["version"] == n)})
    return out

def view(db: Session, u: M.User) -> dict:
    from . import pay_words
    from .realtime import feature
    v = _settle(db, u); st = "stopped" if u.suspended else v["state"]; waits = st == "wait"
    kind = v.get("kind") or (kind_of(db, u) if waits else "join"); need = _need(db, u, kind) if waits else None; n = amount(db, u, kind, v.get("place")) if waits and not need else 0
    o = _last(db, u, v) if waits else None; tax, pct = _tax(db, n) if n else (None, None); p = v.get("place") or {}
    from .first_release import open_link
    from .money_limits import link_ttl_ms
    s = settings(db)
    return {"state": st, "why": None if waits else v.get("why", "old"), "kind": kind, "need": need,
            "fee": {"amount": n, "gst": tax, "gstPercent": pct, "currency": "INR", "place": ", ".join(x for x in (p.get("city"), p.get("district"), p.get("state")) if x) or None, "canSayPlace": not v.get("place") and not v.get("orders")} if n else None,
            "placeFields": place_fields(db, s, kind) if waits and need == "place" else [], "refund": s["refund"] if n else None,
            "pay": {"orderId": o.id, "status": _status(db, o), "payUrl": open_link(o.pay_url) if o.status == "created" else None, "at": o.at, "phase": pay_words.phase(db, o),
                    "until": o.at + link_ttl_ms(db, o.kind) if o.status == "created" and o.provider != "upi_direct" else None, "testMode": bool(o.test_mode)} if o else None,      # our own UPI ID has no page that closes
            "texts": _texts(db, u) if n else [], "coupons": bool(n) and feature(db, u, "joinCoupons") is True, "free": ["help", "export", "delete", "terms", "signout", "number", "emergency", "pay"],
            "paid": {"amount": v["amount"], "orderId": v["order"], "at": v["openAt"]} if v.get("why") == "paid" else None}

def _status(db: Session, o: M.Order) -> str:
    from .routes_my_orders import order_json
    return {"pending": o.status if o.status == "unknown" else "created"}.get(s := order_json(o, db)["status"], s)

def facts(db: Session, u: M.User) -> dict:
    """For RAJI's "why is this closed?": only reads."""
    st = state(db, u); r = db.get(M.KV, (NS, u.id)); v = r.value if r else {}; out = {"state": st, "why": v.get("why", "old") if st == "open" else None, "kind": v.get("kind") or "join", "amount": None, "currency": "INR", "need": None, "payment": None, "page": None}
    if st != "wait": return out
    k = kind_of(db, u); need = _need(db, u, k); o = _last(db, u, v); s = _status(db, o) if o else ""
    return {**out, "kind": k, "need": need, "amount": None if need else amount(db, u, k, v.get("place")), "payment": "checking" if s in ("unknown", "created") else "failed" if s in ("failed", "expired", "cancelled") else None, "page": "JoinFee"}

# ---------------------------------------------------------------- paying
def _open_page(db: Session, u: M.User, kind: str, ref: str, n: int) -> dict | None:
    """The payment page that is open for exactly this already: never a second one."""
    from .money_limits import link_ttl_ms
    o = db.scalar(select(M.Order).where(M.Order.user_id == u.id, M.Order.kind == KINDS[kind], M.Order.ref_id == ref, M.Order.amount == n, M.Order.status == "created", M.Order.pay_url.is_not(None), M.Order.at > M.now_ms() - link_ttl_ms(db, KINDS[kind])).order_by(M.Order.at.desc()).limit(1))
    return {"orderId": o.id, "payUrl": o.pay_url, "testMode": bool(o.test_mode), "amount": o.amount} if o else None

def _order(db: Session, u: M.User, kind: str, ref: str, n: int, note: str, created: Callable | None = None) -> dict:
    from .routes_money import create_order
    r = create_order(db, u, kind=KINDS[kind], ref_id=ref, creator_id=None, amount=n, currency="INR", provider=None, description=f"LoopVib: {NAME[kind]}", note=note, on_created=created)
    return {"orderId": r["orderId"], "payUrl": r["payUrl"], "testMode": r["testMode"], "amount": n}

class PlaceIn(BaseModel):
    model_config = {"str_strip_whitespace": True}
    state: INState; district: str = Field(default="", max_length=60); city: str = Field(default="", max_length=60); pin: str = Field(default="", pattern=r"^([1-9]\d{5})?$")
class CodeIn(BaseModel): code: str = Field(min_length=1, max_length=40)
class PayIn(BaseModel): amount: int = Field(ge=1, le=10_000_000); coupon: str | None = Field(default=None, max_length=40)

@router.get("/me/join")
def mine(u: M.User = Depends(current_user_any), db: Session = Depends(get_db)): return view(db, u)

def _waiting(db: Session, u: M.User) -> tuple[M.KV, dict, str]:
    """Locked, so two taps and a payment message take turns."""
    if _settle(db, u)["state"] != "wait": raise Say(409, "Your account is open already", "already_open")
    r = kv_lock(db, NS, u.id); v = dict(r.value)
    if v["state"] != "wait": db.rollback(); raise Say(409, "Your account is open already", "already_open")
    return r, v, kind_of(db, u)

@router.put("/me/join/place")
def place(b: PlaceIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Once: otherwise somebody could go round the places for the lowest price."""
    r, v, kind = _waiting(db, u)
    if v.get("place") or v.get("orders"): db.rollback(); raise Say(409, "Your place is set already. If it is wrong, write to us in Speak Up", "place_set")
    gone = [f for f in place_fields(db, settings(db), kind) if not getattr(b, f)]
    if gone: db.rollback(); raise Say(422, "Please add your " + " and ".join({"pin": "PIN code"}.get(f, f) for f in gone), "place_more")
    r.value = {**v, "place": b.model_dump()}; audit(db, u.handle, "join.place", f"{b.state} {b.district} {b.city} {b.pin}"[:200]); db.commit(); return view(db, u)

def _coupon(db: Session, u: M.User, code: str, kind: str, n: int, hold: bool = False) -> tuple[int, M.KV]:
    from . import coupons as CP
    from .realtime import feature
    if feature(db, u, "joinCoupons") is not True: raise HTTPException(404, "Not available")
    out = CP.price(db, u, code, kind, n, hold=hold)
    if kind not in out[1].value["plans"]: raise HTTPException(409, CP.NO)      # a code for every plan isn't one for joining: it has to name it
    return out

@router.post("/me/join/coupon")
def coupon(b: CodeIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .ratelimit import client_ip, enforce_write
    enforce_write("coupon", u.id, client_ip(req)); _, v, kind = _waiting(db, u); n = amount(db, u, kind, v.get("place")); out, _r = _coupon(db, u, b.code, kind, n); db.rollback(); return {"amount": out, "was": n}

@router.post("/me/join/pay")
def pay(b: PayIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import coupons as CP
    from .ratelimit import client_ip, enforce_write
    if b.coupon: enforce_write("coupon", u.id, client_ip(req))
    _, v, kind = _waiting(db, u)
    if need := _need(db, u, kind): db.rollback(); raise HTTPException(409, {"code": "need", "need": need, "message": "Something is needed before you pay"})
    ts = _texts(db, u)
    if not all(t["accepted"] for t in ts): db.rollback(); raise Say(409, "Please read and accept the words first", "accept_texts")
    n = amount(db, u, kind, v.get("place")); code = (b.coupon or "").strip().upper(); row = None
    if code and (o := db.scalar(select(M.Order).where(M.Order.user_id == u.id, M.Order.kind == KINDS[kind], M.Order.note == CP.note(code), M.Order.status == "created", M.Order.pay_url.is_not(None)).limit(1))) and (p := _open_page(db, u, kind, u.id, o.amount)): db.rollback(); return p
    if code: n, row = _coupon(db, u, code, kind, n, hold=True)
    if n != b.amount: db.rollback(); raise Say(409, "The price is another one now. Please look again", "price_changed")
    if p := _open_page(db, u, kind, u.id, n): db.rollback(); return p
    def made(o: M.Order):      # in the order's own transaction: what was agreed to, where, and for how much
        r = kv_lock(db, NS, u.id); x = dict(r.value)
        r.value = {**x, "orders": {**dict(list((x.get("orders") or {}).items())[-19:]), o.id: {"kind": kind, "amount": n, "place": x.get("place") or {"state": _where(db, u, None)["state"]}, "texts": {t["slug"]: t["version"] for t in ts}}}}
        if row is not None: row.value = {**row.value, "open": [*row.value["open"], o.id]}
    return _order(db, u, kind, u.id, n, CP.note(code) if code else kind, made)

def _money_back(db: Session, o: M.Order, why: str) -> None:
    """Asks the normal refund path; finance sends it. Once per order."""
    from . import models_recon as RR
    from .routes_recon import LIVE, refunded_sum
    left = o.amount - refunded_sum(db, o.id, LIVE)
    if left > 0: db.add(RR.Refund(order_id=o.id, amount=left, reason=why[:200], requested_by="system:join")); db.flush()
    from .pay_orders import alert
    alert(db, o, why)

def _tell(db: Session, uid: str, key: str, route: str) -> None:
    """In the app (and by push, like every notice). The words are the admin's (notice words). E-mail goes by pay_notices; nothing goes by SMS."""
    from .notice_words import lang_of, say
    title, body = say(db, key, lang_of(db, uid)); db.add(M.Notice(user_id=uid, kind="account", title=title, body=body, route=route))

def on_paid(db: Session, o: M.Order) -> None:
    """From mark_paid only, under the order's lock: the gateway has told the server. The second message of one payment never gets here."""
    if o.kind == "edition_fee":
        fn = _PAID.get((o.note or "").removeprefix("edition:"))
        if fn: fn(db, o)
        else: _money_back(db, o, "An edition was paid that nobody gives here")
        return
    r = kv_lock(db, NS, o.user_id); v = dict(r.value); now = M.now_ms()
    if v.get("state") != "wait": _money_back(db, o, "The verification amount was paid, but this account was open already"); return
    r.value = {**v, "state": "open", "why": "paid", "kind": "second" if o.kind == "join_second" else "join", "order": o.id, "amount": o.amount, "openAt": now}
    _tell(db, o.user_id, "join.paid", "Home")
    audit(db, "system", "join.open", f"{o.user_id} paid {o.id}")

def money_gone(db: Session, o: M.Order) -> None:
    """All of the payment went back (a refund or a lost dispute). The account stays open: staff decide."""
    if o.kind == "edition_fee":
        if fn := _BACK.get((o.note or "").removeprefix("edition:")): fn(db, o)
        return
    r = db.get(M.KV, (NS, o.user_id))
    if r and r.value.get("order") == o.id: r = kv_lock(db, NS, o.user_id); r.value = {**r.value, "back": M.now_ms()}; db.flush()

# ---------------------------------------------------------------- editions: special_accounts keeps the dates and the staff's yes, here is only the payment
_PAID: dict[str, Callable] = {}; _BACK: dict[str, Callable] = {}
def when_paid(kind: str, paid: Callable, back: Callable) -> None:
    if kind not in ("creator", "brand"): raise ValueError(kind)
    _PAID[kind], _BACK[kind] = paid, back

def quote(db: Session, u: M.User, kind: str) -> dict | None:
    if kind not in ("creator", "brand"): raise ValueError(kind)
    r = db.get(M.KV, (NS, u.id)); p = (r.value if r else {}).get("place"); n = 0 if missing(db) else amount(db, u, kind, p)
    return {"amount": n, "gst": _tax(db, n)[0], "code": CODE[kind], "place": _where(db, u, p)["state"] or None} if n > 0 else None

def start(db: Session, u: M.User, kind: str, ref_id: str, seen_amount: int) -> dict:
    from .adult import need_adult
    need_adult(u, "Paid editions are for adults (18+)"); q = quote(db, u, kind)
    if kind not in _PAID or not q: raise HTTPException(409, "There is nothing to pay for this now")
    if q["amount"] != seen_amount: raise Say(409, "The price is another one now. Please look again", "price_changed")
    return _open_page(db, u, kind, ref_id, q["amount"]) or _order(db, u, kind, ref_id, q["amount"], f"edition:{kind}")

@router.get("/me/join/access")
def my_access(u: M.User = Depends(current_user_any), db: Session = Depends(get_db)):
    from .routes_subs import current_sub
    from .special_accounts import running
    v = view(db, u); s = current_sub(db, u.id); pl = db.get(M.Plan, s.plan_id) if s else None; shut = v["state"] == "wait"
    return {"account": v, "verified": bool(u.badge), "plan": {"name": pl.name, "until": s.renews_at} if pl else None, "editions": [{"name": l["name"], "until": e["end"]} for e, l in ([] if shut else running(db, u))],
            "closed": [{"what": "home", "why": "join_fee", "words": WAIT, "open": "JoinFee"}] if shut else []}

# ---------------------------------------------------------------- staff
OURS = ("since", "off", "settings")
WAYS = ("paid", "free", "minor", "store", "staff", "off")
def _mode(field: str): return M.KV.value[field].as_string()

def totals(db: Session, a: int, b: int) -> dict:
    """Numbers only, for a time [a, b): never a name."""
    O = M.Order; out = {}; real = (O.test_mode.is_(False), O.at >= a, O.at < b)
    for k in KINDS:
        q = (O.kind == KINDS[k], *([O.note == f"edition:{k}"] if KINDS[k] == "edition_fee" else [])); n = dict(db.execute(select(O.status, func.count()).where(*q, *real).group_by(O.status)).all())
        out[k] = {"paid": n.get("paid", 0), "failed": n.get("failed", 0), "refunded": n.get("refunded", 0), "amount": int(db.scalar(select(func.coalesce(func.sum(O.amount), 0)).where(*q, *real, O.status == "paid")) or 0)}
    return {**out, "waiting": int(db.scalar(select(func.count()).where(M.KV.ns == NS, _mode("state") == "wait")) or 0)}

@router.get("/admin/join")
def desk(a: M.User = Depends(perm("joining.read")), db: Session = Depends(get_db)):
    from . import price_book as PB
    from .config_resolver import resolve
    PB.ensure(db); f = resolve(db, None)["features"]; ks = []
    for k, c in CODE.items(): i = PB.ij(db.get(PB.PriceItem, c), True); ks.append({"kind": k, "name": NAME[k], "switch": SWITCH[k], "on": f.get(SWITCH[k]) is True, "code": c, "price": i["price"], "active": i["active"], "draft": i["draft"], "rules": len(PB.rules(db, c))})
    n = {str(x): int(y) for x, y in db.execute(select(func.coalesce(_mode("why"), "wait"), func.count()).where(M.KV.ns == NS, M.KV.key.not_in(OURS)).group_by(text("1")))}
    back = int(db.scalar(select(func.count()).where(M.KV.ns == NS, _mode("back").is_not(None))) or 0); s = db.get(M.KV, (NS, "since")); gaps = missing(db); db.commit()
    return {"kinds": ks, "missing": gaps, "counts": {"placeCheck": sum(1 for _ in _to_check(db, 500)), "wait": n.get("wait", 0), **{w: n.get(w, 0) for w in WAYS}, "refunded": back}, "sinceOn": s.value["at"] if s else None, "coupons": f.get("joinCoupons") is True, "payments": f.get("payments") is True, "settings": settings(db)}

def _to_check(db: Session, most: int) -> list[M.User]:
    if settings(db)["placeCounts"] != "checked": return []
    return [u for r, u in db.execute(select(M.KV, M.User).join(M.User, M.User.id == M.KV.key).where(M.KV.ns == NS, _mode("state") == "wait", M.KV.value["placeOk"].as_boolean().is_not(True)).order_by(M.KV.key).limit(most)) if _by_itself(db, u, r.value) is None and _need(db, u, kind_of(db, u)) == "placeCheck"]

class Places(BaseModel):
    model_config = {"extra": "forbid"}
    all: bool = False; states: list[INState] = Field(default_factory=list, max_length=40); zones: list[str] = Field(default_factory=list, max_length=50)
    districts: list[str] = Field(default_factory=list, max_length=200); cities: list[str] = Field(default_factory=list, max_length=200); pins: list[str] = Field(default_factory=list, max_length=500)
class Refund(BaseModel): days: int = Field(ge=1, le=90); percent: int = Field(ge=1, le=100); reasons: str = Field(default="", max_length=500)
class SettingsIn(BaseModel):
    model_config = {"extra": "forbid"}
    store: bool | None = None; minors: bool | None = None; refund: Refund | None = None; places: Places | None = None; placeCounts: Literal["says", "checked", "one"] | None = None; reason: str = Field(min_length=5, max_length=300)

@router.put("/admin/join/settings")
def put_settings(b: SettingsIn, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    """Always a second person: it decides who pays. refund: null takes the rule away; left out = unchanged."""
    from . import config_resolver as R
    from . import makerchecker as MC
    v = {k: x for k, x in b.model_dump(mode="json", exclude_unset=True).items() if k != "reason" and (x is not None or k == "refund")}; was = settings(db)
    if not v: raise HTTPException(422, "Nothing was changed")
    if b.places:
        if bad := [p for p in b.places.pins if not (len(p) == 6 and p.isascii() and p.isdigit() and p[0] != "0")]: raise HTTPException(422, f"Not a PIN code: {', '.join(bad[:5])}")
        if bad := [z for z in b.places.zones if z not in R.zones(db)]: raise HTTPException(422, f"Unknown zone: {', '.join(bad[:5])}")
    warn = [w for k, w in (("store", "Google may ask that its own billing is used in the Play Store version"), ("minors", "people under 18 will be asked to pay")) if v.get(k) is True and not was[k]]
    if g := MC.gate(db, a, "policy", "join.settings", {"was": was, "b": {**v, "reason": b.reason}}, 0, f"Joining fee: {', '.join(v)}{'. Attention: ' + '; '.join(warn) if warn else ''}. {b.reason}", always=True): return g
    r = kv_lock(db, NS, "settings"); r.value = {**was, **v}; audit(db, a.handle, "join.settings", f"{v} {b.reason}"[:300]); db.commit(); _open.clear(); return settings(db)

class PlaceOkIn(BaseModel): ok: bool; reason: str = Field(min_length=5, max_length=300)

@router.post("/admin/join/people/{uid}/place")
def place_ok(uid: str, b: PlaceOkIn, a: M.User = Depends(perm("joining.write")), db: Session = Depends(get_db)):
    """No: the person says the place again; nothing is paid meanwhile."""
    u = db.get(M.User, uid); r = kv_lock(db, NS, uid) if u and uid not in OURS and db.get(M.KV, (NS, uid)) else None
    if not r or _val(r).get("state") != "wait" or a.id == uid: db.rollback(); raise HTTPException(404, "This account isn't waiting")
    v = dict(r.value)
    if b.ok: v["placeOk"] = True
    else: v.pop("place", None); v.pop("placeOk", None)
    r.value = v; audit(db, a.handle, "join.place_ok" if b.ok else "join.place_no", f"{uid} {b.reason}"[:300])
    _tell(db, uid, "join.place_ok" if b.ok else "join.place_no", "JoinFee"); db.commit(); return {"id": uid, "ok": b.ok}

@router.get("/admin/join/people")
def people(show: Literal["wait", "refunded", "place", "all"] = "wait", q: str = Query("", max_length=60), after: str | None = Query(None, max_length=80), a: M.User = Depends(perm("joining.read")), db: Session = Depends(get_db)):
    s = select(M.KV, M.User).join(M.User, M.User.id == M.KV.key).where(M.KV.ns == NS)
    if show == "wait": s = s.where(_mode("state") == "wait")
    if show == "refunded": s = s.where(_mode("back").is_not(None))
    if q.strip(): s = s.where(M.User.handle.ilike("%" + q.strip().lstrip("@").replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_") + "%", escape="\\"))
    if show == "place": s = s.where(M.KV.key.in_([x.id for x in _to_check(db, 500)]))
    if after: s = s.where(M.KV.key > after)
    xs = db.execute(s.order_by(M.KV.key).limit(51)).all()
    return {"items": [{"id": u.id, "handle": u.handle, "state": r.value["state"], "why": r.value.get("why"), "kind": r.value.get("kind"), "place": r.value.get("place"), "orderId": r.value.get("order"), "amount": r.value.get("amount"), "refundedAt": r.value.get("back"), "at": r.value.get("at"), "openAt": r.value.get("openAt")} for r, u in xs[:50]], "next": xs[49][1].id if len(xs) > 50 else None}

class DecideIn(BaseModel): to: Literal["open", "wait"]; reason: str = Field(min_length=5, max_length=300)

@router.post("/admin/join/people/{uid}")
def decide(uid: str, b: DecideIn, a: M.User = Depends(perm("joining.write")), db: Session = Depends(get_db)):
    u = db.get(M.User, uid); r = db.get(M.KV, (NS, uid))
    if not u or not r or uid in OURS: raise HTTPException(404, "This account was never asked to pay")
    if a.id == uid: raise HTTPException(403, "Somebody else decides about your own account")
    r = kv_lock(db, NS, uid); v = dict(r.value)
    if b.to == v["state"]: raise HTTPException(409, "It is like this already")
    if b.to == "wait":
        if not v.get("back"): raise HTTPException(409, "An account is closed again only after its fee went back")
        v = {k: x for k, x in v.items() if k not in ("why", "order", "amount", "openAt", "back")} | {"state": "wait"}
    else: v |= {"state": "open", "why": "staff", "openAt": M.now_ms()}
    r.value = v; audit(db, a.handle, f"join.{b.to}", f"{uid} {b.reason}"[:300])
    _tell(db, uid, "join.open" if b.to == "open" else "join.back", "Home" if b.to == "open" else "JoinFee"); db.commit()
    _open.pop(uid, None); return {"id": uid, "state": v["state"], "why": v.get("why")}

from . import makerchecker as _MC  # noqa: E402
@_MC.register("join.settings")
def _settings_yes(db: Session, p: dict, ap: M.User):
    if settings(db) != p["was"]: raise HTTPException(409, "The settings were changed since this was asked for. Ask again")
    return put_settings(SettingsIn(**p["b"]), ap, db)
