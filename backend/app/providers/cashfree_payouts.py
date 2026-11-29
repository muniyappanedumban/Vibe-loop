"""Cashfree Payouts v2 (sandbox in test mode). Our payout id is the transfer_id, which Cashfree treats as idempotent."""
from ..resilience import http as httpx  # EM-21-032 circuit breaker per provider host
from .common import TIMEOUT, ProviderError, hmac_b64, same, err_text

API_VERSION = "2024-01-01"
def base(cfg: dict) -> str: return "https://api.cashfree.com/payout" if cfg.get("mode") == "live" else "https://sandbox.cashfree.com/payout"
def headers(cfg: dict) -> dict: return {"x-client-id": cfg["clientId"], "x-client-secret": cfg["clientSecret"], "x-api-version": API_VERSION}

def status_of(s: str | None) -> str:
    return {"SUCCESS": "paid", "COMPLETED": "paid", "FAILED": "failed", "REVERSED": "failed", "REJECTED": "failed"}.get((s or "").upper(), "processing")

def send(cfg: dict, *, payout_id: str, amount: int, name: str, email: str | None, bank: dict | None, vpa: str | None, creator_id: str) -> dict:
    instr = {"vpa": vpa} if vpa else {"bank_account_number": bank["account"], "bank_ifsc": bank["ifsc"]}
    body = {"transfer_id": payout_id, "transfer_amount": round(amount / 100, 2), "transfer_mode": "upi" if vpa else "banktransfer",
            "beneficiary_details": {"beneficiary_id": creator_id[:50], "beneficiary_name": name[:100], "beneficiary_instrument_details": instr,
                                    **({"beneficiary_contact_details": {"beneficiary_email": email}} if email else {})},
            "transfer_remarks": "VibeLoop creator payout"}
    try: r = httpx.post(f"{base(cfg)}/transfers", json=body, headers=headers(cfg), timeout=TIMEOUT)
    except httpx.HTTPError as e: raise ProviderError(f"Cashfree Payouts unreachable ({type(e).__name__})")
    if r.status_code >= 300: raise ProviderError(f"Cashfree Payouts refused the transfer — {err_text(r)}")
    j = r.json(); return {"ref": j.get("cf_transfer_id") or payout_id, "status": status_of(j.get("status"))}

def verify_webhook(secret: str, timestamp: str | None, body: bytes, signature: str | None) -> bool:
    if not secret or not timestamp: return False
    return same(hmac_b64(secret, timestamp.encode() + body), signature)

def payout_event(event: dict) -> dict | None:
    d = event.get("data") or {}
    t = (d.get("transfer") or d) if isinstance(d, dict) else {}
    pid = t.get("transfer_id"); st = status_of(t.get("status") or (event.get("type") or "").replace("TRANSFER_", ""))
    if not pid or st == "processing": return None
    return {"payoutId": pid, "ref": t.get("cf_transfer_id") or t.get("utr"), "status": st, "reason": t.get("status_description") or event.get("type") or ""}

def test(cfg: dict) -> dict:
    try: r = httpx.get(f"{base(cfg)}/transfers", params={"transfer_id": "vl_connection_check"}, headers=headers(cfg), timeout=TIMEOUT)
    except httpx.HTTPError as e: return {"ok": False, "message": f"Cashfree Payouts unreachable ({type(e).__name__})"}
    ok = r.status_code in (200, 404)
    return {"ok": ok, "message": "Cashfree Payouts accepted the keys" if ok else f"Cashfree Payouts rejected the keys — {err_text(r)}"}
