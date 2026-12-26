"""Razorpay Payment Links API. Test vs live is decided by the key (rzp_test_… / rzp_live_…); the base URL is the same."""
from ..resilience import http as httpx  # EM-21-032 circuit breaker per provider host
from .common import TIMEOUT, ProviderError, ProviderRefused, body_of, call_create, hmac_hex, made, same, err_text

BASE = "https://api.razorpay.com/v1"

def create_link(cfg: dict, *, order_id: str, amount: int, currency: str, description: str, email: str | None, name: str | None, methods: dict | None = None, expires_at: int | None = None, back: str | None = None) -> dict:
    body = {"amount": amount, "currency": currency, "description": description[:2048], "reference_id": order_id, "notes": {"orderId": order_id},
            "notify": {"email": False, "sms": False}, "reminder_enable": False}
    if expires_at: body["expire_by"] = expires_at
    if back: body |= {"callback_url": back, "callback_method": "get"}      # our own page afterwards: it asks the gateway at once
    if methods:  # ADMIN-4: limit the hosted checkout to the enabled methods
        body["options"] = {"checkout": {"method": {k: "1" if methods.get(k) else "0" for k in ("upi", "card", "netbanking", "wallet")}}}
        if methods.get("card") and (off := [t for t, v in (methods.get("cardTypes") or {}).items() if not v]):      # only debit, or only credit
            body["options"]["checkout"]["config"] = {"display": {"hide": [{"method": "card", "types": off}]}}
    if email: body["customer"] = {"email": email, **({"name": name} if name else {})}
    j = call_create("Razorpay", lambda: httpx.post(f"{BASE}/payment_links", json=body, auth=(cfg["keyId"], cfg["keySecret"]), timeout=TIMEOUT))
    return made("Razorpay", j.get("id"), j.get("short_url"))

def test(cfg: dict) -> dict:
    try: r = httpx.get(f"{BASE}/payment_links", params={"count": 1}, auth=(cfg["keyId"], cfg["keySecret"]), timeout=TIMEOUT)
    except httpx.HTTPError as e: return {"ok": False, "message": f"Razorpay unreachable ({type(e).__name__})"}
    if r.status_code == 200: return {"ok": True, "message": "Razorpay accepted the keys" + (" (test mode)" if cfg["keyId"].startswith("rzp_test_") else "")}
    return {"ok": False, "message": f"Razorpay rejected the keys — {err_text(r)}"}

def verify_webhook(secret: str, body: bytes, signature: str | None) -> bool:
    """X-Razorpay-Signature = hex(HMAC-SHA256(raw body, webhook secret))."""
    return bool(secret) and same(hmac_hex(secret, body), signature)

def paid_reference(event: dict) -> str | None:
    """Our order id from a payment_link.paid / order.paid event."""
    if event.get("event") not in ("payment_link.paid", "order.paid"): return None
    p = event.get("payload") or {}
    link = ((p.get("payment_link") or {}).get("entity") or {})
    if link.get("reference_id"): return link["reference_id"]
    order = ((p.get("order") or {}).get("entity") or {})
    return (order.get("notes") or {}).get("orderId") or order.get("receipt")


def link_paid(cfg: dict, link_id: str) -> int:
    """Paise the provider says were actually paid on this payment link (0 = not paid). Raises ProviderError if unreachable."""
    try: r = httpx.get(f"{BASE}/payment_links/{link_id}", auth=(cfg["keyId"], cfg["keySecret"]), timeout=TIMEOUT)
    except httpx.HTTPError as e: raise ProviderError(f"Razorpay unreachable ({type(e).__name__})")
    if r.status_code >= 300: raise ProviderError(f"Razorpay couldn't find the payment link — {err_text(r)}")
    j = r.json(); return int(j.get("amount_paid") or 0) if j.get("status") == "paid" else 0


def find_links(cfg: dict, order_id: str) -> list[dict]:
    """Links the gateway holds for OUR order id. [] only when it clearly answered that there are none."""
    try: r = httpx.get(f"{BASE}/payment_links", params={"reference_id": order_id}, auth=(cfg["keyId"], cfg["keySecret"]), timeout=TIMEOUT)
    except httpx.HTTPError as e: raise ProviderError(f"Razorpay unreachable ({type(e).__name__})")
    if r.status_code != 200: raise ProviderError(f"Razorpay link search failed — {err_text(r)}")
    items = body_of("Razorpay", r).get("payment_links")
    if not isinstance(items, list): raise ProviderError("Razorpay sent an unreadable answer")
    # Anything else in the list means the filter was not applied, so "ours is not here" would prove nothing.
    if any(not isinstance(x, dict) or x.get("reference_id") != order_id for x in items): raise ProviderError("Razorpay link search was not filtered")
    try: return [{"ref": x["id"], "url": x.get("short_url"), "amount": int(x["amount"]), "paid": int(x.get("amount_paid") or 0), "currency": x["currency"],
                  "state": {"paid": "paid", "cancelled": "dead", "expired": "dead"}.get(x.get("status"), "open")} for x in items]
    except (KeyError, TypeError, ValueError): raise ProviderError("Razorpay sent an unreadable answer")


# ---------- refunds ----------
def _payment_of_link(cfg: dict, link_id: str) -> str:
    """The captured payment id behind a payment link (refunds go against the payment, not the link)."""
    try: r = httpx.get(f"{BASE}/payment_links/{link_id}", auth=(cfg["keyId"], cfg["keySecret"]), timeout=TIMEOUT)
    except httpx.HTTPError as e: raise ProviderError(f"Razorpay unreachable ({type(e).__name__})")
    if r.status_code >= 300: raise ProviderError(f"Razorpay couldn't find the payment link — {err_text(r)}")
    pays = [p for p in (r.json().get("payments") or []) if p.get("status") in ("captured", "authorized")]
    if not pays: raise ProviderError("No captured payment on this payment link")
    return pays[0]["payment_id"]

def refund(cfg: dict, *, link_id: str, amount: int, refund_id: str) -> dict:
    """Create a refund (minor units). notes.refundId carries our id so the refund webhook can be matched."""
    try: pid = _payment_of_link(cfg, link_id)   # nothing has been sent yet: any failure here is a definite "no refund"
    except (ProviderError, ValueError, KeyError) as e: raise ProviderRefused(str(e) if isinstance(e, ProviderError) else "Razorpay sent an unreadable answer")
    j = call_create("Razorpay", lambda: httpx.post(f"{BASE}/payments/{pid}/refund", json={"amount": amount, "speed": "normal", "receipt": refund_id[:40], "notes": {"refundId": refund_id}},
                                                 auth=(cfg["keyId"], cfg["keySecret"]), timeout=TIMEOUT), "refund")
    return {"ref": j.get("id"), "status": {"processed": "processed", "failed": "failed"}.get(j.get("status"), "processing")}

def find_refund(cfg: dict, *, link_id: str, refund_id: str) -> dict | None:
    """The gateway's refund carrying OUR id, or None. None is NOT proof that there isn't one (unproven without a test account)."""
    pid = _payment_of_link(cfg, link_id)
    try: r = httpx.get(f"{BASE}/payments/{pid}/refunds", params={"count": 100}, auth=(cfg["keyId"], cfg["keySecret"]), timeout=TIMEOUT)
    except httpx.HTTPError as e: raise ProviderError(f"Razorpay unreachable ({type(e).__name__})")
    if r.status_code != 200: raise ProviderError(f"Razorpay refund search failed — {err_text(r)}")
    items = body_of("Razorpay", r).get("items")
    if not isinstance(items, list): raise ProviderError("Razorpay sent an unreadable answer")
    mine = [x for x in items if isinstance(x, dict) and ((x.get("notes") or {}) if isinstance(x.get("notes"), dict) else {}).get("refundId") == refund_id]
    if len(mine) > 1: raise ProviderError("More than one refund carries this id")
    return {"ref": mine[0].get("id"), "amount": mine[0].get("amount"), "status": {"processed": "processed", "failed": "failed"}.get(mine[0].get("status"), "processing")} if mine else None

def refund_status(cfg: dict, refund_ref: str) -> str:
    try: r = httpx.get(f"{BASE}/refunds/{refund_ref}", auth=(cfg["keyId"], cfg["keySecret"]), timeout=TIMEOUT)
    except httpx.HTTPError as e: raise ProviderError(f"Razorpay unreachable ({type(e).__name__})")
    if r.status_code >= 300: raise ProviderError(f"Razorpay refund lookup failed — {err_text(r)}")
    return {"processed": "processed", "failed": "failed"}.get(r.json().get("status"), "processing")

def refund_event(event: dict) -> dict | None:
    """refund.processed / refund.failed → {refundId (ours), ref, status}."""
    if event.get("event") not in ("refund.processed", "refund.failed"): return None
    ent = (((event.get("payload") or {}).get("refund") or {}).get("entity") or {})
    rid = (ent.get("notes") or {}).get("refundId") or ent.get("receipt")
    if not rid: return None
    return {"refundId": rid, "ref": ent.get("id"), "status": "processed" if event["event"] == "refund.processed" else "failed"}


def settlements(cfg: dict, *, since: int, until: int) -> list[dict]:
    """Processed settlements between two unix-ms instants → [{reference, gross, fees, feeTax, utr, at}].
    Razorpay reports amount = paid to bank, fees = total charges including GST, tax = the GST part."""
    out, skip = [], 0
    while True:
        try: r = httpx.get(f"{BASE}/settlements", params={"from": since // 1000, "to": until // 1000, "count": 100, "skip": skip},
                           auth=(cfg["keyId"], cfg["keySecret"]), timeout=TIMEOUT)
        except httpx.HTTPError as e: raise ProviderError(f"Razorpay unreachable ({type(e).__name__})")
        if r.status_code >= 300: raise ProviderError(f"Razorpay settlements failed: {err_text(r)}")
        items = r.json().get("items") or []
        for s in items:
            if s.get("status") != "processed": continue
            fees, tax = int(s.get("fees") or 0), int(s.get("tax") or 0)
            out.append({"reference": s["id"], "gross": int(s["amount"]) + fees, "fees": fees - tax, "feeTax": tax, "utr": s.get("utr"), "at": int(s.get("created_at") or 0) * 1000})
        if len(items) < 100: return out
        skip += 100
