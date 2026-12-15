"""Owner 13 Dec: taking real money from customers stays refused until the owner allows it (off by default), the twin of payouts.put_live.
  GET /admin/money/live   finance: per gateway set / not set, test or live, and where the keys come from. Never a key, not even a part of one.
  PUT /admin/money/live   {on}: only the owner allows; any finance person may take it back at once. Audited.
Keys can come from the server's secrets (ENV below). Those win over what staff stored in Admin -> Plugs."""
import os
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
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

def open_for(db: Session, name: str, cfg: dict) -> bool: return mode(name, cfg) == "test" or allowed(db)


@router.get("/admin/money/live")
def read(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    from .routes_integrations import get_config
    out = []
    for n in ENV:
        c = get_config(db, n)
        out.append({"name": n, "set": bool(c), "webhookSet": bool(c and c.get("webhookSecret")), "mode": mode(n, c) if c else None,
                    "source": ("server" if from_env(n) else "admin") if c else None})
    return {"live": allowed(db), "gateways": out}

class LiveIn(BaseModel): on: bool

@router.put("/admin/money/live")
def write(b: LiveIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    if b.on and a.role != "owner": raise HTTPException(403, "Only the owner can allow live payments")
    db.merge(M.KV(ns="money", key="livePayments", value={"on": b.on})); audit(db, a.handle, "money.live", str(b.on)); db.commit()
    return {"live": b.on}
