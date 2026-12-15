"""PhonePe Standard Checkout v2 (developer.phonepe.com, read 15 Dec 2026). Amounts are paise; our order id is the merchantOrderId."""
import threading, time
from ..resilience import http as httpx
from .common import TIMEOUT, ProviderError, ProviderRefused, body_of, call_create, err_text, same

OWN_PAGE = True      # the person opens our page first (pay_pages.py); the gateway is asked for its page then
LIFE_SEC = 3600      # the longest PhonePe allows
_tok: dict = {}; _lock = threading.Lock()

def live(cfg: dict) -> bool: return cfg.get("mode") == "live"
def base(cfg: dict) -> str: return "https://api.phonepe.com/apis/pg" if live(cfg) else "https://api-preprod.phonepe.com/apis/pg-sandbox"
def auth_url(cfg: dict) -> str: return "https://api.phonepe.com/apis/identity-manager/v1/oauth/token" if live(cfg) else f"{base(cfg)}/v1/oauth/token"

def token(cfg: dict) -> str:
    k = (cfg["clientId"], cfg["clientSecret"], live(cfg))
    with _lock: t = _tok.get(k)
    if t and t[1] > time.time() + 60: return t[0]
    j = call_create("PhonePe", lambda: httpx.post(auth_url(cfg), data={"client_id": cfg["clientId"], "client_version": cfg.get("clientVersion") or "1", "client_secret": cfg["clientSecret"], "grant_type": "client_credentials"}, timeout=TIMEOUT), "sign-in")
    if not j.get("access_token"): raise ProviderRefused("PhonePe gave no access token")
    with _lock:
        _tok.clear(); _tok[k] = (j["access_token"], float(j.get("expires_at") or time.time() + 300))
    return j["access_token"]

def headers(cfg: dict) -> dict: return {"Authorization": f"O-Bearer {token(cfg)}"}

def start(cfg: dict, *, order_id: str, amount: int, back: str, methods: dict | None = None, **_) -> dict:
    flow: dict = {"type": "PG_CHECKOUT", "merchantUrls": {"redirectUrl": back}}
    if methods and (on := [x for k, xs in (("upi", ("UPI_INTENT", "UPI_QR")), ("card", ("CARD",)), ("netbanking", ("NET_BANKING",))) if methods.get(k) for x in xs]):
        flow["paymentModeConfig"] = {"enabledPaymentModes": [{"type": x} for x in on]}
    h = headers(cfg); j = call_create("PhonePe", lambda: httpx.post(f"{base(cfg)}/checkout/v2/pay", json={"merchantOrderId": order_id, "amount": amount, "expireAfter": LIFE_SEC, "paymentFlow": flow}, headers=h, timeout=TIMEOUT))
    url = j.get("redirectUrl")
    if not isinstance(url, str) or not url.startswith("https://"): raise ProviderError("PhonePe answered without a payment page")
    return {"url": url, "keepSec": LIFE_SEC - 120}

def _get(cfg: dict, path: str) -> dict | None:
    """None: PhonePe says there is no such order or refund."""
    try: r = httpx.get(f"{base(cfg)}{path}", headers=headers(cfg), timeout=TIMEOUT)
    except httpx.HTTPError as e: raise ProviderError(f"PhonePe unreachable ({type(e).__name__})")
    if r.status_code == 404 or (r.status_code == 400 and "INVALID_MERCHANT_ORDER_ID" in r.text): return None
    if r.status_code != 200: raise ProviderError(f"PhonePe gave no clear answer: {err_text(r)}")
    return body_of("PhonePe", r)

def look(cfg: dict, order_id: str) -> dict:
    j = _get(cfg, f"/checkout/v2/order/{order_id}/status?details=false")
    if j is None: return {"state": "none", "paid": 0}
    if j.get("state") == "COMPLETED":
        try: return {"state": "paid", "paid": int(j["amount"])}
        except (KeyError, TypeError, ValueError): raise ProviderError("PhonePe sent an unreadable amount")
    if j.get("state") not in ("PENDING", "FAILED"): raise ProviderError("PhonePe sent an unreadable answer")
    return {"state": "open" if j["state"] == "PENDING" else "dead", "paid": 0}

def _st(s) -> str: return {"COMPLETED": "processed", "FAILED": "failed"}.get(str(s or "").upper(), "processing")

def refund(cfg: dict, *, link_id: str, amount: int, refund_id: str) -> dict:
    h = headers(cfg); j = call_create("PhonePe", lambda: httpx.post(f"{base(cfg)}/payments/v2/refund", json={"merchantRefundId": refund_id, "originalMerchantOrderId": link_id, "amount": amount}, headers=h, timeout=TIMEOUT), "refund")
    return {"ref": j.get("refundId") or refund_id, "status": _st(j.get("state"))}

def find_refund(cfg: dict, *, link_id: str, refund_id: str) -> dict | None:
    j = _get(cfg, f"/payments/v2/refund/{refund_id}/status")
    if j is None: return None
    if j.get("originalMerchantOrderId") != link_id: raise ProviderError("PhonePe sent an unreadable answer")
    return {"ref": j.get("refundId"), "amount": int(j.get("amount") or 0), "status": _st(j.get("state"))}

def refund_status(cfg: dict, *, link_id: str, refund_id: str) -> str: return (find_refund(cfg, link_id=link_id, refund_id=refund_id) or {"status": "processing"})["status"]

def verify_webhook(secret: str, header: str | None) -> bool:
    """The "SHA" kind of webhook: Authorization is SHA256(username:password), both chosen by us in PhonePe's dashboard and stored here as "username:password"."""
    import hashlib
    got = (header or "").strip(); got = got.split(None, 1)[1] if got[:7].upper() == "SHA256 " else got
    return ":" in (secret or "") and same(hashlib.sha256(secret.encode()).hexdigest(), got.lower())

def event_of(ev: dict) -> dict:
    p = ev.get("payload") if isinstance(ev.get("payload"), dict) else {}
    if str(ev.get("event", "")).startswith("pg.refund."):
        st = _st(p.get("state")); return {"refund": None if st == "processing" or not p.get("merchantRefundId") else {"refundId": p["merchantRefundId"], "ref": p.get("refundId"), "status": st}}
    return {"order": p.get("merchantOrderId") if ev.get("event") == "checkout.order.completed" and p.get("state") == "COMPLETED" else None}

def test(cfg: dict) -> dict:
    try: token(cfg); return {"ok": True, "message": f"PhonePe accepted the keys ({'live' if live(cfg) else 'sandbox'})"}
    except ProviderError as e: return {"ok": False, "message": str(e)}
