"""MSG91: login/sign-up codes by email (v5 Email API) and by SMS (v5 SendOTP).

We always generate and hash the code ourselves (routes_identity / auth_otp) and pass it to MSG91 only to deliver it, so
verification never depends on MSG91. Config (Admin → Plugs → MSG91): authKey (shared), emailTemplateId + emailSender,
smsTemplateId (DLT-approved template with ##OTP##). Older configs stored templateId/sender for email — read as fallbacks.
Never log the code, the full phone number or the full email."""
from ..resilience import http as httpx  # EM-21-032 circuit breaker per provider host
from .common import TIMEOUT, err_text

BASE = "https://control.msg91.com/api/v5"

def email_template(cfg: dict) -> str: return cfg.get("emailTemplateId") or cfg.get("templateId") or ""
def email_sender(cfg: dict) -> str: return cfg.get("emailSender") or cfg.get("sender") or ""
def sms_template(cfg: dict) -> str: return cfg.get("smsTemplateId") or ""
def fully_configured(cfg: dict | None) -> bool:
    """Both channels ready: auth key + email template + SMS template (the admin's 'configured' badge)."""
    return bool(cfg and cfg.get("authKey") and email_template(cfg) and email_sender(cfg) and sms_template(cfg))

def send_email_otp(cfg: dict, *, to: str, name: str, code: str) -> dict:
    if (to or "").lower().endswith(".invalid"): return {"ok": False, "message": "no address"}      # an account made by its number alone (auth_otp.NOMAIL); .invalid is never a real domain
    sender, tpl = email_sender(cfg), email_template(cfg)
    if not (cfg.get("authKey") and sender and tpl): return {"ok": False, "message": "MSG91 email template or sender is not set"}
    body = {"recipients": [{"to": [{"email": to, "name": name or to}], "variables": {"otp": code, "name": name or ""}}],
            "from": {"email": sender, "name": cfg.get("emailFromName") or "LoopVib"}, "domain": sender.split("@")[-1] if "@" in sender else "", "template_id": tpl}
    try: r = httpx.post(f"{BASE}/email/send", json=body, headers={"authkey": cfg["authKey"], "accept": "application/json"}, timeout=TIMEOUT)
    except httpx.HTTPError as e: return {"ok": False, "message": f"MSG91 unreachable ({type(e).__name__})"}
    return {"ok": r.status_code < 300, "message": "sent" if r.status_code < 300 else f"MSG91 refused — {err_text(r)}"}

def send_sms_otp(cfg: dict, *, phone: str, code: str) -> dict:
    """SendOTP v5 with our own code (otp param): POST /api/v5/otp?template_id=…&mobile=91XXXXXXXXXX&otp=…
    `phone` is E.164 (+91XXXXXXXXXX); MSG91 wants it without the plus."""
    tpl = sms_template(cfg)
    if not (cfg.get("authKey") and tpl): return {"ok": False, "message": "MSG91 SMS template is not set"}
    params = {"template_id": tpl, "mobile": phone.lstrip("+"), "otp": code, "otp_length": str(len(code))}
    try: r = httpx.post(f"{BASE}/otp", params=params, headers={"authkey": cfg["authKey"], "accept": "application/json", "content-type": "application/json"}, json={}, timeout=TIMEOUT)
    except httpx.HTTPError as e: return {"ok": False, "message": f"MSG91 unreachable ({type(e).__name__})"}
    ok, rid = r.status_code < 300, ""
    try: j = r.json(); ok = ok and (j.get("type") != "error"); rid = str(j.get("request_id") or (j.get("message") if ok else "") or "")[:80]
    except Exception: pass
    return {"ok": ok, "message": "sent" if ok else f"MSG91 refused — {err_text(r)}", "requestId": rid}      # requestId: MSG91's id, matched by its delivery report (sms_track)

def test(cfg: dict) -> dict:
    """Lightweight authenticated read: list email domains."""
    try: r = httpx.get(f"{BASE}/email/domains", headers={"authkey": cfg["authKey"], "accept": "application/json"}, timeout=TIMEOUT)
    except httpx.HTTPError as e: return {"ok": False, "message": f"MSG91 unreachable ({type(e).__name__})"}
    if r.status_code == 200:
        missing = [n for n, ok in (("email template", email_template(cfg)), ("email sender", email_sender(cfg)), ("SMS template", sms_template(cfg))) if not ok]
        return {"ok": True, "message": "MSG91 accepted the auth key" + (f" — still missing: {', '.join(missing)}" if missing else "")}
    return {"ok": False, "message": f"MSG91 rejected the auth key — {err_text(r)}"}
