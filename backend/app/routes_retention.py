"""ADMIN-9 data export / retention controls (privacy perm, every action audited).
  GET  /admin/privacy/users/{uid}/export   staff DSAR export of one user's data (same document as /me/export)
  GET  /admin/retention/policy             retention windows per data type (days; 0 = keep)
  PUT  /admin/retention/policy             change them
  POST /admin/retention/run?dryRun=true    count (dry run) or delete what is past its window
Only low-risk derived data is purged here (read notifications, search history). Posts, chats and money records are
never touched by this job; their lifecycle stays with deletion requests and the ledger."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select, func, text
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm

router = APIRouter()
from . import breaches as _BR  # noqa: E402  ENT-13 breach register
router.include_router(_BR.router)
PRIV = perm("privacy")
DAY = 86_400_000
DEFAULTS = {"readNoticesDays": 0, "searchHistoryDays": 0, "scheduled": False, "dsarDueDays": 30}  # ENT-12: daily run + request due dates
LIMITS = (0, 3650)


def policy(db: Session) -> dict:
    r = db.get(M.KV, ("privacy", "retention")); return {**DEFAULTS, **((r.value if r else None) or {})}

@router.get("/admin/privacy/users/{uid}/export")
def staff_export(uid: str, a: M.User = Depends(PRIV), db: Session = Depends(get_db)):
    u = db.get(M.User, uid)
    if not u: raise HTTPException(404, "User not found")
    from .routes_trust import build_export
    return build_export(db, u, None, by=a.handle)

@router.get("/admin/retention/policy")
def get_policy(a: M.User = Depends(PRIV), db: Session = Depends(get_db)): return policy(db)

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
    return out

def execute(db: Session, dry: bool, by: str) -> dict:
    p = policy(db); now = M.now_ms(); res = {}
    for name, count_q, del_q in _targets(db, p, now):
        res[name] = int(db.scalar(count_q) or 0) if dry else int(db.execute(del_q).rowcount or 0)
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
    return {"items": [line(int(p["readNoticesDays"]), "Notifications you've already read"), line(int(p["searchHistoryDays"]), "Your search history")],
            "always": ["Posts, chats and your files stay until you delete them or delete your account.",
                       "Payment and order records are not removed by this clean-up; they follow VibeLoop's money-records rules."],
            "dataRequestDays": int(p["dsarDueDays"])}
