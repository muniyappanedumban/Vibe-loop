"""Provider-agnostic SMTP sender for email OTPs. Off unless SMTP_HOST and SMTP_FROM are set (env only, never in the DB).

  SMTP_HOST, SMTP_PORT (default 587), SMTP_USER, SMTP_PASS, SMTP_FROM ("VibeLoop <no-reply@…>"),
  SMTP_TLS = starttls (default) | ssl | none (none only for a local test relay)
When configured it takes priority over the MSG91 email API for OTP emails; SMS still goes through MSG91.
"""
import os, smtplib, ssl
from email.message import EmailMessage


def enabled() -> bool: return bool(os.environ.get("SMTP_HOST") and os.environ.get("SMTP_FROM"))


def send_email_otp(*, to: str, name: str, code: str) -> dict:
    if not enabled(): return {"ok": False, "message": "SMTP not configured"}
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = os.environ["SMTP_FROM"], to, f"{code} is your VibeLoop code"
    m.set_content(f"Hi {name or 'there'},\n\nYour VibeLoop code is {code}. It expires in 5 minutes and works once.\n"
                  "If you didn't ask for it, ignore this email — never share the code with anyone.\n\n— VibeLoop")
    host, port, mode = os.environ["SMTP_HOST"], int(os.environ.get("SMTP_PORT", "587")), os.environ.get("SMTP_TLS", "starttls").lower()
    try:
        ctx = ssl.create_default_context()
        with (smtplib.SMTP_SSL(host, port, context=ctx, timeout=15) if mode == "ssl" else smtplib.SMTP(host, port, timeout=15)) as s:
            if mode == "starttls": s.starttls(context=ctx)
            if os.environ.get("SMTP_USER"): s.login(os.environ["SMTP_USER"], os.environ.get("SMTP_PASS", ""))
            s.send_message(m)
        return {"ok": True, "message": "sent"}
    except Exception as e:
        return {"ok": False, "message": type(e).__name__}
