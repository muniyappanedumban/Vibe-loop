"""Cashfree PG Payment Links API (sandbox.cashfree.com in test mode, api.cashfree.com in live)."""
from ..resilience import http as httpx  # EM-21-032 circuit breaker per provider host
from .common import TIMEOUT, ProviderError, ProviderRefused, body_of, call_create, hmac_b64, made, paise, same, err_text

API_VERSION = "2023-08-01"
def base(cfg: dict) -> str: return "https://api.cashfree.com/pg" if cfg.get("mode") == "live" else "https://sandbox.cashfree.com/pg"
def headers(cfg: dict) -> dict: return {"x-client-id": cfg["appId"], "x-client-secret": cfg["secretKey"], "x-api-version": API_VERSION}

def create_link(cfg: dict, *, order_id: str, amount: int, currency: str, description: str, email: str | None, name: str | None, phone: str | None, methods: dict | None = None, expires_at: int | None = None, back: str | None = None) -> dict:
    cust = {k: v for k, v in {"customer_email": email, "customer_name": name, "customer_phone": phone}.items() if v}
    body = {"link_id": order_id, "link_amount": round(amount / 100, 2), "link_currency": currency, "link_purpose": description[:500],
            "customer_details": cust, "link_notify": {"send_email": False, "send_sms": False}, "link_notes": {"orderId": order_id}}
    if expires_at:
        import datetime as dt
        body["link_expiry_time"] = dt.datetime.fromtimestamp(expires_at, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if methods:  # ADMIN-4: upi | cc,dc | nb | app (wallets)
        pm = [*(["upi"] if methods.get("upi") else []), *([c for c, t in (("cc", "credit"), ("dc", "debit")) if (methods.get("cardTypes") or {}).get(t, True)] if methods.get("card") else []), *(["nb"] if methods.get("netbanking") else []), *(["app"] if methods.get("wallet") else [])]
        body["link_meta"] = {"payment_methods": ",".join(pm)}
    if back: body["link_meta"] = {**(body.get("link_meta") or {}), "return_url": back}      # our own page afterwards: it asks the gateway at once
    j = call_create("Cashfree", lambda: httpx.post(f"{base(cfg)}/links", json=body, headers=headers(cfg), timeout=TIMEOUT))
    return made("Cashfree", j.get("link_id") or order_id, j.get("link_url"))

def test(cfg: dict) -> dict:
    """Valid credentials → 404 for an unknown link; invalid → 401."""
    try: r = httpx.get(f"{base(cfg)}/links/vl_connection_check", headers=headers(cfg), timeout=TIMEOUT)
    except httpx.HTTPError as e: return {"ok": False, "message": f"Cashfree unreachable ({type(e).__name__})"}
    if r.status_code in (200, 404): return {"ok": True, "message": f"Cashfree accepted the keys ({'live' if cfg.get('mode') == 'live' else 'sandbox'})"}
    return {"ok": False, "message": f"Cashfree rejected the keys — {err_text(r)}"}

def verify_webhook(secret: str, timestamp: str | None, body: bytes, signature: str | None) -> bool:
    """x-webhook-signature = base64(HMAC-SHA256(timestamp + raw body, secret))."""
    if not secret or not timestamp: return False
    return same(hmac_b64(secret, timestamp.encode() + body), signature)

def paid_reference(event: dict) -> str | None:
    d = event.get("data") or {}
    if event.get("type") == "PAYMENT_LINK_EVENT" and d.get("link_status") == "PAID":
        return (d.get("link_notes") or {}).get("orderId") or d.get("link_id")
    if event.get("type") == "PAYMENT_SUCCESS_WEBHOOK":
        return ((d.get("order") or {}).get("order_tags") or {}).get("link_id") or (d.get("order") or {}).get("order_id")
    return None


def link_paid(cfg: dict, link_id: str) -> int:
    """Paise Cashfree says were paid on this link (0 = not paid). Raises ProviderError if unreachable."""
    try: r = httpx.get(f"{base(cfg)}/links/{link_id}", headers=headers(cfg), timeout=TIMEOUT)
    except httpx.HTTPError as e: raise ProviderError(f"Cashfree unreachable ({type(e).__name__})")
    if r.status_code >= 300: raise ProviderError(f"Cashfree couldn't find the link — {err_text(r)}")
    j = r.json(); return round(float(j.get("link_amount_paid") or 0) * 100) if j.get("link_status") == "PAID" else 0


def find_links(cfg: dict, order_id: str) -> list[dict]:
    """The link the gateway holds for OUR order id (link_id is our id). [] only on a clear "not found"."""
    try: r = httpx.get(f"{base(cfg)}/links/{order_id}", headers=headers(cfg), timeout=TIMEOUT)
    except httpx.HTTPError as e: raise ProviderError(f"Cashfree unreachable ({type(e).__name__})")
    if r.status_code == 404: return []
    if r.status_code != 200: raise ProviderError(f"Cashfree link search failed — {err_text(r)}")
    x = body_of("Cashfree", r)
    if x.get("link_id") != order_id or not x.get("link_currency") or x.get("link_amount") is None: raise ProviderError("Cashfree sent an unreadable answer")
    return [{"ref": x["link_id"], "url": x.get("link_url"), "amount": paise(x["link_amount"]), "paid": paise(x.get("link_amount_paid")), "currency": x["link_currency"],
             "state": {"PAID": "paid", "CANCELLED": "dead", "EXPIRED": "dead"}.get(x.get("link_status"), "open")}]


# ---------- refunds ----------
def _order_of_link(cfg: dict, link_id: str) -> str:
    try: r = httpx.get(f"{base(cfg)}/links/{link_id}/orders", headers=headers(cfg), timeout=TIMEOUT)
    except httpx.HTTPError as e: raise ProviderError(f"Cashfree unreachable ({type(e).__name__})")
    if r.status_code >= 300: raise ProviderError(f"Cashfree couldn't find the link's orders — {err_text(r)}")
    orders = r.json() if isinstance(r.json(), list) else (r.json().get("orders") or [])
    paid = [o for o in orders if o.get("order_status") == "PAID"]
    if not paid: raise ProviderError("No paid order on this payment link")
    return paid[0]["order_id"]

def refund(cfg: dict, *, link_id: str, amount: int, refund_id: str) -> dict:
    """refund_id is ours — Cashfree treats it as the idempotency key, so a retry can't refund twice."""
    try: oid = _order_of_link(cfg, link_id)   # nothing has been sent yet: any failure here is a definite "no refund"
    except (ProviderError, ValueError, KeyError) as e: raise ProviderRefused(str(e) if isinstance(e, ProviderError) else "Cashfree sent an unreadable answer")
    body = {"refund_amount": round(amount / 100, 2), "refund_id": refund_id, "refund_note": "LoopVib refund", "refund_speed": "STANDARD"}
    j = call_create("Cashfree", lambda: httpx.post(f"{base(cfg)}/orders/{oid}/refunds", json=body, headers=headers(cfg), timeout=TIMEOUT), "refund")
    return {"ref": j.get("cf_refund_id") or refund_id, "status": _st(j.get("refund_status")), "orderId": oid}

def _st(s: str | None) -> str: return {"SUCCESS": "processed", "CANCELLED": "failed", "FAILED": "failed"}.get((s or "").upper(), "processing")

def find_refund(cfg: dict, *, link_id: str, refund_id: str) -> dict | None:
    """Our refund id is the gateway's too. None (404) is NOT treated as proof that there isn't one (unproven without a test account)."""
    oid = _order_of_link(cfg, link_id)
    try: r = httpx.get(f"{base(cfg)}/orders/{oid}/refunds/{refund_id}", headers=headers(cfg), timeout=TIMEOUT)
    except httpx.HTTPError as e: raise ProviderError(f"Cashfree unreachable ({type(e).__name__})")
    if r.status_code == 404: return None
    if r.status_code != 200: raise ProviderError(f"Cashfree refund search failed — {err_text(r)}")
    x = body_of("Cashfree", r)
    if x.get("refund_id") != refund_id: raise ProviderError("Cashfree sent an unreadable answer")
    return {"ref": x.get("cf_refund_id"), "amount": paise(x.get("refund_amount")), "status": _st(x.get("refund_status"))}

def refund_status(cfg: dict, *, link_id: str, refund_id: str) -> str:
    oid = _order_of_link(cfg, link_id)
    try: r = httpx.get(f"{base(cfg)}/orders/{oid}/refunds/{refund_id}", headers=headers(cfg), timeout=TIMEOUT)
    except httpx.HTTPError as e: raise ProviderError(f"Cashfree unreachable ({type(e).__name__})")
    if r.status_code >= 300: raise ProviderError(f"Cashfree refund lookup failed — {err_text(r)}")
    return _st(r.json().get("refund_status"))

def refund_event(event: dict) -> dict | None:
    """REFUND_STATUS_WEBHOOK → {refundId (ours), ref, status}."""
    if event.get("type") != "REFUND_STATUS_WEBHOOK": return None
    rf = ((event.get("data") or {}).get("refund") or {})
    if not rf.get("refund_id"): return None
    st = _st(rf.get("refund_status"))
    return None if st == "processing" else {"refundId": rf["refund_id"], "ref": rf.get("cf_refund_id"), "status": st}


def settlements(cfg: dict, *, since: int, until: int) -> list[dict]:
    """Settlements between two unix-ms instants → [{reference, gross, fees, feeTax, utr, at}].
    Cashfree reports payment_amount (gross), service_charge and service_tax (GST on the charge), amount_settled."""
    import datetime as dt
    iso = lambda ms: dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    out, cursor = [], None
    while True:
        body = {"pagination": {"limit": 100, **({"cursor": cursor} if cursor else {})}, "filters": {"start_date": iso(since), "end_date": iso(until)}}
        try: r = httpx.post(f"{base(cfg)}/settlements", json=body, headers=headers(cfg), timeout=TIMEOUT)
        except httpx.HTTPError as e: raise ProviderError(f"Cashfree unreachable ({type(e).__name__})")
        if r.status_code >= 300: raise ProviderError(f"Cashfree settlements failed: {err_text(r)}")
        j = r.json()
        for s in j.get("data") or []:
            to_paise = lambda v: round(float(v or 0) * 100)  # noqa: E731
            out.append({"reference": str(s.get("cf_settlement_id") or s.get("settlement_id")), "gross": to_paise(s.get("payment_amount")),
                        "fees": to_paise(s.get("service_charge")), "feeTax": to_paise(s.get("service_tax")), "utr": s.get("settlement_utr") or s.get("utr"), "at": 0})
        cursor = j.get("cursor")
        if not cursor or not j.get("data"): return out
