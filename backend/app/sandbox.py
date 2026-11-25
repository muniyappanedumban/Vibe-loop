"""Money sandbox for staging/dev (config.SANDBOX_MONEY; prod refuses to start with it on).

When a payment provider isn't configured, VibeLoop doesn't fail with "Payments not configured" — it uses this built-in
simulator so every money flow can be tested end to end on staging with no keys:
  • payments: create_order returns a sandbox checkout link (/sandbox/pay/<order>?t=<sig>) where a tester taps
    "Pay" or "Fail"; "Pay" runs the same mark_paid path a verified webhook would. Every sandbox order is test mode.
  • refunds and creator payouts: "send" settles immediately in the sandbox with a SBX- reference.
Sandbox money is always test mode, so it is excluded from live finance totals unless a report includes test data.
As soon as real provider test keys are saved in Admin → Integrations, that provider is used instead."""
import hashlib, hmac, html
from fastapi import APIRouter, Depends, HTTPException, Request, Form
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .config import SANDBOX_MONEY, PUBLIC_API_URL, JWT_SECRET
from .security import audit

router = APIRouter()
_base = {"url": PUBLIC_API_URL}


def enabled() -> bool: return SANDBOX_MONEY

def remember_base(request: Request):
    """Called per request (main.py middleware) so sandbox links are absolute (the app opens them in a browser)."""
    if PUBLIC_API_URL or _base["url"]: return
    proto = request.headers.get("x-forwarded-proto") or request.url.scheme
    host = request.headers.get("x-forwarded-host") or request.headers.get("host")
    if host and "testserver" not in host: _base["url"] = f"{proto}://{host}"

def sig(order_id: str) -> str:
    return hmac.new(JWT_SECRET.encode(), f"sandbox:{order_id}".encode(), hashlib.sha256).hexdigest()[:24]

def link(order_id: str) -> dict:
    return {"ref": f"sbx_{order_id}", "url": f"{_base['url']}/sandbox/pay/{order_id}?t={sig(order_id)}"}

def ref(prefix: str, key: str) -> str: return f"SBX-{prefix}-{hashlib.sha1(key.encode()).hexdigest()[:10].upper()}"


PAGE = """<!doctype html><html><head><meta name=viewport content="width=device-width,initial-scale=1"><title>VibeLoop sandbox checkout</title>
<style>body{{font-family:system-ui,sans-serif;background:#F3F4F8;margin:0;padding:24px;color:#111}}.c{{max-width:420px;margin:auto;background:#fff;border-radius:22px;padding:24px;box-shadow:0 8px 30px rgba(20,30,80,.08)}}
.tag{{display:inline-block;background:#FFF4D6;color:#8A5A00;font-weight:700;font-size:12px;padding:4px 10px;border-radius:999px}}h1{{font-size:22px}}.amt{{font-size:34px;font-weight:800;margin:8px 0 18px}}
button{{width:100%;border:0;border-radius:14px;padding:15px;font-size:16px;font-weight:700;margin-top:10px}}.pay{{background:#1B2A7A;color:#fff}}.fail{{background:#EEF0F6;color:#333}}p{{color:#555}}</style></head>
<body><div class=c><span class=tag>SANDBOX · TEST MONEY</span><h1>{title}</h1><div class=amt>{amount}</div><p>{body}</p>{actions}</div></body></html>"""

def _order(db: Session, oid: str, t: str) -> M.Order:
    if not SANDBOX_MONEY: raise HTTPException(404, "Not found")
    o = db.get(M.Order, oid)
    if not o or not hmac.compare_digest(t or "", sig(oid)) or not (o.provider_ref or "").startswith("sbx_"): raise HTTPException(404, "Checkout not found")
    return o

@router.get("/sandbox/pay/{oid}", response_class=HTMLResponse)
def checkout(oid: str, t: str = "", db: Session = Depends(get_db)):
    o = _order(db, oid, t)
    amt = f"₹{o.amount / 100:,.2f}"
    if o.status != "created":
        return PAGE.format(title="Already " + html.escape(o.status), amount=amt, body="You can go back to the VibeLoop app.", actions="")
    actions = (f'<form method=post action="/sandbox/pay/{oid}?t={t}"><input type=hidden name=result value=paid><button class=pay>Pay {amt} (test)</button></form>'
               f'<form method=post action="/sandbox/pay/{oid}?t={t}"><input type=hidden name=result value=failed><button class=fail>Simulate a failed payment</button></form>')
    return PAGE.format(title=html.escape(o.kind.replace("_", " ").title()), amount=amt,
                       body="This is the VibeLoop staging sandbox. No real money moves. Real Razorpay/Cashfree checkout replaces this page once test keys are added.", actions=actions)

@router.post("/sandbox/pay/{oid}", response_class=HTMLResponse)
def complete(oid: str, t: str = "", result: str = Form("paid"), db: Session = Depends(get_db)):
    o = _order(db, oid, t)
    if o.status == "created":
        if result == "paid":
            from .routes_money import mark_paid
            mark_paid(db, o.id, o.provider); audit(db, "sandbox", "sandbox.paid", o.id)
        else:
            o.status = "failed"; audit(db, "sandbox", "sandbox.failed", o.id)
        db.commit()
    ok = o.status == "paid"
    return PAGE.format(title="Payment successful" if ok else "Payment failed", amount=f"₹{o.amount / 100:,.2f}",
                       body=("Done — go back to the VibeLoop app." if ok else "Nothing was charged. Go back to the app and try again."), actions="")
