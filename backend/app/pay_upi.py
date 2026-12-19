"""Pay an order with the person's own UPI app (owner 19 Dec, Hush x RAJI commerce). features.upiIntent, OFF.
Extends the one payment core (routes_money.create_order, pay_orders, the gateway's signed webhook): this only PREPARES. It gives the phone a upi:// link
and the same text for a QR code; the phone opens the system chooser (no app named, no brand), and the person approves in their own app with their own PIN.
LoopVib never sees or asks for a PIN, never says "paid" from here, and never moves the order: only the gateway's checked answer does (mark_paid).
The same order gives the same link (one order = one payment, so a second tap can't charge twice). A gateway gives its link through its adapter
(upi_intent(order) -> str); the sandbox gives a test link. Without one the answer says to use the gateway's page.
  GET /me/orders/{oid}/upi -> {intent, qr, amount, testMode, until}"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from urllib.parse import urlencode
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .security import current_user

router = APIRouter(tags=["money"]); NS = "upi_intent"
BASE["features"].setdefault("upiIntent", False); META.setdefault("upiIntent", ("money", "vibeloop5", "money", []))

def _link(o: M.Order) -> str | None:
    if o.provider == "sandbox": return "upi://pay?" + urlencode({"pa": "test@loopvib-sandbox", "pn": "LoopVib test", "tr": o.id, "am": f"{o.amount / 100:.2f}", "cu": "INR", "tn": "Test payment, no money moves"})
    from .providers.adapters import ADAPTERS
    f = getattr(ADAPTERS.get(o.provider or ""), "upi_intent", None); return f(o) if f else None

@router.get("/me/orders/{oid}/upi")
def upi(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    from .routes_my_orders import own
    if feature(db, u, "upiIntent") is not True: raise HTTPException(404, "Not found")
    o = own(db, u, oid)
    if o.status != "created": raise HTTPException(409, {"code": "not_open", "status": o.status, "message": "This payment can't be paid now"})
    r = kv_lock(db, NS, o.id); v = dict(r.value or {})
    if not v.get("intent"):
        if not (x := _link(o)): raise HTTPException(409, {"code": "page_only", "message": "Pay on the payment page; this way of paying isn't offered for it"})
        v = {"intent": x, "at": M.now_ms()}; r.value = v; db.commit()
    return {"intent": v["intent"], "qr": v["intent"], "amount": o.amount, "testMode": bool(o.test_mode or o.provider == "sandbox"), "until": o.expires_at if hasattr(o, "expires_at") else None, "chooser": True}


# ---------------------------------------------------------------- RAJI (vibeloop10, Hush x RAJI): RAJI prepares the card, the person's yes opens their UPI app
def _look(db: Session, u: M.User, p: dict) -> dict:
    from .routes_my_orders import own
    from .raji_commerce_switches import raji_need
    raji_need(db, u, "rajiUpiOpen")   # RAJI's step needs both upiIntent (checked in upi) and vl9's rajiUpiOpen
    o = own(db, u, str(p.get("orderId") or ""))
    if o.status != "created": raise HTTPException(409, "This payment can't be paid now")
    return {"words": f"Open your UPI app to pay ₹{o.amount / 100:,.2f}. You approve it there with your own PIN.", "where": "Your UPI app", "costPaise": o.amount}

def _run(db: Session, u: M.User, p: dict) -> str:
    """Only prepares the link; the app opens it. Paid comes from the gateway's check, never from here."""
    from .raji_commerce_switches import raji_need
    raji_need(db, u, "rajiUpiOpen"); x = upi(str(p.get("orderId") or ""), u, db); return f"Your UPI app link is ready: {x['intent']}"

try:
    from .raji_yes import register as _reg
    _reg("upiPay", "payments", "Pay with my UPI app", _look, _run)
except (ImportError, ValueError): pass
