"""What the alert rules didn't see: full disks, Redis, waiting work, SMS and email, certificates, a backup that didn't run; and who is told when no webhook is set.
alert_sink.py sends; this file measures. No outside service. Telling staff is a setting (Admin → Vitals → Alerts), OFF."""
import logging, os, shutil, socket, ssl, time
from urllib.parse import urlsplit
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session
from . import models as M
from .kvutil import kv_ms, kv_put

log = logging.getLogger("vibeloop.alerts")
HOUR = 3_600_000
CERT_EVERY = 6 * HOUR
CERT_DAYS = 14


def _tls() -> ssl.SSLContext:
    """Certificate check context: TLS 1.2 or newer only (CodeQL insecure-protocol)."""
    c = ssl.create_default_context(); c.minimum_version = ssl.TLSVersion.TLSv1_2; return c

def _a(key: str, firing: bool, severity: str, title: str, detail: str, runbook: str = "Admin → Vitals") -> dict:
    return {"key": key, "firing": bool(firing), "severity": severity, "title": title, "detail": detail[:500], "runbook": runbook}


def _disks(db: Session) -> dict:
    from .shop_opening import warn_at
    seen, full, say = set(), [], []; least = 100 - warn_at(db)["disk"]      # the admin's line (Before we go live), 90 % full at the start
    for what, d in (("photos and videos", os.environ.get("MEDIA_DIR") or "."), ("ID documents", os.environ.get("TRUST_BLOB_DIR")), ("backups", os.environ.get("BACKUP_DIR", "/backups")), ("temporary files", "/tmp")):
        try: u = shutil.disk_usage(d) if d else None
        except OSError: continue
        if not u or (u.total, u.free) in seen: continue      # the same disk under another name
        seen.add((u.total, u.free)); free = round(u.free * 100 / u.total) if u.total else 100; say.append(f"{what} {free} % free")
        if free < least: full.append(say[-1])
    return _a("disk_full", full, "high", "A disk is almost full", ", ".join(full or say))


def _memory(db: Session) -> dict:
    from .shop_opening import now_used, warn_at
    n, w = now_used()["memory"], warn_at(db)["memory"]; return _a("memory_full", bool(n is not None and w and n >= w), "high", "The memory is almost full", f"{n} % full, your line is {w} %" if n is not None and w else "No line set, or not known here")


def _redis(db: Session) -> dict:
    from .routes_vitals import _redis as probe
    r = probe(); return _a("redis_down", r["ok"] is False, "high", "Redis doesn't answer", r.get("error") or r.get("status") or f"{r.get('ms')} ms")


def _waiting(db: Session) -> dict:
    """Work that should be done within minutes: its oldest item, not its length, says whether it is stuck."""
    from .deadletter import DeadLetter as D
    from .studio_jobs import _others, _where
    now = M.now_ms(); late = []
    n = db.scalar(select(func.count()).select_from(D).where(D.status == "open", D.next_at < now - HOUR)) or 0
    if n: late.append(f"{n} failed pushes to try again")
    for label, cond in (("videos", (M.KV.ns == "render", M.KV.value["status"].as_string() == "queued")), ("studio jobs", (*_where("status", "queued"), _others()))):      # 3D work of staff waits for the night or its switch, and says so on its own card
        ats = [int((v or {}).get("at") or now) for v in db.scalars(select(M.KV.value).where(*cond).order_by(kv_ms("at")).limit(1000)) if (v or {}).get("reason") != "engine_waiting"]      # that one waits for a switch, not for a worker
        if ats and min(ats) < now - HOUR: late.append(f"{len(ats)}{'+' if len(ats) == 1000 else ''} {label}, the oldest for {(now - min(ats)) // HOUR} h")
    return _a("work_stuck", late, "medium", "Work is waiting for more than an hour", ", ".join(late) or "nothing is late")


def senders(db: Session) -> dict:
    """SMS and email as they really went today (connect.py counts every try). ok None: not set up, or too few to say."""
    from . import connect
    from .providers import smtp
    from .routes_integrations import get_config
    sms = bool((get_config(db, "msg91") or {}).get("enabled")); mail = bool(smtp.config(db)); out = {}
    for what, on, plug in (("sms", sms, "msg91"), ("email", mail or sms, "smtp" if mail else "msg91")):
        u = connect.usage(plug) if on else {"calls": 0, "failures": 0, "failureRate": 0.0}; few = u["calls"] < 10
        out[what] = {"ok": None if not on or few else u["failureRate"] <= 0.3, "status": "not set up" if not on else "too few today to say" if few else "", "plug": plug if on else None, "sent": u["calls"] - u["failures"], "failed": u["failures"]}
        if out[what]["ok"] is False: out[what]["error"] = f"{round(u['failureRate'] * 100)} % failed today"
    return out


def _senders(db: Session) -> dict:
    bad = [f"{k}: {v['error']}" for k, v in senders(db).items() if v["ok"] is False]
    return _a("codes_failing", bad, "high", "SMS or email isn't going out", ", ".join(bad) or "no unusual failures", "Admin → Plugs")


def hosts() -> list[str]:
    from .config import PUBLIC_API_URL
    from .host_aliases import pairs
    us = [urlsplit(u) for u in (PUBLIC_API_URL, os.environ.get("SITE_URL", ""), *(f"https://{new}" for _, new in pairs()))]
    return list(dict.fromkeys(f"{u.hostname}:{u.port or 443}" for u in us if u.scheme == "https" and u.hostname))


def _days_left(host: str) -> int:
    """Days until the certificate ends; 0 when it has ended or isn't valid for this name. OSError: nobody answered."""
    name, port = host.rsplit(":", 1)
    try:
        with socket.create_connection((name, int(port)), timeout=5) as s, _tls().wrap_socket(s, server_hostname=name) as t: end = t.getpeercert()["notAfter"]
    except ssl.SSLCertVerificationError: return 0
    return max(0, int((ssl.cert_time_to_seconds(end) - time.time()) // 86400))


def check_certs(db: Session) -> None:
    """Only the alert loop calls this, every 6 hours: a page or /metrics never waits for a connection."""
    row = db.get(M.KV, ("ops", "certs")); old = (row.value if row else None) or {}
    if old.get("at", 0) > M.now_ms() - CERT_EVERY or not hosts(): return
    db.commit()      # no database connection is held while a host is asked
    days = {}
    for h in hosts():
        try: days[h] = _days_left(h)
        except OSError: days[h] = None
    kv_put(db, "ops", "certs", {"at": M.now_ms(), "days": days}); db.commit()


def certs(db: Session) -> dict:
    row = db.get(M.KV, ("ops", "certs")); return ((row.value if row else None) or {}).get("days") or {}


def _certs(db: Session) -> dict:
    d = certs(db); soon = [h for h, n in d.items() if n is not None and n < CERT_DAYS]
    say = lambda h: f"{h} {'not reachable from here' if d[h] is None else f'{d[h]} days left'}"      # noqa: E731
    return _a("certificate", soon, "high", "A certificate ends soon", ", ".join(map(say, soon or d)) or "not checked yet")


def rules(db: Session) -> list[dict]:
    """One rule that fails says so, and the others still run."""
    out = []
    from .after_restore import alert as restored
    out += guard(db, "restored", lambda: [restored(db)])
    for f in (_disks, _memory, _redis, _waiting, _senders, _certs): out += guard(db, f.__name__.strip("_"), lambda f=f: [f(db)])
    return out


def guard(db: Session, name: str, f) -> list[dict]:
    try: return f()
    except Exception as e:
        db.rollback(); log.exception("alert rule %s failed", name)
        return [_a(f"check_{name}", True, "medium", f"The check “{name}” itself fails", type(e).__name__)]


# ---------- who is told
def may_see_names(db: Session, u: M.User) -> bool:
    from .perms import user_perms
    return u.role == "owner" or "security.read" in user_perms(db, u)

def shown(a: dict, names: bool) -> dict:
    """Some alerts name a staff member or a breach ("plain": the same without): only the owner and security staff read that."""
    return {k: v for k, v in {**a, "detail": a["detail"] if names or "plain" not in a else a["plain"]}.items() if k != "plain"}

def tell_staff(db: Session, s: dict, alerts: list[dict]) -> None:
    """Without a webhook too: a notice for the owner and whoever may see Vitals, and an email to the owner. Once a day for each alert while it lasts. reports_*: report_desk tells those."""
    if not (s.get("tellStaff") or s.get("emailOwner")): return
    from .alert_sink import SEV
    from .perms import STAFF_ROLES, user_perms
    row = db.get(M.KV, ("ops", "told")); told = {k: v for k, v in ((row.value if row else None) or {}).items() if v > M.now_ms() - 24 * HOUR}; now = M.now_ms()
    real = [a for a in alerts if a["firing"] and not a["key"].startswith("reports_") and SEV.get(a["severity"], 0) >= SEV.get(s["minSeverity"], 1)]
    app = [a for a in real if a["key"] not in told] if s.get("tellStaff") else []; post = [a for a in real if f"mail:{a['key']}" not in told] if s.get("emailOwner") else []
    if not app and not post: return
    staff = db.scalars(select(M.User).where(M.User.role.in_({"owner", *STAFF_ROLES}), M.User.suspended == False).order_by(M.User.id).limit(500)).all()      # noqa: E712
    for u in staff if app else ():
        if u.role == "owner" or "ops.read" in user_perms(db, u):
            for a in (shown(x, may_see_names(db, u)) for x in app): db.add(M.Notice(user_id=u.id, kind="system", title=a["title"], body=a["detail"] + ". Open the admin console, Vitals.", route="Notifications"))
    told.update({a["key"]: now for a in app}); to = [u.email for u in staff if u.role == "owner" and u.email]
    if app: kv_put(db, "ops", "told", told); db.commit()
    if post and to and mail(db, to, post): kv_put(db, "ops", "told", {**told, **{f"mail:{a['key']}": now for a in post}}); db.commit()      # not sent: tried again in the next round


def mail(db: Session, to: list[str], alerts: list[dict]) -> bool:
    from .providers import smtp
    if not (cfg := smtp.config(db)): return False
    cfg = dict(cfg); db.commit()      # nothing is held while the mail server is asked
    body = "\n\n".join(f"{a['title']}\n{a['detail']}" for a in alerts) + "\n\nOpen the admin console, Vitals."; ok = False
    for x in to[:5]:
        r = smtp.send_note(cfg, to=x, subject=f"LoopVib: {alerts[0]['title']}", body=body); ok |= bool(r["ok"])
        if not r["ok"]: log.error("alert email failed: %s", r["message"])
    return ok


# ---------- the database itself
_engine = None
def _alive() -> None:
    """Its own short connection: a full pool is not a database that is down, and a host that answers nothing is given up after 5 seconds."""
    global _engine
    from sqlalchemy import NullPool, create_engine
    from .db import engine
    if _engine is None: _engine = create_engine(engine.url, poolclass=NullPool, hide_parameters=True, connect_args={"connect_timeout": 5} if engine.dialect.name == "postgresql" else {})
    with _engine.connect() as c: c.execute(text("select 1"))


def database_loop(stop, every_sec: int = 60, post=None):
    """In every process and without the leader's lock, which lives in the database. The webhook is remembered from when it was last read."""
    from .alert_sink import sink
    from .db import SessionLocal
    last, fails, told = None, 0, False
    while not stop.wait(every_sec):
        try: _alive()
        except Exception as e:
            fails += 1
            if fails >= 3 and not told and last: told = _say("down", last, f"{type(e).__name__}, for about {fails} minutes", post)
            continue
        fails = 0
        if told: told = not _say("up", last, "it answers again", post)
        try:
            with SessionLocal() as db: last = sink(db)
        except Exception: pass      # the pool is full: what was read before still holds


def _say(what: str, s: dict, detail: str, post) -> bool:
    """Many processes notice the same thing and one says it (with Redis; without it there is one process). False: not said, try again."""
    from .alert_sink import send
    from .observability import _redis as r
    key = "vl:dbalert:"
    try: c = r(); free = c is None or bool(c.set(key + what, 1, nx=True, ex=86400))
    except Exception: c, free = None, True
    if not free: return True
    ok = bool(send(s, _a("database_down", what == "down", "high", "The database doesn't answer", detail, "RUNBOOK §3 Bad deploy / Outage"), post))
    try:
        if c is not None: c.delete(key + (("up" if what == "down" else "down") if ok else what))      # the next outage is news again
    except Exception: pass
    return ok
