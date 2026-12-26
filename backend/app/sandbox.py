"""Money sandbox for staging/dev (config.SANDBOX_MONEY; prod refuses to start with it on).

When a payment provider isn't configured, LoopVib doesn't fail with "Payments not configured" — it uses this built-in
simulator so every money flow can be tested end to end on staging with no keys:
  • payments: create_order returns a sandbox checkout link (/sandbox/pay/<order>?t=<sig>) where a tester taps
    "Pay" or "Fail"; "Pay" runs the same mark_paid path a verified webhook would. Every sandbox order is test mode.
  • refunds and creator payouts: "send" settles immediately in the sandbox with a SBX- reference.
Sandbox money is always test mode, so it is excluded from live finance totals unless a report includes test data.
As soon as real provider test keys are saved in Admin → Integrations, that provider is used instead."""
import contextvars, hashlib, hmac, html, os
from fastapi import APIRouter, Depends, HTTPException, Request, Form
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .config import SANDBOX_MONEY, PUBLIC_API_URL
from .security import audit

from .ratelimit import ip_limit as _ip_limit   # security O3
router = APIRouter()
_req_base: contextvars.ContextVar[str] = contextvars.ContextVar("sandbox_base", default="")
API_HOST = os.environ.get("API_HOST", "").strip().lower()


def enabled() -> bool:
    from .config import IS_PROD
    return SANDBOX_MONEY and not IS_PROD

def remember_base(request: Request):
    """Per request only (a context variable, never shared between users). PUBLIC_API_URL always wins; otherwise the
    host the proxy routed on (request.url — never a client-sent X-Forwarded-Host), and only if it matches API_HOST when
    that is set."""
    if PUBLIC_API_URL: return
    host = (request.url.hostname or "").lower()
    if not host or (API_HOST and host != API_HOST): return
    scheme = "https" if request.headers.get("x-forwarded-proto") == "https" or request.url.scheme == "https" else "http"
    port = f":{request.url.port}" if request.url.port and request.url.port not in (80, 443) else ""
    _req_base.set(f"{scheme}://{host}{port}")

def base_url() -> str: return PUBLIC_API_URL or _req_base.get()

def sig(order_id: str) -> str:
    from .hmac_keys import mac
    return mac("sandbox", f"sandbox:{order_id}".encode(), 24)

def link(order_id: str) -> dict:
    return {"ref": f"sbx_{order_id}", "url": f"{base_url()}/sandbox/pay/{order_id}?t={sig(order_id)}"}

def ref(prefix: str, key: str) -> str: return f"SBX-{prefix}-{hashlib.sha1(key.encode(), usedforsecurity=False).hexdigest()[:10].upper()}"


PAGE = """<!doctype html><html><head><meta name=viewport content="width=device-width,initial-scale=1"><title>LoopVib sandbox checkout</title>
<style>body{{font-family:system-ui,sans-serif;background:#F3F4F8;margin:0;padding:24px;color:#111}}.c{{max-width:420px;margin:auto;background:#fff;border-radius:22px;padding:24px;box-shadow:0 8px 30px rgba(20,30,80,.08)}}
.tag{{display:inline-block;background:#FFF4D6;color:#8A5A00;font-weight:700;font-size:12px;padding:4px 10px;border-radius:999px}}h1{{font-size:22px}}.amt{{font-size:34px;font-weight:800;margin:8px 0 18px}}
button{{width:100%;border:0;border-radius:14px;padding:15px;font-size:16px;font-weight:700;margin-top:10px}}.pay{{background:#1B2A7A;color:#fff}}.fail{{background:#EEF0F6;color:#333}}p{{color:#555}}</style></head>
<body><div class=c><span class=tag>SANDBOX · TEST MONEY</span><h1>{title}</h1><div class=amt>{amount}</div><p>{body}</p>{actions}</div></body></html>"""

def _order(db: Session, oid: str, t: str) -> M.Order:
    if not enabled(): raise HTTPException(404, "Not found")
    o = db.get(M.Order, oid)
    if not o or not hmac.compare_digest(t or "", sig(oid)) or not (o.provider_ref or "").startswith("sbx_"): raise HTTPException(404, "Checkout not found")
    return o

@router.get("/sandbox/pay/{oid}", response_class=HTMLResponse, dependencies=[Depends(_ip_limit("sandbox_pay"))])
def checkout(oid: str, t: str = "", db: Session = Depends(get_db)):
    o = _order(db, oid, t)
    amt = f"₹{o.amount / 100:,.2f}"
    if o.status != "created":
        from .pay_words import of
        w = of(db, o); done = o.status == "paid"; return PAGE.format(title="Already paid" if done else html.escape(w["title"]), amount=amt, body=("" if done else html.escape(w["say"]) + " ") + "You can go back to the LoopVib app.", actions="")
    oid, t = html.escape(str(oid), quote=True), html.escape(str(t or ""), quote=True)   # CodeQL reflective XSS: both come from the URL
    actions = (f'<form method=post action="/sandbox/pay/{oid}?t={t}"><input type=hidden name=result value=paid><button class=pay>Pay {amt} (test)</button></form>'
               f'<form method=post action="/sandbox/pay/{oid}?t={t}"><input type=hidden name=result value=failed><button class=fail>Simulate a failed payment</button></form>')
    return PAGE.format(title=html.escape(o.kind.replace("_", " ").title()), amount=amt,
                       body="This is the LoopVib staging sandbox. No real money moves. The real checkout replaces this page once test keys are added.", actions=actions)

@router.post("/sandbox/pay/{oid}", response_class=HTMLResponse, dependencies=[Depends(_ip_limit("sandbox_pay"))])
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
                       body=("Done — go back to the LoopVib app." if ok else "Nothing was charged. Go back to the app and try again."), actions="")
