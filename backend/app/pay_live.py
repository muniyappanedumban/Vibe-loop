"""Owner 13 Dec: taking real money from customers stays refused until the owner allows it (off by default), the twin of payouts.put_live.
  GET /admin/money/live   finance: per gateway set / not set, test or live, and where the keys come from. Never a key, not even a part of one.
  POST /admin/money/activate {gateway, ours}   the owner: keys are tested, then everything the first payment needs is opened. Audited.
                              gateway "upi": our own UPI ID instead of a payment company (pay_direct.py). No keys; a person of ours checks each payment with the bank
  PUT /admin/money/live   {on}: any finance person stops real payments at once; the owner opens them again for gateways already activated. Audited.
  PUT /admin/money/live/steps   account approved, accountant check, the one small real payment: reminders that people tick. Audited.
Keys can come from the server's secrets (ENV below). Those win over what staff stored in Admin -> Plugs."""
import os
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm
from .security import audit

router = APIRouter(); FIN = perm("finance")
ENV = {"razorpay": {"keyId": "RAZORPAY_KEY_ID", "keySecret": "RAZORPAY_KEY_SECRET", "webhookSecret": "RAZORPAY_WEBHOOK_SECRET"},
       "cashfree": {"appId": "CASHFREE_APP_ID", "secretKey": "CASHFREE_SECRET_KEY", "webhookSecret": "CASHFREE_WEBHOOK_SECRET"},
       "phonepe": {"clientId": "PHONEPE_CLIENT_ID", "clientSecret": "PHONEPE_CLIENT_SECRET", "webhookSecret": "PHONEPE_WEBHOOK_SECRET"},
       "paytm": {"mid": "PAYTM_MID", "merchantKey": "PAYTM_MERCHANT_KEY"},
       "payu": {"merchantKey": "PAYU_MERCHANT_KEY", "salt": "PAYU_SALT"}}


def from_env(name: str) -> dict:
    """The gateway's keys from the server's secrets: all of the needed ones or none, never half from here and half from the database."""
    e = {k: (os.environ.get(v) or "").strip() for k, v in ENV.get(name, {}).items()}
    need = [k for k in e if k != "webhookSecret"]
    return e if need and all(e[k] for k in need) else {}

def mode(name: str, cfg: dict) -> str:
    """Razorpay decides by the key itself: a live key is live whatever the page says."""
    if name == "razorpay" and str(cfg.get("keyId") or "").startswith("rzp_live_"): return "live"
    return "live" if cfg.get("mode") == "live" else "test"

def allowed(db: Session) -> bool:
    v = db.scalar(select(M.KV.value).where(M.KV.ns == "money", M.KV.key == "livePayments")); return isinstance(v, dict) and v.get("on") is True

def open_for(db: Session, name: str, cfg: dict) -> bool:
    """Real money: the owner activated this gateway with exactly these keys. Other keys (somebody else's account) take nothing until the owner activates again."""
    if mode(name, cfg) == "test": return True
    return allowed(db) and (_steps(db).get("active") or {}).get(name, {}).get("keys") == _account(name, cfg)


# ---- "Ready for payments". Owner, 17 Dec: "I enter the API keys in admin, then activate payment, then everyone pays. No other complications."
# What stops money: no keys, test keys, keys the gateway refuses, no tick that it pays into the company's own account. Everything else is a reminder.
SIGNS_WITH_KEY = ("paytm", "payu")      # their messages are signed with the merchant key or salt itself: no separate webhook secret exists

def _steps(db: Session) -> dict:
    v = db.scalar(select(M.KV.value).where(M.KV.ns == "money", M.KV.key == "goLive")); return dict(v) if isinstance(v, dict) else {}

def _print(cfg: dict) -> str:
    """Tells changed keys from unchanged ones without keeping any of them: a test of old keys says nothing about new ones."""
    import json
    from .hmac_keys import mac
    return mac("sandbox", ("golive:" + json.dumps(cfg, sort_keys=True, default=str)).encode(), 24)

def _account(name: str, cfg: dict) -> str:
    """The same for the keys that say whose gateway account it is: a new webhook secret changes nothing here."""
    return _print({"gateway": name, **{k: cfg.get(k) for k in ENV[name] if k != "webhookSecret"}})

def note_test(db: Session, name: str, cfg: dict, ok: bool) -> None:
    """Called by the keys page after "Test connection". The caller commits."""
    if name not in ENV: return
    from .kvutil import kv_lock
    row = kv_lock(db, "money", "goLive", {}); v = dict(row.value or {}); row.value = {**v, "tests": {**(v.get("tests") or {}), name: {"ok": bool(ok), "at": M.now_ms(), "keys": _print(cfg)}}}

def ready(db: Session) -> dict:
    from . import connect
    from .company_account import why_not
    from .first_release import no_payments
    from .routes_integrations import get_config
    from .routes_money import checkout_provider, usable
    v = _steps(db); out = []; stop = bool(connect.global_state(db).get("emergencyOff")); live = allowed(db); first = checkout_provider(db)
    for n in ENV:
        c = get_config(db, n); t = (v.get("tests") or {}).get(n); fresh = bool(c and t and t.get("keys") == _print(c)); m = mode(n, c) if c else None
        hook = bool(c) and (n in SIGNS_WITH_KEY or n == "cashfree" or bool(c.get("webhookSecret"))); on = connect.policy(db, n)["enabled"] is True and not stop
        act = (v.get("active") or {}).get(n); same = bool(c and act and act.get("keys") == _account(n, c))
        miss = [w for w, ok in (("no keys", bool(c)), ("test keys, not live ones", m != "test")) if not ok]
        out.append({"name": n, "set": bool(c), "webhookSet": hook, "mode": m, "source": ("server" if from_env(n) else "admin") if c else None, "on": on, "approved": (v.get("approved") or {}).get(n) is True,
                    "active": live and same and usable(db, n), "first": live and same and n == first, "newKeys": bool(act and c and not same),
                    "lastTest": {"ok": t["ok"], "at": t["at"], "oldKeys": not fresh} if t else None, "missing": miss})
    ac, tr = v.get("accountant") or {}, v.get("trial") or {}
    later = [w for w, ok in ((why_not(db), why_not(db) is None), ("accountant check", ac.get("ok") is True), ("one small real payment", tr.get("ok") is True)) if not ok]
    own = own_upi(db)
    return {"live": live and any(g["active"] for g in out) or own["on"], "upi": own, "gateways": out, "accountant": ac or None, "trial": tr or None, "missing": [], "reminders": later, "stopped": stop,
            "ready": any(not g["missing"] for g in out) or own["set"], "serverLock": no_payments()}


def own_upi(db: Session) -> dict:
    """Our own UPI ID as a way to be paid: set (an ID is saved), on (people can pay with it now), stopped (somebody of finance pressed Stop)."""
    from . import money_pauses as MP, pay_direct as PD
    from .first_release import no_payments
    d, m = PD._kv(db, "direct"), PD._kv(db, "modes"); stop = PD.stopped(db); many = [k for k in MP.KINDS if m.get(k) == "direct"]
    ready_ = bool(d.get("upiId")) and bool(many) and all(MP._f(db, None, k) for k in ("payDirectUpi", MP.MAIN, "money"))
    return {"set": bool(d.get("upiId")), "upiId": d.get("upiId") or "", "on": ready_ and not stop and not no_payments(), "stopped": ready_ and stop, "kinds": len(many), "of": len(MP.KINDS)}

@router.get("/admin/money/live/kinds")
def kinds(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Every kind of payment: its price, its switches, its ways, and in plain words what is still missing."""
    from .pay_open import table
    return {"items": table(db)}

@router.get("/admin/money/live")
def read(a: M.User = Depends(FIN), db: Session = Depends(get_db)): return ready(db)

SWITCHES = ("payments", "money", "subscriptions")      # the main ones: without them no pay page is seen. Each kind of payment keeps its own switch
SAME_PLACE = "Tick that this gateway pays into the company's own account"
OUR_ID = "Tick that this UPI ID belongs to the company's own bank account"

def _with(db: Session, parts: list[str]) -> tuple:
    """The main switches, and those of the parts the owner ticked on the page: nothing is opened that wasn't ticked, and nothing is left closed in silence."""
    from . import money_pauses as MP, pay_open as PO
    if bad := [k for k in parts if k not in MP.KINDS]: raise HTTPException(422, f"Unknown kind of payment: {', '.join(bad)[:100]}")
    return (*SWITCHES, *PO.keys_for(db, parts), *(f"pay_{k}" for k in parts))

def _open(db: Session, a: M.User, keys: tuple):
    """The switches the first payment needs, in one save. An answer: two people for settings is switched on, it waits for the second one and nothing is open yet."""
    from . import config_resolver as R
    from .feature_registry import META
    from .routes_config import save_layer
    base = dict(R.layers(db).get("base") or {}); f = dict(base.get("features") or {}); want = {k: True for k in keys if k in META and f.get(k, R.BASE["features"].get(k)) is not True}
    if not want: return None
    db.commit(); r = save_layer(db, a, "base", {**base, "features": {**f, **want}}, why="Payments activated")
    return None if isinstance(r, dict) and r.get("ok") else r

def _activate_upi(db: Session, a: M.User, ours: bool, parts: list[str]):
    """The same one tap without a payment company. A kind paid to the seller stays so. With a working gateway the kinds chosen for the UPI ID stay the choice; without one every other kind goes to the UPI ID, or it could not be paid at all."""
    from . import money_pauses as MP, pay_direct as PD
    from .first_release import no_payments
    from .kvutil import kv_lock, kv_put
    if not PD._kv(db, "direct").get("upiId"): raise HTTPException(409, "Add your UPI ID first")
    if no_payments(): raise HTTPException(409, "Payments are locked on the server itself. That lock comes off with the go-live of this version")
    if not ours: raise HTTPException(409, OUR_ID)
    if (r := _open(db, a, (*_with(db, parts), "payDirectUpi"))): return r
    m = PD._kv(db, "modes"); gate = any(g["active"] for g in ready(db)["gateways"])
    if not gate or "direct" not in m.values(): kv_put(db, "money", "modes", {**m, **{k: "direct" for k in MP.KINDS if m.get(k) != "seller"}})
    row = kv_lock(db, "money", "goLive", {}); row.value = {**(row.value or {}), "stopped": False, "upi": {"by": a.handle, "at": M.now_ms()}}
    audit(db, a.handle, "money.activate", "own UPI ID"); db.commit(); return {**ready(db), "message": "People pay to your UPI ID. Each payment opens after you find it in your bank."}

class ActivateIn(BaseModel): gateway: Literal["upi", "razorpay", "cashfree", "phonepe", "paytm", "payu"]; ours: bool = False; parts: list[str] = Field(default_factory=list, max_length=60)      # ours: the tick. parts: kinds of payment whose own part is switched on with it

@router.post("/admin/money/activate")
def activate(b: ActivateIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """One tap (owner, 17 Dec). Asks the gateway about the keys now, then opens everything the first payment needs. Tapped again for another gateway: that one becomes the first, the one before helps out."""
    if a.role != "owner": raise HTTPException(403, "Only the owner can activate payments")
    if b.gateway == "upi": return _activate_upi(db, a, b.ours, b.parts)
    from . import connect
    from .first_release import no_payments
    from .kvutil import kv_lock
    from .providers.adapters import ADAPTERS
    from .routes_integrations import get_config
    from .settings_guard import plug_key
    n = b.gateway; cfg = get_config(db, n)
    if not cfg: raise HTTPException(409, "Enter the keys of this gateway first")
    if no_payments(): raise HTTPException(409, "Payments are locked on the server itself. That lock comes off with the go-live of this version")
    if connect.global_state(db).get("emergencyOff"): raise HTTPException(409, "The emergency stop for outside services is on. Take it off in Connect first")
    real = mode(n, cfg) == "live"
    if real and not b.ours: raise HTTPException(409, SAME_PLACE)
    plug_key(db, a, n); db.commit()      # nothing is held while the gateway is asked
    got = ADAPTERS[n].test(cfg); note_test(db, n, cfg, got["ok"])
    if not got["ok"]: db.commit(); raise HTTPException(409, got["message"])
    if (r := _open(db, a, _with(db, b.parts))): return r
    row = kv_lock(db, "money", "goLive", {}); v = row.value = {**(row.value or {}), "stopped": False}
    if real: row.value = {**v, "active": {**(v.get("active") or {}), n: {"keys": _account(n, cfg), "by": a.handle, "at": M.now_ms()}}}
    cur = connect.routes(db); old = cur.get("payments") or {}; second = next((x for x in (old.get("primary"), old.get("fallback")) if x and x != n), None)
    saved = kv_lock(db, "connect", "routes", {}); saved.value = {**(saved.value or {}), "payments": {"primary": n, "fallback": second}}
    db.merge(M.KV(ns="connect", key=n, value={**connect.policy(db, n), "enabled": True}))
    if real:
        db.merge(M.KV(ns="money", key="livePayments", value={"on": True})); db.merge(M.KV(ns="money", key="recheckLive", value={"on": True}))
    audit(db, a.handle, "money.activate", f"{n} {'live' if real else 'test'}"); db.commit(); return {**ready(db), "message": got["message"]}

class LiveIn(BaseModel): on: bool

@router.put("/admin/money/live")
def write(b: LiveIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Off: any finance person, at once. What was paid meanwhile is still confirmed. On again: for gateways the owner activated with the same keys."""
    if b.on and a.role != "owner": raise HTTPException(403, "Only the owner can allow live payments")
    from .kvutil import kv_lock
    row = kv_lock(db, "money", "goLive", {}); gate = True
    if b.on:
        from .routes_integrations import get_config
        v = _steps(db).get("active") or {}; gate = any((c := get_config(db, n)) and v.get(n, {}).get("keys") == _account(n, c) for n in ENV)
        if not gate and not own_upi(db)["stopped"]: raise HTTPException(409, "Choose a gateway and tap Activate")
    row.value = {**(row.value or {}), "stopped": not b.on}      # every kind and every way: nothing is shown and nothing new is begun
    if gate: db.merge(M.KV(ns="money", key="livePayments", value={"on": b.on}))
    audit(db, a.handle, "money.live", str(b.on)); db.commit()
    return {"live": b.on}

class ApprovedIn(BaseModel): gateway: Literal["razorpay", "cashfree", "phonepe", "paytm", "payu"]; yes: bool
class AccountantIn(BaseModel): name: str = Field(min_length=2, max_length=80); date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$"); ok: bool
class TrialIn(BaseModel): gateway: Literal["razorpay", "cashfree", "phonepe", "paytm", "payu"]; reference: str = Field(min_length=4, max_length=80); amount: int = Field(ge=100, le=100_000); ok: bool; note: str = Field(default="", max_length=200)
class StepIn(BaseModel): approved: ApprovedIn | None = None; accountant: AccountantIn | None = None; trial: TrialIn | None = None

@router.put("/admin/money/live/steps")
def step(b: StepIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Records what people did outside the app. It opens nothing by itself."""
    from .kvutil import kv_lock
    row = kv_lock(db, "money", "goLive", {}); v = dict(row.value or {}); by = {"by": a.handle, "at": M.now_ms()}
    if b.approved: v["approved"] = {**(v.get("approved") or {}), b.approved.gateway: b.approved.yes}
    if b.accountant: v["accountant"] = {**b.accountant.model_dump(), **by}
    if b.trial: v["trial"] = {**b.trial.model_dump(), **by}
    row.value = v; audit(db, a.handle, "money.live.step", str(b.model_dump(exclude_none=True))[:200]); db.commit(); return ready(db)
