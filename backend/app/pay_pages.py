"""The payment page of PhonePe, Paytm and PayU (owner, 15 Dec 2026: "OK all"; keys come later, so nothing runs until they are stored and switched on).
  GET  /pay/go/{order}?t=     our own short page: the gateway is asked for its page when the person goes on
  POST /pay/go/{order}?t=     goes to the gateway
  GET/POST /pay/back/{order}  where the gateway sends the person afterwards: says nothing is final until the gateway itself confirms it
  POST /webhooks/phonepe, /webhooks/paytm, /webhooks/payu     signed events. An event is only a reason to ask the gateway (routes_money.confirm_and_mark)."""
import hashlib, hmac, html, json, logging
from urllib.parse import parse_qsl
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .ratelimit import ip_limit

router = APIRouter(); log = logging.getLogger("vibeloop.paypages")
CSS = ("body{font-family:system-ui,sans-serif;background:#eaf1ff;color:#0b1437;margin:0;padding:24px}main{max-width:420px;margin:8vh auto;background:#fff;border-radius:24px;padding:28px}h1{font-size:22px;margin:0 0 6px}"
       ".a{font-size:34px;font-weight:800;margin:8px 0 18px}p{color:#4a5578;line-height:1.5}button{width:100%;border:0;border-radius:999px;padding:15px;font:700 16px system-ui;background:#3b5bff;color:#fff}"
       ".b{display:block;text-align:center;text-decoration:none;border-radius:999px;padding:15px;font:700 16px system-ui;background:#3b5bff;color:#fff}"
       "@media(prefers-color-scheme:dark){body{background:#0b1437;color:#fff}main{background:#17235a}p{color:#b9c4ee}}")
NAMES = {"phonepe": "PhonePe", "paytm": "Paytm", "payu": "PayU"}

def sig(oid: str) -> str:
    from .hmac_keys import mac
    return mac("sandbox", f"paygo:{oid}".encode(), 24)

def link(oid: str) -> dict:
    from .providers.common import ProviderRefused
    from .sandbox import base_url
    if not base_url().startswith("http"): raise ProviderRefused("The server's public address isn't set")
    return {"ref": oid, "url": f"{base_url()}/pay/go/{oid}?t={sig(oid)}"}

def page(title: str, body: str, amount: int | None = None, form: str = "", code: int = 200, auto: str | None = None) -> HTMLResponse:
    e = html.escape; jump = f'<meta http-equiv=refresh content="1;url={e(auto, quote=True)}">' if auto else ""; shown = f"<div class=a>₹{amount / 100:,.2f}</div>" if amount is not None else ""
    return HTMLResponse(f'<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>LoopVib payment</title>{jump}<style>{CSS}</style></head>'
                        f"<body><main><h1>{e(title)}</h1>{shown}<p>{e(body)}</p>{form}</main></body></html>", code, {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})

def back_url(oid: str) -> str | None:
    """Where Razorpay and Cashfree send the person afterwards. None while the server has no public address."""
    from .sandbox import base_url
    return f"{base_url()}/pay/back/{oid}?t={sig(oid)}" if base_url().startswith("http") else None

def _order(db: Session, oid: str, t: str, own: bool = True) -> M.Order:
    from .providers.adapters import ADAPTERS
    o = db.get(M.Order, oid)
    if not o or o.provider not in (NAMES if own else ADAPTERS) or not hmac.compare_digest((t or "").encode(), sig(oid).encode()): raise HTTPException(404, "Payment not found")
    return o

def _closed(db: Session, o: M.Order) -> HTMLResponse | None:
    from .money_limits import link_ttl_ms
    if o.status == "paid": return page("Already paid", "You can go back to the LoopVib app.", o.amount)
    if o.status in ("creating", "unknown"): from .pay_words import of; w = of(db, o); return page(w["title"], w["say"], o.amount, code=409)      # it may have been paid: never "start again"
    if o.status != "created" or M.now_ms() - o.at > link_ttl_ms(db, o.kind): return page("This payment is closed", "Nothing more can be paid here. Start again in the LoopVib app.", code=409)
    return None

@router.get("/pay/go/{oid}", response_class=HTMLResponse, dependencies=[Depends(ip_limit("sandbox_pay"))])
def show(oid: str, t: str = "", db: Session = Depends(get_db)):
    o = _order(db, oid, t)
    if (no := _closed(db, o)): return no
    act = html.escape(f"/pay/go/{o.id}?t={sig(o.id)}", quote=True)
    return page(f"Pay with {NAMES[o.provider]}", "Test payment: no real money moves." if o.test_mode else "You finish the payment on the next page.", o.amount, f'<form method=post action="{act}"><button>Continue to {NAMES[o.provider]}</button></form>')

@router.post("/pay/go/{oid}", response_class=HTMLResponse, dependencies=[Depends(ip_limit("sandbox_pay"))])
def go(oid: str, t: str = "", db: Session = Depends(get_db)):
    o = _order(db, oid, t)
    if (no := _closed(db, o)): return no
    from . import money_pauses, pay_live, pay_methods
    from .first_release import payments_closed
    from .providers.adapters import ADAPTERS
    from .providers.common import ProviderError, ProviderRefused
    from .routes_integrations import get_config
    from .routes_money import payer_phone, usable
    from .sandbox import base_url
    from .v2common import real_email
    payments_closed(); money_pauses.check_order(db, o.kind, o.note)
    cfg = get_config(db, o.provider) if usable(db, o.provider) else None
    if not cfg or (pay_live.mode(o.provider, cfg) == "test") != o.test_mode: return page("Payments are paused", "Nothing was charged. Please try again later.", code=503)
    k = db.get(M.KV, ("paypage", o.id)); kept = k.value if k else {}
    if kept.get("url") and kept.get("until", 0) > M.now_ms(): return RedirectResponse(kept["url"], 303)
    u = db.get(M.User, o.user_id); name, amount, oid = o.provider, o.amount, o.id
    args = dict(order_id=oid, amount=amount, back=f"{base_url()}/pay/back/{oid}?t={sig(oid)}", user_id=o.user_id, description="LoopVib", email=real_email(u.email) if u else None, name=u.name if u else None,
                phone=payer_phone(u), methods=pay_methods.check_order(db, amount))
    db.commit()      # nothing is held while the gateway is asked
    try: r = ADAPTERS[name].start(cfg, **args)
    except ProviderRefused as e: log.warning("%s refused to open %s: %s", name, oid, e); return page("This payment could not be opened", "Nothing was charged. Go back to the LoopVib app and start again.", amount, code=502)
    except (ProviderError, KeyError) as e: log.warning("%s did not open %s: %s", name, oid, type(e).__name__); return page("No answer from the payment service", "Wait a minute, then open this page again. Check My payments first, so you don't pay twice.", amount, code=503)
    if r.get("url"):
        db.merge(M.KV(ns="paypage", key=oid, value={"url": r["url"], "until": M.now_ms() + r["keepSec"] * 1000})); db.commit()
        return RedirectResponse(r["url"], 303)
    e = lambda v: html.escape(str(v), quote=True)      # noqa: E731
    return page(f"Continue to {NAMES[name]}", "Your payment page is ready.", amount, f'<form method=post action="{e(r["action"])}">' + "".join(f'<input type=hidden name="{e(a)}" value="{e(b)}">' for a, b in r["fields"].items()) + f"<button>Open {NAMES[name]}</button></form>")

@router.get("/pay/back/{oid}", response_class=HTMLResponse, dependencies=[Depends(ip_limit("sandbox_pay"))], operation_id="pay_back_get")
@router.post("/pay/back/{oid}", response_class=HTMLResponse, dependencies=[Depends(ip_limit("sandbox_pay"))], operation_id="pay_back_post")
def back(oid: str, req: Request, t: str = "", db: Session = Depends(get_db)):
    """Nothing the browser brings is believed: the gateway is asked, as "Check again" in My payments does."""
    from . import pay_orders as PO
    o = _order(db, oid, t, own=False)
    if o.status in PO.OPEN and PO.may_ask(db, o): o, _ = PO.check(db, oid, "pay.back")
    phone = any(x in req.headers.get("user-agent", "") for x in ("Android", "iPhone", "iPad")); to = f"loopvib://open/PaymentResult?orderId={o.id}"      # on a phone: straight back to this same payment. It carries the order's number only; the app asks the server what became of it
    form = f'<a class=b href="{to}">Back to LoopVib</a>' if phone else ""; auto = to if phone else None
    if o.status == "paid": return page("Payment received", "Thank you. You can go back to the LoopVib app.", o.amount, form, auto=auto)
    if o.status in PO.OPEN: return page("We are checking your payment", "Go back to the LoopVib app. My payments shows the result. Please don't pay again until it is confirmed.", o.amount, form, auto=auto)
    from .pay_words import of
    w = of(db, o); return page(w["title"], w["say"] + " You can go back to the LoopVib app.", o.amount, form, auto=auto)

def _handle(db: Session, name: str, raw: bytes, got: dict) -> dict:
    from .routes_money import ask_first, confirm_and_mark, first_time
    eid = "sha256:" + hashlib.sha256(raw).hexdigest(); ref = got.get("order"); ans = ask_first(db, ref, name, eid)
    if not first_time(db, name, eid): return {"ok": True, "duplicate": True}
    if got.get("refund"):
        from .routes_recon import on_refund_event
        r = on_refund_event(db, name, got["refund"]); db.commit(); return {"ok": True, "refund": r.id if r else None, "status": r.status if r else None}
    o = confirm_and_mark(db, ref, name, ans); db.commit(); return {"ok": True, "order": o.id if o else None, "status": o.status if o else None}

def _no(name: str): log.warning("%s webhook rejected: bad signature", name); raise HTTPException(401, "Invalid signature")

def _phonepe(db: Session, raw: bytes, auth: str | None):
    from .providers import phonepe
    from .routes_integrations import get_config
    if not phonepe.verify_webhook((get_config(db, "phonepe") or {}).get("webhookSecret") or "", auth): _no("phonepe")
    try: ev = json.loads(raw)
    except ValueError: ev = None
    if not isinstance(ev, dict): raise HTTPException(400, "Bad JSON")
    return _handle(db, "phonepe", raw, phonepe.event_of(ev))

def _form(db: Session, name: str, raw: bytes):
    from .providers import paytm, payu
    from .routes_integrations import get_config
    cfg = get_config(db, name) or {}
    try: form = dict(parse_qsl(raw.decode(), keep_blank_values=True))
    except ValueError: raise HTTPException(400, "Bad form")
    if not (paytm.verify_webhook(cfg.get("merchantKey") or "", form) if name == "paytm" else payu.verify_webhook(cfg, form)): _no(name)
    return _handle(db, name, raw, (paytm if name == "paytm" else payu).event_of(form))

@router.post("/webhooks/phonepe")
async def wh_phonepe(req: Request, authorization: str | None = Header(default=None)):
    from .routes_money import _in_thread
    return await _in_thread(_phonepe, await req.body(), authorization)

@router.post("/webhooks/paytm")
async def wh_paytm(req: Request):
    from .routes_money import _in_thread
    return await _in_thread(_form, "paytm", await req.body())

@router.post("/webhooks/payu")
async def wh_payu(req: Request):
    from .routes_money import _in_thread
    return await _in_thread(_form, "payu", await req.body())
