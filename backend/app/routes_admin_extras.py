"""CAT10K admin gaps (M059/M062/M074/M078/M079, vlq #263, task 80). Reuses existing tables; no migration.

  GET  /admin/audit.csv                 audit log as CSV (audit.read) — the security / compliance export
  GET  /admin/roles.csv                 permission export: role → permissions (roles.read via audit.read)
  POST /admin/users/{uid}/warn          moderator warning: in-app notice to the person + audit (moderation)
  GET  /admin/cache/stats               response-cache hit rate (ops.read)
"""
import csv
import io
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from . import models as M
from .db import get_db
from .perms import perm
from .security import audit

router = APIRouter()


def _csv(rows: list[list], head: list[str], name: str) -> Response:
    from .csv_safe import row
    buf = io.StringIO(); w = csv.writer(buf); w.writerow(head)
    for r in rows:  # spreadsheet formula injection guard
        w.writerow(row(r))
    return Response(buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"})


@router.get("/admin/audit.csv")
def audit_csv(q: str = Query("", max_length=100), since: int | None = None, limit: int = Query(5000, ge=1, le=50000), ref: str = Query("", max_length=80), role: str = Query("", max_length=40),
              a: M.User = Depends(perm("audit.read")), db: Session = Depends(get_db)):
    s = select(M.Audit).order_by(M.Audit.id.desc()).limit(limit)
    if since: s = s.where(M.Audit.at >= since)
    if q: s = s.where(or_(M.Audit.actor.ilike(f"%{q}%"), M.Audit.action.ilike(f"%{q}%"), M.Audit.detail.ilike(f"%{q}%"), M.Audit.more["ref"].as_string() == q))
    from . import audit_fields as AF
    more = AF.on(db); rows = [[x.id, x.at, x.actor, x.action, x.detail, *(AF.cells(x) if more else [])] for x in db.scalars(s.where(*AF.where(ref, role)))]
    audit(db, a.handle, "audit.export", f"{len(rows)} rows q={q[:40]}"); db.commit()  # exporting the log is itself logged
    return _csv(rows, ["id", "at_ms", "actor", "action", "detail", *(AF.COLS if more else [])], "loopvib-audit.csv")


@router.get("/admin/roles.csv")
def roles_csv(a: M.User = Depends(perm("audit.read")), db: Session = Depends(get_db)):
    from .perms import EDITABLE_ROLES, role_perms
    rows = [[role, p] for role in sorted(EDITABLE_ROLES) for p in sorted(role_perms(db, role))]  # live matrix (edits included)
    audit(db, a.handle, "roles.export", f"{len(rows)} grants"); db.commit()
    return _csv(rows, ["role", "permission"], "loopvib-role-permissions.csv")


class WarnIn(BaseModel): reason: str = Field(min_length=5, max_length=300)

@router.post("/admin/users/{uid}/warn")
def warn_user(uid: str, b: WarnIn, a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    u = db.get(M.User, uid)
    if not u: raise HTTPException(404, "User not found")
    db.add(M.Notice(user_id=u.id, kind="system", title="A warning from LoopVib's safety team", body=f"{b.reason.strip()} Repeated problems can lead to limits on your account. You can appeal from Settings → Account standing.", route="AccountStanding"))
    audit(db, a.handle, "user.warn", f"{uid} {b.reason[:120]}"); db.commit()
    return {"ok": True}


@router.get("/admin/cache/stats")
def cache_stats(a: M.User = Depends(perm("ops.read"))):
    from .cache import cache
    st = cache.stats(); total = st["hits"] + st["misses"]
    return {**st, "hitRate": round(st["hits"] / total, 4) if total else None,
            "note": "All servers together, each reporting after every 50 answers." if st["scope"] == "all servers" else "This server process only, since it started; other servers count their own."}
