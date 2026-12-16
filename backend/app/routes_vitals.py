"""Vitals: real system-health data for Admin → Vitals (replaces the demo service cards).

GET /admin/vitals (ops.read) → measured now, on the API process that answers:
  api      version, process uptime, realtime sockets on this process + users online across processes (Redis presence)
  db       round-trip ms, size, connections, Alembic revision
  redis    round-trip ms, memory, keys, or "not configured" / error
  media    disk total/used/free for MEDIA_DIR + storage backend (local | s3 bucket reachable)
  backups  newest pg_dump in /backups (staging mounts the backup volume read-only), age, count, or "not mounted"
  work     real backlogs by status: reports, appeals, privacy requests, incidents, spam flags, payouts
  push     last 24 h push sends by status (sent/failed/skipped) and the failure rate
  rtc      TURN configured? (no secrets)
Nothing here is sampled or invented. A probe that fails reports its error instead of a number.
"""
import os, time, shutil
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .perms import perm

router = APIRouter()
STARTED = time.time()
BACKUP_DIR = os.environ.get("BACKUP_DIR", "/backups")
BACKLOGS = {"reports": "Reports", "appeals": "Appeals", "privacy_requests": "Privacy requests", "incidents": "Incidents",
            "spam_flags": "Spam flags", "payouts": "Payouts"}


def _ms(t0: float) -> float: return round((time.perf_counter() - t0) * 1000, 1)


def _db(db: Session) -> dict:
    try:
        t0 = time.perf_counter(); db.execute(text("select 1")); rt = _ms(t0)
        row = db.execute(text("select pg_database_size(current_database()), (select count(*) from pg_stat_activity where datname = current_database())")).one()
        try: rev = db.execute(text("select version_num from alembic_version")).scalar()
        except Exception: db.rollback(); rev = None
        return {"ok": True, "ms": rt, "sizeBytes": int(row[0]), "connections": int(row[1]), "revision": rev}
    except Exception as e:
        db.rollback(); return {"ok": False, "error": type(e).__name__}


def _redis() -> dict:
    from .config import REDIS_URL
    if not REDIS_URL: return {"ok": None, "status": "not configured (single-process cache)"}
    try:
        import redis
        r = redis.Redis.from_url(REDIS_URL, socket_timeout=0.5, socket_connect_timeout=0.5)
        t0 = time.perf_counter(); r.ping(); rt = _ms(t0); info = r.info("memory")
        return {"ok": True, "ms": rt, "memoryBytes": int(info.get("used_memory", 0)), "keys": int(r.dbsize())}
    except Exception as e:
        return {"ok": False, "error": type(e).__name__}


def _realtime() -> dict:
    from .config import REDIS_URL
    from .realtime import hub, PRESENCE_KEY, PRESENCE_TTL
    with hub.lock: here = sum(len(s) for s in hub.conns.values()); users_here = len(hub.conns)
    online = None
    if REDIS_URL:
        try:
            r = hub._redis(); cut = time.time() - PRESENCE_TTL; n = 0
            for k in r.scan_iter(match=PRESENCE_KEY + "*", count=500):
                if any(float(v) > cut for v in r.hvals(k)): n += 1
            online = n
        except Exception: online = None
    return {"socketsThisProcess": here, "usersThisProcess": users_here, "usersOnline": online if online is not None else users_here,
            "scope": "all processes (Redis presence)" if online is not None else "this process only"}


def _disk() -> dict:
    from . import storage
    d = os.environ.get("MEDIA_DIR") or "."
    try:
        u = shutil.disk_usage(d); out = {"ok": True, "path": d, "totalBytes": u.total, "usedBytes": u.used, "freeBytes": u.free}
    except OSError as e:
        out = {"ok": False, "path": d, "error": type(e).__name__}
    st = dict(storage.status())   # s3 mode: is the bucket answering, is the background upload keeping up
    good, why = storage.healthy(st); st["healthy"], st["detail"] = good, why
    out["storage"] = st
    if not good: out["ok"] = False
    return out


def _drill(db: Session | None) -> dict | None:
    """The last restore drill, as scripts/ops/restore-test.sh noted it in kv ops/drill (NOTE_DB set). None: no drill has reported."""
    row = db.get(M.KV, ("ops", "drill")) if db else None; v = (row.value if row else None) or {}
    if not v.get("at"): return None
    age = round((time.time() - v["at"]) / 86400, 1)
    return {"ok": bool(v.get("ok")), "at": v["at"], "ageDays": age, "stale": age > 35, "dump": v.get("dump"), "users": v.get("users"), "schema": v.get("schema"), "tables": v.get("tables"), "rows": v.get("rows"), "seconds": v.get("seconds"), "error": v.get("error")}


def _backups(db: Session | None = None) -> dict:
    out = _backups_only(db); d = _drill(db)
    out["drill"] = d
    if d is not None and (not d["ok"] or d["stale"]) and out.get("ok"): out["ok"] = False; out["status"] = "the last restore drill failed" if not d["ok"] else "no restore drill for over 35 days"
    if db:
        from .second_copy import state
        out["second"] = s = state(db)      # OFF: says nothing
        if s["problem"] and out.get("ok"): out["ok"] = False; out["status"] = s["problem"]
    return out


def _backups_only(db: Session | None = None) -> dict:
    if not os.path.isdir(BACKUP_DIR):      # production: the backup container writes to S3 and then notes it in kv ops/backup (deploy/production/backup-s3.sh)
        from .config import ENV
        row = db.get(M.KV, ("ops", "backup")) if db else None; v = (row.value if row else None) or {}
        if not v.get("at"): return {"ok": False if db and ENV == "prod" else None, "status": "no backup has reported yet"}
        age = round((time.time() - v["at"]) / 3600, 1); return {"ok": age < 26, "newest": v.get("name"), "ageHours": age, "sizeBytes": v.get("bytes")}
    try:
        files = sorted((f for f in os.scandir(BACKUP_DIR) if f.name.endswith(".dump") and f.is_file()), key=lambda f: f.stat().st_mtime)
        if not files: return {"ok": False, "status": "no backups yet", "count": 0}
        last = files[-1]; age_h = round((time.time() - last.stat().st_mtime) / 3600, 1)
        return {"ok": age_h < 26, "newest": last.name, "ageHours": age_h, "sizeBytes": last.stat().st_size, "count": len(files)}
    except OSError as e:
        return {"ok": False, "error": type(e).__name__}


def _backlogs(db: Session) -> list[dict]:
    out = []
    for t, label in BACKLOGS.items():
        try:
            rows = db.execute(text(f"select status, count(*) from {t} group by status")).all()   # table names are constants above
            out.append({"key": t, "label": label, "byStatus": {str(s): int(n) for s, n in rows}})
        except Exception:
            db.rollback(); out.append({"key": t, "label": label, "byStatus": None})
    return out


def _push(db: Session) -> dict:
    since = M.now_ms() - 86_400_000
    try:
        rows = dict(db.execute(text("select status, count(*) from push_sends where at >= :s group by status"), {"s": since}).all())
    except Exception:
        db.rollback(); return {"ok": None}
    total = sum(rows.values()); failed = int(rows.get("failed", 0))
    rows["sent"] = rows.get("sent", 0) + rows.get("delivered", 0)      # after the total: each push counts once there (push.WENT_OUT)
    return {"ok": True, "last24h": {k: int(v) for k, v in rows.items()}, "total": total, "failureRate": round(failed / total, 4) if total else 0.0}


def _rtc(db: Session) -> dict:
    try:
        from .routes_integrations import get_config
        cfg = get_config(db, "turn")
    except Exception: cfg = None
    return {"turnConfigured": bool(cfg), "note": "configured ≠ reachable: the TURN UDP/TCP ports must also be open in the cloud firewall"}


@router.get("/admin/vitals/backups")
def backup_status(staff: M.User = Depends(perm("ops.read")), db: Session = Depends(get_db)):
    """#53: last backup (time, size) and last restore drill, for the admin Backups card."""
    return _backups(db)


@router.get("/admin/vitals")
def vitals(staff: M.User = Depends(perm("ops.read")), db: Session = Depends(get_db)):
    from .config import ENV
    from . import watch as _w
    t0 = time.perf_counter()
    out = {"at": M.now_ms(), "env": ENV, "api": {"ok": True, "version": os.environ.get("APP_VERSION", "1.0.0"), "uptimeSec": int(time.time() - STARTED),
                                                    "pid": os.getpid()},
           "db": _db(db), "redis": _redis(), "realtime": _realtime(), "media": _disk(), "backups": _backups(db),
           "work": _backlogs(db), "push": _push(db), "rtc": _rtc(db), **_w.senders(db), "certs": _w.certs(db)}
    out["probeMs"] = _ms(t0)
    return out
