"""PayU India hosted checkout (docs.payu.in, read 15 Dec 2026). Our order id is the txnid; every answer is checked with verify_payment."""
import hashlib
from ..resilience import http as httpx
from .common import TIMEOUT, ProviderError, ProviderRefused, body_of, call_create, err_text, paise, same

OWN_PAGE = True
def live(cfg: dict) -> bool: return cfg.get("mode") == "live"
def page(cfg: dict) -> str: return "https://secure.payu.in/_payment" if live(cfg) else "https://test.payu.in/_payment"
def api(cfg: dict) -> str: return "https://info.payu.in/merchant/postservice.php?form=2" if live(cfg) else "https://test.payu.in/merchant/postservice.php?form=2"
def h512(*x) -> str: return hashlib.sha512("|".join(str(v) for v in x).encode()).hexdigest()
def rupees(p: int) -> str: return f"{p // 100}.{p % 100:02d}"
def _plain(s: str | None, n: int, other: str) -> str: return "".join(c for c in (s or "") if c.isalnum() or c in " .-")[:n].strip() or other      # "|" would break the hash

def start(cfg: dict, *, order_id: str, amount: int, back: str, description: str, email: str | None = None, name: str | None = None, phone: str | None = None, methods: dict | None = None, **_) -> dict:
    f = {"key": cfg["merchantKey"], "txnid": order_id, "amount": rupees(amount), "productinfo": _plain(description, 100, "LoopVib"), "firstname": _plain(name, 60, "Customer"), "email": (email or "").replace("|", "")}
    if not f["email"]: raise ProviderRefused("PayU needs an email address. Add one in Account, or pay another way")
    f["hash"] = h512(f["key"], f["txnid"], f["amount"], f["productinfo"], f["firstname"], f["email"], "", "", "", "", "", "", "", "", "", "", cfg["salt"])      # udf1 to udf5 empty, then the five empty ones
    return {"action": page(cfg), "fields": {**f, "phone": phone or "", "surl": back, "furl": back}}

def _cmd(cfg: dict, command: str, var1: str, **more) -> dict: return {"key": cfg["merchantKey"], "command": command, "var1": var1, "hash": h512(cfg["merchantKey"], command, var1, cfg["salt"]), **more}
def _ask(cfg: dict, command: str, var1: str, **more) -> dict:
    try: r = httpx.post(api(cfg), data=_cmd(cfg, command, var1, **more), timeout=TIMEOUT)
    except httpx.HTTPError as e: raise ProviderError(f"PayU unreachable ({type(e).__name__})")
    if r.status_code != 200: raise ProviderError(f"PayU gave no clear answer: {err_text(r)}")
    return body_of("PayU", r)

def _txn(cfg: dict, order_id: str) -> dict | None:
    """What PayU holds for our order. None only when it says "Not Found"."""
    d = _ask(cfg, "verify_payment", order_id).get("transaction_details"); t = d.get(order_id) if isinstance(d, dict) else None
    if not isinstance(t, dict): raise ProviderError("PayU sent an unreadable answer")
    return None if str(t.get("mihpayid") or "Not Found").lower() == "not found" else t

def look(cfg: dict, order_id: str) -> dict:
    t = _txn(cfg, order_id); st = str((t or {}).get("status") or "").lower()
    if not t or st in ("failure", "not found"): return {"state": "none", "paid": 0}
    if st == "success": return {"state": "paid", "paid": paise(t.get("amt") if t.get("amt") is not None else t.get("transaction_amount"))}
    return {"state": "open", "paid": 0}

def token(refund_id: str) -> str: return refund_id if len(refund_id) <= 23 else hashlib.sha256(refund_id.encode()).hexdigest()[:23]      # PayU takes 23 characters

def refund(cfg: dict, *, link_id: str, amount: int, refund_id: str) -> dict:
    try: t = _txn(cfg, link_id)
    except ProviderError as e: raise ProviderRefused(str(e))      # nothing has been sent yet
    if not t or str(t.get("status")).lower() != "success": raise ProviderRefused("PayU has no completed payment for this order")
    from .. import sandbox
    j = call_create("PayU", lambda: httpx.post(api(cfg), data=_cmd(cfg, "cancel_refund_transaction", str(t["mihpayid"]), var2=token(refund_id), var3=rupees(amount), var5=f"{sandbox.base_url()}/webhooks/payu"), timeout=TIMEOUT), "refund")
    if str(j.get("status")) == "1": return {"ref": str(j.get("request_id") or refund_id), "status": "processing"}
    if "already used" in str(j.get("msg")).lower(): raise ProviderError("PayU says this refund was already asked for")
    raise ProviderRefused(f"PayU refused the refund: {str(j.get('msg'))[:120]}")

def find_refund(cfg: dict, *, link_id: str, refund_id: str) -> dict | None:
    t = _txn(cfg, link_id)
    if not t: return None
    d = _ask(cfg, "check_action_status", str(t["mihpayid"]), var2="payuid").get("transaction_details")
    if not isinstance(d, dict): raise ProviderError("PayU sent an unreadable answer")
    def rows(x):
        for v in x.values() if isinstance(x, dict) else []:
            if isinstance(v, dict): yield from ([v] if "token" in v else rows(v))
    x = next((v for v in rows(d) if v.get("token") == token(refund_id) and str(v.get("action")).lower() == "refund"), None)
    return {"ref": str(x.get("request_id") or ""), "amount": paise(x.get("amt")), "status": {"SUCCESS": "processed", "FAILURE": "failed"}.get(str(x.get("status")).upper(), "processing")} if x else None

def refund_status(cfg: dict, *, link_id: str, refund_id: str) -> str: return (find_refund(cfg, link_id=link_id, refund_id=refund_id) or {"status": "processing"})["status"]

def verify_webhook(cfg: dict, form: dict) -> bool:
    g = lambda k: form.get(k) or ""      # noqa: E731
    back = [cfg.get("salt") or "", g("status"), "", "", "", "", "", *(g(f"udf{i}") for i in (5, 4, 3, 2, 1)), g("email"), g("firstname"), g("productinfo"), g("amount"), g("txnid"), cfg.get("merchantKey") or ""]
    if g("splitInfo"): back[2:2] = [g("splitInfo")]
    extra = g("additional_charges") or g("additionalCharges")
    return bool(cfg.get("salt")) and (g("key") in ("", cfg.get("merchantKey"))) and same(h512(*([extra] if extra else []), *back), g("hash").lower())
def event_of(form: dict) -> dict: return {"order": form.get("txnid") if str(form.get("status")).lower() == "success" else None}

def test(cfg: dict) -> dict:
    try: j = _ask(cfg, "verify_payment", "vl_connection_check")
    except ProviderError as e: return {"ok": False, "message": str(e)}
    ok = isinstance(j.get("transaction_details"), dict)
    return {"ok": ok, "message": f"PayU accepted the keys ({'live' if live(cfg) else 'test'})" if ok else f"PayU rejected the keys: {str(j.get('msg'))[:120]}"}
