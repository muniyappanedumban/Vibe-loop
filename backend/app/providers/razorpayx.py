"""RazorpayX Payouts (test mode with rzp_test_ keys). Contact → fund account → payout; idempotent per payout id."""
from ..resilience import http as httpx  # EM-21-032 circuit breaker per provider host
from .common import TIMEOUT, ProviderError, ProviderRefused, call_create, hmac_hex, same, err_text

BASE = "https://api.razorpay.com/v1"

def _post(cfg: dict, path: str, body: dict, headers: dict | None = None) -> dict:
    try: r = httpx.post(f"{BASE}{path}", json=body, auth=(cfg["keyId"], cfg["keySecret"]), headers=headers or {}, timeout=TIMEOUT)
    except httpx.HTTPError as e: raise ProviderError(f"RazorpayX unreachable ({type(e).__name__})")
    if r.status_code >= 300: raise ProviderError(f"RazorpayX refused {path} — {err_text(r)}")
    return r.json()

def send(cfg: dict, *, payout_id: str, amount: int, name: str, email: str | None, bank: dict | None, vpa: str | None, creator_id: str) -> dict:
    """amount in paise. bank = {account, ifsc}. Returns {ref, status} with status processing|paid|failed."""
    try: contact, fa = _prepare(cfg, name, email, bank, vpa, creator_id)   # nothing here moves money: any failure is a definite "not sent"
    except (ProviderError, ValueError, KeyError, TypeError) as e: raise ProviderRefused(str(e) if isinstance(e, ProviderError) else "RazorpayX sent an unreadable answer")
    p = call_create("RazorpayX", lambda: httpx.post(f"{BASE}/payouts", json={"account_number": cfg["accountNumber"], "fund_account_id": fa["id"], "amount": amount, "currency": "INR", "mode": "UPI" if vpa else "IMPS", "purpose": "payout", "queue_if_low_balance": True, "reference_id": payout_id[:40], "narration": "VibeLoop creator payout", "notes": {"payoutId": payout_id}},
                    auth=(cfg["keyId"], cfg["keySecret"]), headers={"X-Payout-Idempotency": payout_id}, timeout=TIMEOUT), "payout")
    return {"ref": p.get("id"), "status": status_of(p.get("status"))}

def _prepare(cfg, name, email, bank, vpa, creator_id):
    contact = _post(cfg, "/contacts", {"name": name[:50], "email": email, "type": "vendor", "reference_id": creator_id[:40]})
    if vpa: fa = _post(cfg, "/fund_accounts", {"contact_id": contact["id"], "account_type": "vpa", "vpa": {"address": vpa}})
    else: fa = _post(cfg, "/fund_accounts", {"contact_id": contact["id"], "account_type": "bank_account", "bank_account": {"name": name[:120], "ifsc": bank["ifsc"], "account_number": bank["account"]}})
    if not contact.get("id") or not fa.get("id"): raise ProviderError("RazorpayX answered without an id")
    return contact, fa

def status_of(s: str | None) -> str:
    return {"processed": "paid", "failed": "failed", "reversed": "failed", "rejected": "failed", "cancelled": "failed"}.get((s or "").lower(), "processing")

def verify_webhook(secret: str, body: bytes, signature: str | None) -> bool:
    return bool(secret) and same(hmac_hex(secret, body), signature)

def payout_event(event: dict) -> dict | None:
    """payout.processed / payout.failed / payout.reversed → {payoutId (ours), ref, status, reason}."""
    ev = event.get("event") or ""
    if not ev.startswith("payout."): return None
    ent = (((event.get("payload") or {}).get("payout") or {}).get("entity") or {})
    pid = (ent.get("notes") or {}).get("payoutId") or ent.get("reference_id")
    st = status_of(ent.get("status") or ev.split(".", 1)[1])
    if not pid or st == "processing": return None
    return {"payoutId": pid, "ref": ent.get("utr") or ent.get("id"), "status": st, "amount": ent.get("amount"), "reason": (ent.get("status_details") or {}).get("description") or ev}

def test(cfg: dict) -> dict:
    try: r = httpx.get(f"{BASE}/payouts", params={"account_number": cfg.get("accountNumber"), "count": 1}, auth=(cfg["keyId"], cfg["keySecret"]), timeout=TIMEOUT)
    except httpx.HTTPError as e: return {"ok": False, "message": f"RazorpayX unreachable ({type(e).__name__})"}
    return {"ok": r.status_code == 200, "message": "RazorpayX accepted the keys" if r.status_code == 200 else f"RazorpayX rejected the keys — {err_text(r)}"}
