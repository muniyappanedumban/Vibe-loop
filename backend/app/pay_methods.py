"""ADMIN-4 payment-method settings (INR; finance perm; audited). KV money/methods.
  {upi: {enabled, intent, collect, qr, maxPerTxn (paise)}, card, netbanking, wallet, minOrder (paise)}
- Payment links: when some methods are off, the order's provider link is limited to the enabled ones
  (Razorpay options.checkout.method, Cashfree link_meta.payment_methods). All on (default) = no change to the link.
- UPI sub-flows (intent / collect / QR) are shown to the app in /app-config `payments.methods`; hosted links pick the
  flow themselves, so these switches guide the app UI and the sandbox checkout only.
- UPI's per-transaction cap (NPCI default ₹1,00,000) applies when UPI is the only method on.
Turning methods off or changing caps takes effect for new orders only."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm

router = APIRouter()
FIN = perm("finance")
DEFAULTS = {"upi": {"enabled": True, "intent": True, "collect": True, "qr": True, "maxPerTxn": 10_000_000},
            "card": True, "netbanking": True, "wallet": True, "minOrder": 100}
OTHER = ("card", "netbanking", "wallet")


def settings(db: Session) -> dict:
    r = db.get(M.KV, ("money", "methods")); v = (r.value if r else None) or {}
    return {**DEFAULTS, **{k: v[k] for k in v if k in DEFAULTS and k != "upi"}, "upi": {**DEFAULTS["upi"], **(v.get("upi") or {})}}

def enabled(s: dict) -> dict:
    return {"upi": s["upi"]["enabled"], **{k: s[k] for k in OTHER}}

def all_on(s: dict) -> bool: return all(enabled(s).values())

def check_order(db: Session, amount: int) -> dict | None:
    """Raises 400 for amounts the enabled methods can't take. Returns the enabled map when the link must be limited."""
    s = settings(db); on = enabled(s)
    if amount < s["minOrder"]: raise HTTPException(400, f"The minimum payment is ₹{s['minOrder'] / 100:g}")
    if on["upi"] and not any(on[k] for k in OTHER) and amount > s["upi"]["maxPerTxn"]:
        raise HTTPException(400, f"UPI payments are limited to ₹{s['upi']['maxPerTxn'] / 100:,.0f} per transaction")
    return None if all_on(s) else on

def public(db: Session) -> dict:
    s = settings(db); u = s["upi"]
    return {"upi": {"enabled": u["enabled"], "intent": u["enabled"] and u["intent"], "collect": u["enabled"] and u["collect"], "qr": u["enabled"] and u["qr"],
                    "maxPerTxn": u["maxPerTxn"]}, **{k: s[k] for k in OTHER}, "minOrder": s["minOrder"]}

@router.get("/admin/money/methods")
def get_methods(a: M.User = Depends(FIN), db: Session = Depends(get_db)): return settings(db)

@router.put("/admin/money/methods")
def put_methods(b: dict, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    s = settings(db)
    for k, v in b.items():
        if k in OTHER:
            if not isinstance(v, bool): raise HTTPException(400, f"{k} must be true/false")
            s[k] = v
        elif k == "minOrder":
            if isinstance(v, bool) or not isinstance(v, int) or not 100 <= v <= 1_000_000: raise HTTPException(400, "minOrder is paise, ₹1–₹10,000")
            s[k] = v
        elif k == "upi":
            if not isinstance(v, dict): raise HTTPException(400, "upi is an object")
            for uk, uv in v.items():
                if uk in ("enabled", "intent", "collect", "qr"):
                    if not isinstance(uv, bool): raise HTTPException(400, f"upi.{uk} must be true/false")
                elif uk == "maxPerTxn":
                    if isinstance(uv, bool) or not isinstance(uv, int) or not 100 <= uv <= 50_000_000: raise HTTPException(400, "upi.maxPerTxn is paise, ₹1–₹5,00,000")
                else: raise HTTPException(400, f"Unknown setting: upi.{uk}")
                s["upi"][uk] = uv
        else: raise HTTPException(400, f"Unknown setting: {k}")
    if not any(enabled(s).values()): raise HTTPException(400, "Keep at least one payment method on")
    if s["upi"]["enabled"] and not (s["upi"]["intent"] or s["upi"]["collect"] or s["upi"]["qr"]): raise HTTPException(400, "Turn on at least one UPI flow, or turn UPI off")
    db.merge(M.KV(ns="money", key="methods", value=s))
    from .routes_config import bump
    bump(db); audit(db, a.handle, "money.methods", str(b)[:300]); db.commit(); return s
