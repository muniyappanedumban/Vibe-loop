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
PRIV = perm("privacy")
DAY = 86_400_000
DEFAULTS = {"readNoticesDays": 0, "searchHistoryDays": 0}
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

@router.post("/admin/retention/run")
def run(dryRun: bool = True, a: M.User = Depends(PRIV), db: Session = Depends(get_db)):
    p = policy(db); now = M.now_ms(); res = {}
    for name, count_q, del_q in _targets(db, p, now):
        res[name] = int(db.scalar(count_q) or 0) if dryRun else int(db.execute(del_q).rowcount or 0)
    audit(db, a.handle, "retention.dry_run" if dryRun else "retention.run", f"{p} → {res}"); db.commit()
    return {"dryRun": dryRun, "policy": p, ("wouldDelete" if dryRun else "deleted"): res}
