"""Provider-agnostic SMTP sender for email OTPs. Controlled from Admin → Plugs ("smtp": host, port, username, password,
fromEmail, fromName, tls, enabled). Env SMTP_HOST/PORT/USER/PASS/FROM/TLS is a dev-only fallback used only when there is
no smtp plug at all. When enabled it carries OTP emails instead of the MSG91 email API; SMS stays on MSG91.
TLS: the plug stores `tls` as a switch (true = STARTTLS, false = no TLS); the env fallback uses starttls | ssl | none.
Port 465 is always implicit TLS (SMTPS), whatever the switch says. STARTTLS is never skipped silently: if the server
doesn't offer it, the send fails rather than going out (with the password) in clear text.
"""
import os, smtplib, ssl
from contextlib import contextmanager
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


def tls_mode(cfg: dict) -> str:
    """"ssl" (implicit TLS), "starttls" or "none" for this config."""
    tls = cfg.get("tls", True)
    if isinstance(tls, str):
        t = tls.strip().lower()
        mode = t if t in ("starttls", "ssl", "none") else "none" if t in ("0", "false", "no", "off") else "starttls"
    else:
        mode = "starttls" if tls else "none"
    return "ssl" if int(cfg.get("port") or 587) == 465 else mode


@contextmanager
def connect(cfg: dict, timeout: float = 15):
    """The one way to open an SMTP session for a config — used by the OTP sender and by Admin → Plugs → SMTP → Test, so the
    test checks exactly what a real send does. Implicit TLS on 465, STARTTLS when tls is on, then login if a username is set."""
    host, port, mode = cfg["host"], int(cfg.get("port") or 587), tls_mode(cfg)
    from ..safe_links import outbound_problem
    if (why := outbound_problem(host)): raise ConnectionRefusedError(f"SMTP host refused: {why}")      # L1524: every send, not only the admin test (a mail service outside, never a port inside our network)
    ctx = ssl.create_default_context()
    from ..db_held import slow; slow("the mail server")
    with (smtplib.SMTP_SSL(host, port, context=ctx, timeout=timeout) if mode == "ssl" else smtplib.SMTP(host, port, timeout=timeout)) as s:
        if mode == "starttls": s.starttls(context=ctx)
        if cfg.get("username"): s.login(cfg["username"], cfg.get("password") or "")
        yield s


def _count(ok: bool) -> None:
    from ..integration_health import count
    count("smtp", ok)


def send_note(cfg: dict, *, to: str, subject: str, body: str, pdf: tuple[str, bytes] | None = None) -> dict:
    """A plain notice in fixed words: no link, no code."""
    if (to or "").lower().endswith(".invalid"): return {"ok": False, "message": "no address"}      # an account made by its number alone (auth_otp.NOMAIL): nothing is mailed
    m = EmailMessage()
    m["From"] = formataddr((cfg.get("fromName") or "LoopVib", cfg["fromEmail"])) if "<" not in cfg["fromEmail"] else cfg["fromEmail"]
    m["To"], m["Subject"] = to, subject
    m.set_content(body)
    if pdf: m.add_attachment(pdf[1], maintype="application", subtype="pdf", filename=pdf[0])
    try:
        with connect(cfg) as s: s.send_message(m)
        _count(True); return {"ok": True, "message": "sent"}
    except Exception as e:
        if not isinstance(e, smtplib.SMTPRecipientsRefused): _count(False)      # a wrong address of one person says nothing about the service
        return {"ok": False, "message": type(e).__name__}


KINDS = {"campus": "Somebody asks to join their college community on LoopVib (Campus Buzz) with this address. If that isn't you, do nothing and give this code to nobody.\n\n", "own_email": "Somebody signed in with a phone asks to add this address to their LoopVib account. If that isn't you, do nothing and give this code to nobody.\n\n"}

def send_email_otp(cfg: dict, *, to: str, name: str, code: str, kind: str = "") -> dict:
    if (to or "").lower().endswith(".invalid"): return {"ok": False, "message": "no address"}      # an account made by its number alone (auth_otp.NOMAIL): nothing is mailed
    m = EmailMessage()
    m["From"] = formataddr((cfg.get("fromName") or "LoopVib", cfg["fromEmail"])) if "<" not in cfg["fromEmail"] else cfg["fromEmail"]
    m["To"], m["Subject"] = to, f"{code} is your LoopVib code"
    m.set_content(f"Hi {name or 'there'},\n\n{KINDS.get(kind, '')}Your LoopVib code is {code}. It expires in 5 minutes and works once.\n"
                  "If you didn't ask for it, ignore this email — never share the code with anyone.\n\n— LoopVib")
    try:
        with connect(cfg) as s: s.send_message(m)
        _count(True); return {"ok": True, "message": "sent"}
    except Exception as e:
        if not isinstance(e, smtplib.SMTPRecipientsRefused): _count(False)      # a wrong address of one person says nothing about the service
        return {"ok": False, "message": type(e).__name__}
