"""Owner 13 Dec: taking real money from customers stays refused until the owner allows it (off by default), the twin of payouts.put_live.
  GET /admin/money/live   finance: per gateway set / not set, test or live, and where the keys come from. Never a key, not even a part of one.
  PUT /admin/money/live   {on}: only the owner allows; any finance person may take it back at once. Audited. It opens only when every step is done for one gateway.
  PUT /admin/money/live/steps   account approved, accountant check, the one small real payment: what people did outside the app. Audited.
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
    """Real money also needs the company's own account, confirmed for this gateway (company_account.py)."""
    if mode(name, cfg) == "test": return True
    from .company_account import why_not
    return allowed(db) and why_not(db, name) is None


# ---- "Ready for payments" (owner, 16 Dec): every step is ticked in admin, and the last switch opens only when one gateway has them all.
SIGNS_WITH_KEY = ("paytm", "payu")      # their messages are signed with the merchant key or salt itself: no separate webhook secret exists

def _steps(db: Session) -> dict:
    v = db.scalar(select(M.KV.value).where(M.KV.ns == "money", M.KV.key == "goLive")); return dict(v) if isinstance(v, dict) else {}

def _print(cfg: dict) -> str:
    """Tells changed keys from unchanged ones without keeping any of them: a test of old keys says nothing about new ones."""
    import json
    from .hmac_keys import mac
    return mac("sandbox", ("golive:" + json.dumps(cfg, sort_keys=True, default=str)).encode(), 24)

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
    bank = why_not(db)
    v = _steps(db); out = []; off = connect.global_state(db).get("emergencyOff")
    for n in ENV:
        c = get_config(db, n); t = (v.get("tests") or {}).get(n); fresh = bool(c and t and t.get("keys") == _print(c)); m = mode(n, c) if c else None
        hook = bool(c) and (n in SIGNS_WITH_KEY or bool(c.get("webhookSecret"))); on = connect.policy(db, n)["enabled"] is True and not off; yes = (v.get("approved") or {}).get(n) is True
        pays = why_not(db, n)
        miss = [w for w, ok in (("switched off in Connect", on), ("account not approved yet", yes), *([(pays, False)] if pays and not bank else []), ("no keys", bool(c)), ("no webhook secret", hook), ("test keys, not live ones", m == "live"), ("these keys are not tested, or the test failed", fresh and t["ok"] is True)) if not ok]
        out.append({"name": n, "set": bool(c), "webhookSet": hook, "mode": m, "source": ("server" if from_env(n) else "admin") if c else None, "on": on, "approved": yes,
                    "lastTest": {"ok": t["ok"], "at": t["at"], "oldKeys": not fresh} if t else None, "missing": miss})
    ac, tr = v.get("accountant") or {}, v.get("trial") or {}
    general = [w for w, ok in ((bank, bank is None), ("accountant check", ac.get("ok") is True), ("one small real payment", tr.get("ok") is True)) if not ok]
    return {"live": allowed(db), "gateways": out, "accountant": ac or None, "trial": tr or None, "missing": general, "ready": not general and any(not g["missing"] for g in out), "serverLock": no_payments()}


@router.get("/admin/money/live")
def read(a: M.User = Depends(FIN), db: Session = Depends(get_db)): return ready(db)

class LiveIn(BaseModel): on: bool

@router.put("/admin/money/live")
def write(b: LiveIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    if b.on and a.role != "owner": raise HTTPException(403, "Only the owner can allow live payments")
    if b.on and not (r := ready(db))["ready"]:
        best = min(r["gateways"], key=lambda g: len(g["missing"])); raise HTTPException(409, "Not ready: " + ", ".join([*r["missing"], *(f"{best['name']}: {w}" for w in best["missing"])]))
    db.merge(M.KV(ns="money", key="livePayments", value={"on": b.on})); audit(db, a.handle, "money.live", str(b.on)); db.commit()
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
