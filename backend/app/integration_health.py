"""AUDIT20 A3-31/A3-32 (owner "do it all", 20 Dec): provider health and key-age reminders on the admin keys page.
features.integrationHealth, OFF. Dates and yes/no only: never a key, never part of one, never an error body with a key in it.

  GET /admin/integrations/health   staff with "config" -> per provider: configured, keySetAt, keyAgeDays, rotateDue,
                                   lastOk / lastFail (time), failsInRow, alert (failsInRow >= admin setting)
  note(db, name, ok)               call after any outside call to a provider (the keys page "Test connection" does)
  PUT  /admin/integrations/health/retry   (27 Dec) how often an outside call is tried again, when a service is left alone, and for how long
Real calls (27 Dec, section 57): every call through resilience.http is counted in memory and written once a minute by flush_loop, only while the
switch is ON; a refused key (401, 403) counts as a failure. Messages the services send us: when the last one came, from webhook_events.

Settings (admin limits): integrationRotateDays 90, integrationAlertAfter 3. KV "intghealth" "<name>" {lastOk, lastFail, failsInRow}."""
import logging, threading
from urllib.parse import urlsplit
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from . import models as M, resilience as X
from .perms import perm

BASE["features"].setdefault("integrationHealth", False); META["integrationHealth"] = ("admin", "vibeloop3", "normal", [])
router = APIRouter(tags=["integrations"])
NS, DAY = "intghealth", 86_400_000
DEFAULTS = {"rotateDays": 90, "alertAfter": 3}
log = logging.getLogger("vibeloop.outside")
HOSTS = {"api.razorpay.com": "razorpay", "api.cashfree.com": "cashfree", "sandbox.cashfree.com": "cashfree", "control.msg91.com": "msg91", "exp.host": "expo", "api.phonepe.com": "phonepe", "api-preprod.phonepe.com": "phonepe",
         "info.payu.in": "payu", "secure.payu.in": "payu", "test.payu.in": "payu", "secure.paytmpayments.com": "paytm", "securestage.paytmpayments.com": "paytm", "securegw-stage.paytmpayments.in": "paytm", "securegw.paytmpayments.in": "paytm"}
COUNTED = {*HOSTS.values(), "razorpayx", "cashfreePayouts", "smtp"}      # the others are only known from "Test connection"
RETRY = {"tries": (2, 0, 5), "fails": (5, 2, 50), "restSec": (30, 5, 600)}      # name: (as built, least, most)
_seen: dict[str, dict] = {}; _lock = threading.Lock()


def name_of(url: str) -> str | None:
    """The key's name on the keys page. Money sent out goes to the same address as money taken in; the path tells them apart."""
    x = urlsplit(url); n = HOSTS.get(x.netloc.lower())
    if n == "razorpay" and x.path.startswith(("/v1/payouts", "/v1/contacts", "/v1/fund_accounts")): return "razorpayx"
    return "cashfreePayouts" if n == "cashfree" and x.path.startswith("/payout") else n


def answered(url: str, ok: bool) -> None:
    n = name_of(url)
    if n: count(n, ok)


def count(name: str, ok: bool) -> None:
    with _lock:
        s = _seen.setdefault(name, {"ok": 0, "bad": 0, "lastOk": None, "lastFail": None, "run": 0}); now = M.now_ms()
        if ok: s["ok"] += 1; s["lastOk"] = now; s["run"] = 0
        else: s["bad"] += 1; s["lastFail"] = now; s["run"] += 1


def flush(db: Session) -> int:
    """This process's counts since the last time. While the switch is OFF they are dropped. Also takes over the retry numbers the admin saved."""
    from .activity import today
    from .kvutil import kv_lock
    from .realtime import feature
    use(retry_of(db))
    with _lock: got = dict(_seen); _seen.clear()
    if not got or feature(db, None, "integrationHealth") is not True: db.commit(); return 0
    for name in sorted(got):
        s = got[name]; r = kv_lock(db, NS, name, {}); v = dict(r.value) if isinstance(r.value, dict) else {}; day = today()
        if v.get("day") != day: v = {**v, "day": day, "okToday": 0, "badToday": 0}
        v.update(okToday=v.get("okToday", 0) + s["ok"], badToday=v.get("badToday", 0) + s["bad"], failsInRow=s["run"] + (0 if s["ok"] else int(v.get("failsInRow") or 0)))
        for k in ("lastOk", "lastFail"):
            if s[k]: v[k] = max(s[k], v.get(k) or 0)
        r.value = v; db.flush()
    db.commit(); return len(got)


def flush_loop(stop: threading.Event, every_sec: float = 60):
    from .db import SessionLocal
    while True:
        end = stop.wait(every_sec); db = SessionLocal()
        try: flush(db)
        except Exception: log.exception("outside calls weren't counted"); db.rollback()
        finally: db.close()
        if end: return


def retry_of(db: Session) -> dict:
    r = db.get(M.KV, ("outside", "retry")); v = r.value if r and isinstance(r.value, dict) else {}
    return {k: v[k] if type(v.get(k)) is int and lo <= v[k] <= hi else d for k, (d, lo, hi) in RETRY.items()}


def use(v: dict) -> None: X.RETRIES, X.FAILS, X.COOL = v["tries"], v["fails"], float(v["restSec"])


X.ON_ANSWER.append(answered)


def _cfg(db: Session, u: M.User) -> dict:
    from . import config_resolver as R
    lim = R.resolve(db, u).get("limits") or {}
    out = dict(DEFAULTS)
    for k, lk in (("rotateDays", "integrationRotateDays"), ("alertAfter", "integrationAlertAfter")):
        v = lim.get(lk)
        if isinstance(v, (int, float)) and 1 <= v <= 3650: out[k] = int(v)
    return out


def note(db: Session, name: str, ok: bool) -> None:
    """Remember one outside call's result (times and a count only). The caller commits."""
    from .kvutil import kv_lock
    r = kv_lock(db, NS, name, {}); v = dict(r.value) if isinstance(r.value, dict) else {}
    now = M.now_ms()
    v = {**v, "lastOk": now, "failsInRow": 0} if ok else {**v, "lastFail": now, "failsInRow": int(v.get("failsInRow") or 0) + 1}
    r.value = v; db.flush()


@router.get("/admin/integrations/health")
def health(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, a, "integrationHealth"): raise HTTPException(404, "Not found")
    from .routes_integrations import SPEC
    from .activity import today
    c, now, out = _cfg(db, a), M.now_ms(), []
    came = dict(db.execute(select(M.WebhookEvent.provider, func.max(M.WebhookEvent.at)).where(M.WebhookEvent.at >= now - 90 * DAY).group_by(M.WebhookEvent.provider)).all())
    n24 = dict(db.execute(select(M.WebhookEvent.provider, func.count()).where(M.WebhookEvent.at >= now - DAY).group_by(M.WebhookEvent.provider)).all())
    for name in SPEC:
        raw = db.get(M.KV, ("integrations", name)); raw = raw.value if raw and isinstance(raw.value, dict) else {}
        h = db.get(M.KV, (NS, name)); h = h.value if h and isinstance(h.value, dict) else {}
        set_at = raw.get("updatedAt") if isinstance(raw.get("updatedAt"), int) else None
        age = (now - set_at) // DAY if set_at else None
        fails = int(h.get("failsInRow") or 0)
        same = h.get("day") == today()
        out.append({"okToday": h.get("okToday", 0) if same else 0, "badToday": h.get("badToday", 0) if same else 0, "hooks": "webhookSecret" in SPEC[name][1], "lastHook": came.get(name), "hooks24h": n24.get(name, 0),
                    "counted": name in COUNTED, "name": name, "configured": bool(set_at), "keySetAt": set_at, "keyAgeDays": age,
                    "rotateDue": age is not None and age >= c["rotateDays"], "lastOk": h.get("lastOk"), "lastFail": h.get("lastFail"),
                    "failsInRow": fails, "alert": fails >= c["alertAfter"]})
    return {"settings": c, "retry": retry_of(db), "limits": {k: [lo, hi] for k, (_d, lo, hi) in RETRY.items()}, "items": out}


class RetryIn(BaseModel):
    tries: int = Field(ge=0, le=5); fails: int = Field(ge=2, le=50); restSec: int = Field(ge=5, le=600); reason: str = Field(min_length=3, max_length=200)


@router.put("/admin/integrations/health/retry")
def put_retry(b: RetryIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    """Every server process takes the numbers over within a minute. A call that could charge or send twice is never repeated, whatever stands here."""
    from .realtime import feature
    from .security import audit
    if not feature(db, a, "integrationHealth"): raise HTTPException(404, "Not found")
    was = retry_of(db); v = {k: getattr(b, k) for k in RETRY}; db.merge(M.KV(ns="outside", key="retry", value=v)); use(v)
    audit(db, a.handle, "integrations.retry", f"{was} to {v} · {b.reason.strip()}"); db.commit(); return v
