"""UX 49 + 59 (admin): the same facts on every staff work queue: priority, who owns an item and when it is due (its age comes from the queue
itself). App feedback and ideas also get a triage state. Staff notes only, people never see them, so there is no switch.
Kept in KV ns "work_meta", key "<queue>:<item id>"; the queues' own rows are never changed here. Every change is audited.
  GET /admin/work-meta/{queue}            {id: {priority, owner, dueAt, state, by, at}}
  PUT /admin/work-meta/{queue}/{item}     {priority?, owner?, dueAt?, state?}   owner "" = nobody, "me" = the one who asks"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .kvutil import kv_lock
from .perms import STAFF_ROLES, perm, user_perms
from .security import audit

router = APIRouter(tags=["admin"])
NS = "work_meta"
# queue: (look, change), the rights of the desk the queue belongs to (the same as its own list and decisions)
QUEUES = {"orgs": ("finance.read", "finance.write"), "pros": ("moderation.read", "moderation.write"), "jobs": ("moderation.read", "moderation.write"),
          "leadforms": ("moderation.read", "moderation.write"), "feedback": ("analytics.read", "analytics.read"), "ideas": ("support.read", "support.write")}
STATES = ("new", "looking", "planned", "fixed", "wont_fix")
MOST = 5000


def _may(db: Session, a: M.User, queue: str, change: bool) -> None:
    if queue not in QUEUES: raise HTTPException(404, "Unknown queue")
    need = QUEUES[queue][1 if change else 0]
    if a.role != "owner" and need not in user_perms(db, a): raise HTTPException(403, f"Requires permission: {need}")


@router.get("/admin/work-meta/{queue}")
def read(queue: str, a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    _may(db, a, queue, False)
    rows = db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"{queue}:", autoescape=True)).limit(MOST)).all()
    return {r.key.split(":", 1)[1]: r.value for r in rows}


class MetaIn(BaseModel):
    priority: Literal["urgent", "high", "normal", "low"] | None = None
    owner: str | None = Field(default=None, max_length=40)
    dueAt: int | None = Field(default=None, ge=0)
    clearDue: bool = False
    state: Literal["new", "looking", "planned", "fixed", "wont_fix"] | None = None


@router.put("/admin/work-meta/{queue}/{item}")
def write(queue: str, item: str, b: MetaIn, a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    _may(db, a, queue, True)
    if not item or len(item) > 120: raise HTTPException(400, "Unknown item")
    row = kv_lock(db, NS, f"{queue}:{item}"); v = dict(row.value or {}); before = dict(v)
    if b.priority: v["priority"] = b.priority
    if b.state: v["state"] = b.state
    if b.clearDue: v.pop("dueAt", None)
    elif b.dueAt is not None: v["dueAt"] = b.dueAt
    if b.owner is not None:
        h = a.handle if b.owner == "me" else b.owner.strip()
        if h and not db.scalar(select(M.User.id).where(M.User.handle == h, M.User.role.in_(STAFF_ROLES))): raise HTTPException(400, "No staff member with that handle")
        if h: v["owner"] = h
        else: v.pop("owner", None)
    v["by"], v["at"] = a.handle, M.now_ms(); row.value = v
    changed = {k: v.get(k) for k in ("priority", "owner", "dueAt", "state") if before.get(k) != v.get(k)}
    audit(db, a.handle, "work_meta.set", f"{queue} {item}: {changed}"[:300]); db.commit()
    return {"id": item, **v}
