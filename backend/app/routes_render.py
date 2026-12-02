"""Render queue: the author sees their Drop's render state; ops staff see the whole queue and can retry jobs."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .perms import perm
from . import render
from .post_edit import job_json

router = APIRouter()

@router.get("/posts/{pid}/render")
def render_state(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(M.Post, pid[:40])
    if not p or p.author_id != u.id: raise HTTPException(404, "Post not found")
    row = db.get(M.KV, (render.NS, p.id))
    return job_json(row.value) if row else {"postId": p.id, "status": "none"}

@router.get("/admin/render")
def admin_queue(status: str | None = Query(None, max_length=12), a: M.User = Depends(perm("ops")), db: Session = Depends(get_db)):
    rows = db.scalars(select(M.KV).where(M.KV.ns == render.NS)).all()
    counts: dict[str, int] = {}
    for r in rows: counts[r.value.get("status", "?")] = counts.get(r.value.get("status", "?"), 0) + 1
    items = sorted((job_json(r.value) for r in rows if not status or r.value.get("status") == status), key=lambda v: -int(v.get("at", 0)))[:100]
    return {"ffmpeg": bool(render.FFMPEG), "counts": counts, "items": items}

@router.post("/admin/render/{pid}/retry")
def admin_retry(pid: str, a: M.User = Depends(perm("ops")), db: Session = Depends(get_db)):
    from .ai_stop import refuse
    refuse(db)
    row = db.get(M.KV, (render.NS, pid[:40]))
    if not row: raise HTTPException(404, "No render job for this post")
    row.value = {**row.value, "status": "queued", "attempts": 0, "error": None, "at": M.now_ms()}
    audit(db, a.handle, "render.retry", pid); db.commit(); return job_json(row.value)
