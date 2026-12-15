"""Paytm Payments hosted page (paytmpayments.com/docs, read 15 Dec 2026). Signatures as in Paytm's own checksum library: AES-128-CBC over sha256(text|salt)+salt."""
import base64, hashlib, json, secrets, string
from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from ..resilience import http as httpx
from .common import TIMEOUT, ProviderError, ProviderRefused, body_of, call_create, err_text, paise, same

OWN_PAGE = True
IV = b"@@@@&&&&####$$$$"

def live(cfg: dict) -> bool: return cfg.get("mode") == "live"
def page(cfg: dict) -> str: return "https://secure.paytmpayments.com" if live(cfg) else "https://securestage.paytmpayments.com"
def api(cfg: dict) -> str: return "https://securegw.paytmpayments.in" if live(cfg) else "https://securegw-stage.paytmpayments.in"

def _hash(text: str, salt: str) -> str: return hashlib.sha256(f"{text}|{salt}".encode()).hexdigest() + salt
def sign(text: str, key: str, salt: str | None = None) -> str:
    salt = salt or "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(4))
    p = padding.PKCS7(128).padder(); data = p.update(_hash(text, salt).encode()) + p.finalize()
    try: e = Cipher(algorithms.AES(key.encode()), modes.CBC(IV)).encryptor()
    except ValueError: raise ProviderRefused("The Paytm merchant key has the wrong length")
    return base64.b64encode(e.update(data) + e.finalize()).decode()
def verify(text: str, key: str, signature: str | None) -> bool:
    try:
        d = Cipher(algorithms.AES(key.encode()), modes.CBC(IV)).decryptor(); raw = d.update(base64.b64decode(signature or "", validate=True)) + d.finalize()
        u = padding.PKCS7(128).unpadder(); got = (u.update(raw) + u.finalize()).decode()
    except ValueError: return False
    return len(got) == 68 and same(_hash(text, got[-4:]), got)
def form_text(form: dict) -> str: return "|".join("" if form[k] is None or str(form[k]).lower() == "null" else str(form[k]) for k in sorted(form) if k != "CHECKSUMHASH")

def _post(cfg: dict, url: str, body: dict):
    b = json.dumps(body)      # what is signed is exactly what is sent
    return httpx.post(url, content='{"body":' + b + ',"head":' + json.dumps({"signature": sign(b, cfg["merchantKey"])}) + "}", headers={"Content-Type": "application/json"}, timeout=TIMEOUT)
def _body(j: dict) -> tuple[dict, dict]:
    b = j.get("body"); i = b.get("resultInfo") if isinstance(b, dict) else None
    if not isinstance(i, dict): raise ProviderError("Paytm sent an unreadable answer")
    return b, i
def rupees(p: int) -> str: return f"{p // 100}.{p % 100:02d}"

def start(cfg: dict, *, order_id: str, amount: int, back: str, user_id: str, methods: dict | None = None, **_) -> dict:
    body = {"requestType": "Payment", "mid": cfg["mid"], "websiteName": cfg.get("website") or ("DEFAULT" if live(cfg) else "WEBSTAGING"), "orderId": order_id, "txnAmount": {"value": rupees(amount), "currency": "INR"},
            "userInfo": {"custId": user_id}, "callbackUrl": back}
    b, i = _body(call_create("Paytm", lambda: _post(cfg, f"{page(cfg)}/theia/api/v1/initiateTransaction?mid={cfg['mid']}&orderId={order_id}", body)))
    if i.get("resultStatus") != "S" or not b.get("txnToken"): raise (ProviderRefused if i.get("resultStatus") == "F" else ProviderError)(f"Paytm: {str(i.get('resultMsg'))[:120]}")
    return {"action": f"{page(cfg)}/theia/api/v1/showPaymentPage?mid={cfg['mid']}&orderId={order_id}", "fields": {"mid": cfg["mid"], "orderId": order_id, "txnToken": b["txnToken"]}}

def _ask(cfg: dict, path: str, body: dict) -> tuple[dict, dict]:
    try: r = _post(cfg, api(cfg) + path, {"mid": cfg["mid"], **body})
    except httpx.HTTPError as e: raise ProviderError(f"Paytm unreachable ({type(e).__name__})")
    if r.status_code != 200: raise ProviderError(f"Paytm gave no clear answer: {err_text(r)}")
    return _body(body_of("Paytm", r))

def _order(cfg: dict, order_id: str) -> tuple[dict, str]:
    b, i = _ask(cfg, "/v3/order/status", {"orderId": order_id}); st = i.get("resultStatus")
    if st not in ("TXN_SUCCESS", "TXN_FAILURE", "PENDING", "NO_RECORD_FOUND"): raise ProviderError("Paytm sent an unreadable answer")
    if st == "TXN_SUCCESS" and b.get("orderId") != order_id: raise ProviderError("Paytm answered for another order")
    if st == "TXN_FAILURE" and not b.get("orderId"): raise ProviderError(f"Paytm: {str(i.get('resultMsg'))[:120]}")      # about our request (bad signature, wrong mid), not about the payment
    return b, st

def look(cfg: dict, order_id: str) -> dict:
    b, st = _order(cfg, order_id)
    return {"state": {"TXN_SUCCESS": "paid", "PENDING": "open", "TXN_FAILURE": "none", "NO_RECORD_FOUND": "none"}[st], "paid": paise(b.get("txnAmount")) if st == "TXN_SUCCESS" else 0}

def refund(cfg: dict, *, link_id: str, amount: int, refund_id: str) -> dict:
    try: b, st = _order(cfg, link_id)      # nothing has been sent yet: any failure here is a definite "no refund"
    except ProviderError as e: raise ProviderRefused(str(e))
    if st != "TXN_SUCCESS" or not b.get("txnId"): raise ProviderRefused("Paytm has no completed payment for this order")
    b, i = _body(call_create("Paytm", lambda: _post(cfg, f"{api(cfg)}/refund/apply", {"mid": cfg["mid"], "txnType": "REFUND", "orderId": link_id, "txnId": b["txnId"], "refId": refund_id, "refundAmount": rupees(amount)}), "refund"))
    if i.get("resultStatus") == "PENDING": return {"ref": b.get("refundId") or refund_id, "status": "processing"}      # Paytm settles every refund later
    if str(i.get("resultCode")) in ("617", "629"): raise ProviderError("Paytm says this refund was already raised")      # an earlier copy arrived: look it up, never send another
    raise (ProviderRefused if i.get("resultStatus") == "TXN_FAILURE" else ProviderError)(f"Paytm refused the refund: {str(i.get('resultMsg'))[:120]}")

def find_refund(cfg: dict, *, link_id: str, refund_id: str) -> dict | None:
    b, i = _ask(cfg, "/v2/refund/status", {"orderId": link_id, "refId": refund_id}); st = i.get("resultStatus")
    if st == "NO_RECORD_FOUND" or str(i.get("resultCode")) == "631": return None
    if b.get("refId") != refund_id: raise ProviderError(f"Paytm: {str(i.get('resultMsg'))[:120]}")
    return {"ref": b.get("refundId"), "amount": paise(b.get("refundAmount")), "status": {"TXN_SUCCESS": "processed", "TXN_FAILURE": "failed"}.get(st, "processing")}

def refund_status(cfg: dict, *, link_id: str, refund_id: str) -> str: return (find_refund(cfg, link_id=link_id, refund_id=refund_id) or {"status": "processing"})["status"]

def verify_webhook(key: str, form: dict) -> bool: return bool(key) and verify(form_text(form), key, form.get("CHECKSUMHASH"))
def event_of(form: dict) -> dict: return {"order": form.get("ORDERID") if form.get("STATUS") == "TXN_SUCCESS" else None}

def test(cfg: dict) -> dict:
    """An order that can't exist: good keys answer "no such order", a wrong key answers "checksum invalid"."""
    try: _order(cfg, "vl_connection_check"); return {"ok": True, "message": f"Paytm accepted the keys ({'live' if live(cfg) else 'staging'})"}
    except ProviderError as e: return {"ok": False, "message": str(e)}
