"""ADMIN-9 data export / retention controls (privacy perm, every action audited).
  GET  /admin/privacy/users/{uid}/export   staff DSAR export of one user's data (same document as /me/export)
  GET  /admin/retention/policy             retention windows per data type (days; 0 = keep)
  PUT  /admin/retention/policy             change them
  POST /admin/retention/run?dryRun=true    count (dry run) or delete what is past its window
Only low-risk derived data is purged here (read notifications, search history). Posts, chats and money records are
never touched by this job; their lifecycle stays with deletion requests and the ledger."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, select, func, text, update
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm
from .stepup import require_step_up

router = APIRouter()
from . import breaches as _BR  # noqa: E402  ENT-13 breach register
router.include_router(_BR.router)
PRIV = perm("privacy")
DAY = 86_400_000
DEFAULTS = {"readNoticesDays": 0, "searchHistoryDays": 0, "scheduled": False, "dsarDueDays": 30,  # ENT-12: daily run + request due dates
            # India-only admin spec §08 (owner defaults): one place for professional-data retention. Each module reads its
            # window with days(db, key) instead of a constant; until that module ships, the admin page says so.
            "leadFormsDays": 90, "tempGroupsDays": 0, "cvAfterJobCloseDays": 180, "meetingRecordsDays": 365, "workshopFilesDays": 90,
            "securityLogsDays": 0,      # sign-in records with a shortened IP address; the law asks for at least a year (a lawyer confirms)
            "safetyAlertsDays": 0}      # no confirmed period: a lawyer gives it, before features.safetyRules or safetyWords goes ON
MODULE_KEYS = {  # key → (label, module, a route that exists once the module is live)
    "leadFormsDays": ("Lead form responses (after the form closes)", "Lead forms (#269)", "GET /lead-forms"),
    "tempGroupsDays": ("Messages of wrapped-up groups (older apps tell people they stay readable)", "Temporary groups (#302)", "POST /conv/{cid}/close"),
    "cvAfterJobCloseDays": ("CVs / applications (after the job closes)", "Jobs", "POST /jobs"),
    "meetingRecordsDays": ("Meeting records", "Meetings (#396)", "GET /admin/hiring/jobs"),
    "workshopFilesDays": ("Files of the 3D workshop", "3D workshop", "GET /admin/people3d"),
}
LIMITS, BATCH = (0, 3650), 5000


def days(db: Session, key: str) -> int:
    """Retention window in days for a §08 module key (0 = keep). Modules call this instead of hard-coding a constant."""
    return int(policy(db).get(key, DEFAULTS.get(key, 0)) or 0)

def _live(route: str) -> bool:
    from .main import app
    m, path = route.split(" ", 1)
    def walk(rs, pre=""):
        for r in rs:
            sub = getattr(r, "original_router", None)
            if sub is not None: yield from walk(sub.routes, pre + (getattr(getattr(r, "include_context", None), "prefix", "") or ""))
            elif getattr(r, "path", None) == path and m in getattr(r, "methods", set()): yield True
    return any(walk(app.routes))

def policy(db: Session) -> dict:
    r = db.get(M.KV, ("privacy", "retention")); v = (r.value if r else None) or {}; p = {**DEFAULTS, **v}
    if not v.get("tempGroupsSet"): p["tempGroupsDays"] = 0      # the released version stored its 30 with every save, and deleted nothing: only what staff set since then counts
    return p

@router.get("/admin/privacy/users/{uid}/export")
def staff_export(uid: str, reason: str = Query("", max_length=300), a: M.User = Depends(PRIV), _s=Depends(require_step_up("export")), db: Session = Depends(get_db)):
    u = db.get(M.User, uid)
    if not u: raise HTTPException(404, "User not found")
    from .routes_trust import build_export
    reason = reason.strip()
    asked = db.scalar(select(M.PrivacyRequest.id).where(M.PrivacyRequest.user_id == u.id, M.PrivacyRequest.kind == "access", M.PrivacyRequest.status == "pending").limit(1))
    no = "" if asked and len(reason) >= 10 else "Chats and other features' data are not included: they need an open access request from this person and a reason (at least 10 characters)."
    return build_export(db, u, None, by=a.handle, own_only=True, no_chats=no, reason=reason)

@router.get("/admin/retention/policy")
def get_policy(a: M.User = Depends(PRIV), db: Session = Depends(get_db)):
    return {**policy(db), "modules": {k: {"label": l, "module": mod, "live": _live(route)} for k, (l, mod, route) in MODULE_KEYS.items()}}

@router.put("/admin/retention/policy")
def put_policy(b: dict, a: M.User = Depends(PRIV), db: Session = Depends(get_db)):
    p = policy(db)
    for k, v in b.items():
        if k not in DEFAULTS: raise HTTPException(400, f"Unknown policy: {k}")
        if k == "scheduled":
            if not isinstance(v, bool): raise HTTPException(400, "scheduled must be true/false")
            p[k] = v; continue
        if k == "dsarDueDays":
            if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= 90: raise HTTPException(400, "dsarDueDays is 1–90")
            p[k] = v; continue
        if not isinstance(v, int) or isinstance(v, bool) or not LIMITS[0] <= v <= LIMITS[1]: raise HTTPException(400, f"{k} is days, 0 (keep) to 3650")
        if 0 < v < 30: raise HTTPException(400, f"{k}: at least 30 days, or 0 to keep")
        if k == "securityLogsDays" and 0 < v < 365: raise HTTPException(400, "securityLogsDays: at least 365 days, or 0 to keep")
        if k == "tempGroupsDays" and v != p[k]: p["tempGroupsSet"] = M.now_ms()      # people get the whole period from now on, also for groups that ended long ago
        p[k] = v
    db.merge(M.KV(ns="privacy", key="retention", value=p)); audit(db, a.handle, "retention.policy", str(b)); db.commit(); return p

def _targets(db: Session, p: dict, now: int):
    out = []
    if p["readNoticesDays"]:
        cut = now - p["readNoticesDays"] * DAY
        out.append(("readNotices", select(func.count()).select_from(M.Notice).where(M.Notice.read == True, M.Notice.at < cut),  # noqa: E712
                    delete(M.Notice).where(M.Notice.read == True, M.Notice.at < cut)))  # noqa: E712
    if p["searchHistoryDays"]:
        cut = now - p["searchHistoryDays"] * DAY
        out.append(("searchHistory", text("SELECT count(*) FROM search_history WHERE at < :c").bindparams(c=cut), text("DELETE FROM search_history WHERE at < :c").bindparams(c=cut)))
    if p["safetyAlertsDays"]:      # whoever they are about, an erased account too; an open one waits for staff
        from .safety_rules import closed_before
        w = closed_before(now - p["safetyAlertsDays"] * DAY)
        out.append(("safetyAlerts", select(func.count()).select_from(M.KV).where(*w), delete(M.KV).where(*w).execution_options(synchronize_session=False)))
    return out

def _security_records(db: Session, cut: int, dry: bool) -> dict:
    """Sign-in records before `cut`, a few thousand at a time with a commit after each: nobody who signs in meanwhile waits (a row in use is left for the next run).
    Sessions stay, without their address: without them a new phone wouldn't be noticed."""
    E, O, A = M.SecurityEvent, M.OtpRequest, M.AuthSession; res = {}
    for name, T, w in (("securityEvents", E, (E.at < cut,)), ("signInCodes", O, (O.at < cut,)), ("sessionAddresses", A, (A.last_seen < cut, A.ip != ""))):
        if dry: res[name] = int(db.scalar(select(func.count()).select_from(T).where(*w)) or 0); continue
        n = 0
        while ids := list(db.scalars(select(T.id).where(*w).limit(BATCH).with_for_update(skip_locked=True))):
            q = update(T).values(ip="") if T is A else delete(T)
            n += db.execute(q.where(T.id.in_(ids)).execution_options(synchronize_session=False)).rowcount or 0; db.commit()
        res[name] = n
    return res

def execute(db: Session, dry: bool, by: str) -> dict:
    p = policy(db); now = M.now_ms(); res = {}
    if p["securityLogsDays"] and not dry: audit(db, by, "retention.sign_in_records", f"older than {p['securityLogsDays']} days")      # written with the first step
    if p["securityLogsDays"]: res.update(_security_records(db, now - p["securityLogsDays"] * DAY, dry))      # first: it commits as it goes
    if not dry:
        from .search_ux import purge_old
        res["searchLog"] = purge_old(db)  # aggregate search log: always 90 days
    for name, count_q, del_q in _targets(db, p, now):
        res[name] = int(db.scalar(count_q) or 0) if dry else int(db.execute(del_q).rowcount or 0)
    from . import temp_group_purge  # #302: wrapped-up groups past tempGroupsDays
    res["tempGroups"] = temp_group_purge.run(db, dry, now)
    from . import job_expire
    res["jobApplications"] = job_expire.run(db, dry, now, p["cvAfterJobCloseDays"])
    audit(db, by, "retention.dry_run" if dry else "retention.run", f"{p} → {res}"); db.commit()
    return {"dryRun": dry, "policy": p, ("wouldDelete" if dry else "deleted"): res}

@router.post("/admin/retention/run")
def run(dryRun: bool = True, a: M.User = Depends(PRIV), db: Session = Depends(get_db)):
    return execute(db, dryRun, a.handle)

def retention_loop(stop, every_sec: int = 3600):
    """ENT-12: when policy.scheduled is on, purge once a day (first tick after 02:00 UTC). Leader-locked via jobs.start."""
    import datetime as dt
    from .db import SessionLocal
    while not stop.wait(every_sec):
        db = SessionLocal()
        try:
            try:
                from .addons.addon_safety import sweep; sweep(db)      # R152: add-on notes older than admin's number of days (0 = keep)
            except Exception:
                import logging; logging.getLogger("vibeloop.retention").exception("add-on sweep failed"); db.rollback()
            p = policy(db); today = dt.datetime.now(dt.timezone.utc)
            last = (db.get(M.KV, ("privacy", "retention_last")) or M.KV(value={})).value or {}
            if p["scheduled"] and today.hour >= 2 and last.get("day") != today.strftime("%Y-%m-%d"):
                execute(db, False, "system:retention")
                db.merge(M.KV(ns="privacy", key="retention_last", value={"day": today.strftime("%Y-%m-%d")})); db.commit()
        except Exception:
            import logging; logging.getLogger("vibeloop.retention").exception("scheduled retention failed"); db.rollback()
        finally: db.close()

@router.get("/admin/privacy/queue")
def dsar_queue(a: M.User = Depends(PRIV), db: Session = Depends(get_db)):
    """ENT-12: open data requests with due dates (policy.dsarDueDays from filing), overdue first."""
    due_ms = policy(db)["dsarDueDays"] * DAY; now = M.now_ms()
    rows = db.execute(select(M.PrivacyRequest, M.User.handle).join(M.User, M.User.id == M.PrivacyRequest.user_id).where(M.PrivacyRequest.status == "pending")).all()
    out = [{"id": r.id, "user": h, "kind": r.kind, "at": r.at, "dueAt": r.at + due_ms, "overdue": now > r.at + due_ms} for r, h in rows]
    return sorted(out, key=lambda x: (not x["overdue"], x["dueAt"]))


@router.get("/retention/policy")
def public_policy(db: Session = Depends(get_db)):
    """CAT10K M044.A08: the same windows staff set, in plain words for people. Only what this job actually enforces is
    listed; anything not listed follows your own deletes and account deletion."""
    p = policy(db); auto = bool(p.get("scheduled"))
    def line(days: int, what: str) -> dict:
        return {"what": what, "days": days or None, "text": (f"Deleted after {days} days" + ("" if auto else " (when staff run the clean-up)")) if days else "Kept until you delete it"}
    return {"items": [line(int(p["readNoticesDays"]), "Notifications you've already read"), line(int(p["searchHistoryDays"]), "Your search history"),
                      *([{"what": "Sign-in and security records", "days": s, "text": f"Deleted after {s} days" + ("" if auto else " (when staff run the clean-up)") + ". The list of your devices stays, without the address."}] if (s := int(p["securityLogsDays"])) else [])],
            "always": ["Posts, chats and your files stay until you delete them or delete your account.",
                       "Payment and order records are not removed by this clean-up; they follow LoopVib's money-records rules."],
            "dataRequestDays": int(p["dsarDueDays"])}
