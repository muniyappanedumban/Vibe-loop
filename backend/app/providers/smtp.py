"""Provider-agnostic SMTP sender for email OTPs. Controlled from Admin → Plugs ("smtp": host, port, username, password,
fromEmail, fromName, tls = starttls|ssl|none, enabled). Env SMTP_HOST/PORT/USER/PASS/FROM/TLS is a dev-only fallback used
only when there is no smtp plug at all. When enabled it carries OTP emails instead of the MSG91 email API; SMS stays on MSG91.
"""
import os, smtplib, ssl
from email.message import EmailMessage
from email.utils import formataddr


def config(db) -> dict | None:
    """The active SMTP config, or None (off)."""
    from ..routes_integrations import get_config
    cfg = get_config(db, "smtp")
    if cfg: return cfg if cfg.get("enabled") and cfg.get("host") and cfg.get("fromEmail") else None
    if os.environ.get("ENV") != "prod" and os.environ.get("SMTP_HOST") and os.environ.get("SMTP_FROM"):  # dev-only fallback, never in prod
        return {"enabled": True, "host": os.environ["SMTP_HOST"], "port": os.environ.get("SMTP_PORT", "587"), "username": os.environ.get("SMTP_USER", ""),
                "password": os.environ.get("SMTP_PASS", ""), "fromEmail": os.environ["SMTP_FROM"], "fromName": "", "tls": os.environ.get("SMTP_TLS", "starttls")}
    return None


def send_email_otp(cfg: dict, *, to: str, name: str, code: str) -> dict:
    m = EmailMessage()
    m["From"] = formataddr((cfg.get("fromName") or "VibeLoop", cfg["fromEmail"])) if "<" not in cfg["fromEmail"] else cfg["fromEmail"]
    m["To"], m["Subject"] = to, f"{code} is your VibeLoop code"
    m.set_content(f"Hi {name or 'there'},\n\nYour VibeLoop code is {code}. It expires in 5 minutes and works once.\n"
                  "If you didn't ask for it, ignore this email — never share the code with anyone.\n\n— VibeLoop")
    host, port, mode = cfg["host"], int(cfg.get("port") or 587), str(cfg.get("tls") or "starttls").lower()
    try:
        ctx = ssl.create_default_context()
        with (smtplib.SMTP_SSL(host, port, context=ctx, timeout=15) if mode == "ssl" else smtplib.SMTP(host, port, timeout=15)) as s:
            if mode == "starttls": s.starttls(context=ctx)
            if cfg.get("username"): s.login(cfg["username"], cfg.get("password") or "")
            s.send_message(m)
        return {"ok": True, "message": "sent"}
    except Exception as e:
        return {"ok": False, "message": type(e).__name__}
