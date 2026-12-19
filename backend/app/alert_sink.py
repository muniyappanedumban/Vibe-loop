"""ENT-09 alerting out + Prometheus metrics.
  GET /metrics        Prometheus text format. Auth: `Authorization: Bearer $METRICS_TOKEN` (for the scraper) or a staff
                      session with ops.read. 401 otherwise. Exposes request/5xx/4xx counts and p95 for the last hour, alert
                      states, and background-job heartbeat ages.
  GET/PUT /admin/ops/alert-sink   {enabled, webhookUrl (https), minSeverity: low|medium|high} — ops perm, audited.
  alert loop (every 60 s, leader): evaluates the same rules as /admin/observability (+ stale background jobs) and POSTs
  {status: firing|resolved, key, severity, title, detail, runbook, at, env} to the webhook when a rule changes state.
  Works with Slack/Teams/Discord-compatible incoming webhooks or any HTTP receiver (e.g. Alertmanager webhook, PagerDuty
  Events via a relay). State is kept in KV ops/alertstate so a restart doesn't re-send."""
import os, time
from fastapi import APIRouter, Depends, HTTPException, Header, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session
from .db import get_db, SessionLocal
from . import models as M
from .security import audit
from .perms import perm

router = APIRouter()
OPS = perm("ops")
SEV = {"low": 0, "medium": 1, "high": 2}


def sink(db: Session) -> dict:
    r = db.get(M.KV, ("ops", "alertsink")); return {"enabled": False, "webhookUrl": "", "minSeverity": "medium", "tellStaff": False, "emailOwner": False, **((r.value if r else None) or {})}

def current_alerts(db: Session) -> list[dict]:
    from . import observability as O, routes_vitals as V
    from .watch import guard, rules
    rows = O._series(60); vit = {}; out = []
    for k, f in (("push", lambda: V._push(db)), ("backups", lambda: V._backups(db)), ("media", V._disk)):      # one that fails says so; the others still count
        def take(k=k, f=f): vit[k] = f(); return []
        out += guard(db, k, take)
    blind = {{"push": "push_failures", "backups": "backup_age", "media": "media_storage"}[k] for k in ("push", "backups", "media") if k not in vit}      # not measured is not "fine"
    out += [a for a in O.alerts(rows, vit) if a["key"] not in blind] + rules(db)
    return out + guard(db, "breaches and jobs", lambda: _more(db))

def _more(db: Session) -> list[dict]:
    from . import jobs
    out = []
    from . import breaches
    late = breaches.board_overdue(db)
    out.append({"key": "breach_board_notice", "firing": bool(late), "severity": "high", "title": "Data breach: Board notice due",
                "detail": ", ".join(late) or "none", "plain": f"{len(late)} due", "runbook": "INCIDENT_RESPONSE §personal-data breach"})
    stale = [n for n, b in jobs.beats().items() if b["stale"]]
    out.append({"key": "jobs_stale", "firing": bool(stale), "severity": "high", "title": "Background job stopped",
                "detail": ", ".join(stale) or "all loops healthy", "runbook": "RELIABILITY_AND_DISASTER_RECOVERY §jobs"})
    bad = [n for n, b in jobs.beats().items() if b.get("fails", 0) > 1]   # twice in a row; a single error is in the error list
    out.append({"key": "jobs_failing", "firing": bool(bad), "severity": "high", "title": "Background job failing",
                "detail": ", ".join(bad) or "no errors in the last runs", "runbook": "RELIABILITY_AND_DISASTER_RECOVERY §jobs"})
    out.append(_ledger_alert(db))
    from .report_desk import waiting; out += waiting(db)
    from .trust import over_view_limit
    many = over_view_limit(db)
    out.append({"key": "trust_id_views", "firing": bool(many), "severity": "high", "title": "Many ID documents opened by one staff member",
                "detail": ", ".join(many) or "none", "plain": f"{len(many)} staff", "runbook": "INCIDENT_RESPONSE §personal-data breach"})
    return out

_LEDGER = {"at": 0.0, "alert": None}
LEDGER_EVERY_S = 600   # the books are checked every 10 min, not every minute (one GROUP BY over journal lines)

from contextlib import contextmanager
@contextmanager
def _snapshot():
    """Its own read-only session, one snapshot for all the check's statements (vibeloop5 M1: under READ COMMITTED a payment committing between
    the journal sum and the sub-ledger sum looked like a mismatch), and a time limit so a big journal can't stall the alert loop. The loop's
    own session is never touched, so nothing of it is rolled back."""
    s = SessionLocal()
    try:
        if s.get_bind().dialect.name == "postgresql":
            s.connection(execution_options={"isolation_level": "REPEATABLE READ"})
            from sqlalchemy import text
            s.execute(text("SET TRANSACTION READ ONLY")); s.execute(text("SET LOCAL statement_timeout = '20s'"))
        yield s
    finally: s.rollback(); s.close()

def _ledger_alert(db: Session) -> dict:
    """ONE LIST 1488: an alert the moment the books don't balance (an entry whose lines don't sum to 0, or the journal and the
    creator sub-ledger disagree). The same checks as the reconcile run, without waiting for somebody to press it."""
    now = time.time()
    if _LEDGER["alert"] is None or now - _LEDGER["at"] >= LEDGER_EVERY_S:
        from . import journal
        try:
            with _snapshot() as s: bad = [i for i in journal.integrity_issues(s) if i.get("severity") == "error"]
            detail = "; ".join(i["detail"] for i in bad[:5]) or "balanced"
        except Exception as e: bad = [1]; detail = f"the check itself failed ({type(e).__name__})"
        _LEDGER.update(at=now, alert={"key": "ledger_unbalanced", "firing": bool(bad), "severity": "high", "title": "Books out of balance",
                                      "detail": detail[:500], "runbook": "MONEY §reconcile (Admin → Money → Reconcile)"})
    return _LEDGER["alert"]

def evaluate_and_send(db: Session, post=None) -> list[dict]:
    """Send state changes to the webhook. Returns what was sent."""
    s = sink(db)
    st_row = db.get(M.KV, ("ops", "alertstate")); state = dict((st_row.value if st_row else None) or {})
    sent = []; now = current_alerts(db); on = bool(s["enabled"] and s["webhookUrl"])
    from .kvutil import kv_put
    from .watch import guard, tell_staff
    guard(db, "telling staff", lambda: tell_staff(db, s, now) or [])
    from .staff_news import tell as tell_news; guard(db, "telling staff the news", lambda: tell_news(db, s) or [])
    from .report_desk import tell_staff as tell_about_reports; guard(db, "telling about reports", lambda: tell_about_reports(db, now) or [])
    gone = {k for k, v in state.items() if v and k.startswith("check_")} - {a["key"] for a in now}      # a check that works again has no row of its own. Any other missing alert wasn't measured: it stays as it was
    db.commit()      # no transaction stays open while the webhook is asked
    for a in now + [{"key": k, "firing": False, "severity": "high", "title": k.replace("_", " "), "detail": "over", "runbook": "Admin → Vitals"} for k in sorted(gone)]:
        was = bool(state.get(a["key"]))
        if a["firing"] == was or not on or SEV.get(a["severity"], 0) < SEV.get(s["minSeverity"], 1): continue
        body = send(s, a, post)
        if body is None: break      # nobody answers: all of them wait for the next round
        if not body: continue       # this one was refused: it is tried again, the others still go out
        state[a["key"]] = a["firing"]; sent.append(body); kv_put(db, "ops", "alertstate", dict(state)); db.commit()
    return sent

def send(s: dict, a: dict, post=None) -> dict | None:
    """One alert to the webhook. Not taken: {} when it answered no, None when nobody answered."""
    if not (s["enabled"] and s["webhookUrl"]): return None
    from .cache import cache
    from .safe_links import outbound_problem
    if cache.get_or_set("alertsink:ok:" + __import__("hashlib").sha256(s["webhookUrl"].encode()).hexdigest()[:16], 600, lambda: outbound_problem(s["webhookUrl"]) or ""): __import__("logging").getLogger("vibeloop.alerts").error("alert webhook points inside our network: not called"); return None
    body = {"status": "firing" if a["firing"] else "resolved", **{k: a[k] for k in ("key", "severity", "title", "detail", "runbook")},
            "at": int(time.time() * 1000), "env": os.environ.get("ENV", "dev"), "text": f"[{'FIRING' if a['firing'] else 'RESOLVED'}] {a['title']} — {a['detail']}"}
    try:
        import httpx
        code = getattr((post or httpx.post)(s["webhookUrl"], json=body, timeout=5), "status_code", 200)
        if code < 300: return body
        why, out = str(code), {}
    except Exception as e: why, out = type(e).__name__, None
    import logging; logging.getLogger("vibeloop.alerts").error("alert webhook failed: %s", why)
    return out

def alert_loop(stop, every_sec: int = 60):
    while not stop.wait(every_sec):
        db = SessionLocal()
        try:
            from .watch import check_certs, guard
            guard(db, "certificates", lambda: check_certs(db) or [])
            evaluate_and_send(db)
            from .key_notice import tell; guard(db, "last day of a key", lambda: tell(db) and [] or [])      # features.keyNotices, OFF
            from .observability import rollup_availability; rollup_availability(db)   # EM-25-029
            from .error_desk import keep; keep(db)
        except Exception:
            import logging; logging.getLogger("vibeloop.alerts").exception("alert evaluation failed"); db.rollback()
        finally: db.close()

@router.get("/admin/ops/alert-sink")
def get_sink(a: M.User = Depends(OPS), db: Session = Depends(get_db)):
    from .staff_news import chosen; s = sink(db); return {**s, "news": chosen(s), "webhookUrl": (s["webhookUrl"][:24] + "…") if s["webhookUrl"] else ""}  # don't echo the full secret URL

@router.put("/admin/ops/alert-sink")
def put_sink(b: dict, a: M.User = Depends(OPS), db: Session = Depends(get_db)):
    s = sink(db)
    for k, v in b.items():
        if k in ("enabled", "tellStaff", "emailOwner"):
            if not isinstance(v, bool): raise HTTPException(400, f"{k} must be true/false")
        elif k == "news":
            from .staff_news import merged; v = merged(s, v)
        elif k == "webhookUrl":
            if not isinstance(v, str) or (v and (not v.startswith("https://") or len(v) > 500)): raise HTTPException(400, "webhookUrl must be an https URL")
            from .safe_links import outbound_problem
            if v and (why := outbound_problem(v)): raise HTTPException(400, why)      # an outside chat or paging service, never our own network (R162)
        elif k == "minSeverity":
            if v not in SEV: raise HTTPException(400, "minSeverity is low, medium or high")
        else: raise HTTPException(400, f"Unknown setting: {k}")
        s[k] = v
    db.merge(M.KV(ns="ops", key="alertsink", value=s)); audit(db, a.handle, "ops.alertsink", f"enabled={s['enabled']} min={s['minSeverity']} url={'set' if s['webhookUrl'] else 'none'} staff={s['tellStaff']} email={s['emailOwner']} news={','.join(f'{k}.{w}' for k, x in (s.get('news') or {}).items() for w, on in x.items() if on) or 'none'}"); db.commit()
    return get_sink(a, db)

@router.post("/admin/ops/alert-sink/test")
def test_sink(a: M.User = Depends(OPS), db: Session = Depends(get_db)):
    s = sink(db)
    if not s["webhookUrl"]: raise HTTPException(400, "Set a webhook URL first")
    from .safe_links import outbound_problem
    if (why := outbound_problem(s["webhookUrl"])): raise HTTPException(400, why)
    import httpx
    try: r = httpx.post(s["webhookUrl"], json={"status": "test", "text": "LoopVib alert sink test", "env": os.environ.get("ENV", "dev")}, timeout=5); ok = r.status_code < 300
    except Exception as e: ok = False; r = type(e).__name__
    audit(db, a.handle, "ops.alertsink_test", str(ok)); db.commit()
    return {"ok": ok}

def _metrics_auth(authorization: str, db: Session):
    import hmac
    tok = os.environ.get("METRICS_TOKEN", "")
    if tok and authorization.startswith("Bearer ") and hmac.compare_digest(authorization[7:], tok): return
    from .security import current_user
    from .perms import user_perms
    try: u = current_user(authorization=authorization, db=db)
    except HTTPException: raise HTTPException(401, "Metrics need METRICS_TOKEN or a staff session")  # noqa: B904
    if u.role != "owner" and "ops.read" not in user_perms(db, u): raise HTTPException(403, "Requires permission: ops.read")

@router.get("/metrics", response_class=PlainTextResponse)
def metrics(request: Request, authorization: str = Header(default=""), db: Session = Depends(get_db)):
    _metrics_auth(authorization, db)
    from . import observability as O, jobs
    rows = O._series(60); p = O.p95(rows[-5:])
    L = ["# HELP vl_requests_last_hour Requests in the last 60 minutes", "# TYPE vl_requests_last_hour gauge", f"vl_requests_last_hour {sum(r.get('n', 0) for r in rows)}",
         "# TYPE vl_5xx_last_hour gauge", f"vl_5xx_last_hour {sum(r.get('e5', 0) for r in rows)}",
         "# TYPE vl_4xx_last_hour gauge", f"vl_4xx_last_hour {sum(r.get('e4', 0) for r in rows)}",
         "# HELP vl_latency_p95_ms p95 latency over the last 5 minutes", "# TYPE vl_latency_p95_ms gauge", f"vl_latency_p95_ms {p if p is not None else 'NaN'}",
         "# HELP vl_alert_firing 1 when an alert rule is firing", "# TYPE vl_alert_firing gauge"]
    for a in current_alerts(db): L.append(f'vl_alert_firing{{key="{a["key"]}",severity="{a["severity"]}"}} {1 if a["firing"] else 0}')
    L += ["# HELP vl_job_heartbeat_age_seconds Seconds since a background loop last ran", "# TYPE vl_job_heartbeat_age_seconds gauge"]
    for n, b in sorted(jobs.beats().items()): L.append(f'vl_job_heartbeat_age_seconds{{job="{n}"}} {b["ageSec"]}')
    return PlainTextResponse("\n".join(L) + "\n", media_type="text/plain; version=0.0.4")
