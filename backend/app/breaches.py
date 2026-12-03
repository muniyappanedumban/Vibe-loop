"""ENT-13 personal-data breach register (DPDP Act s.8(6) + DPDP Rules 2025: intimate the Data Protection Board and each
affected Data Principal; a detailed report to the Board within 72 hours of becoming aware). Built on Incidents
(kind = data_breach) — no new table; breach facts live in KV breach/<incidentId>.
  POST  /admin/privacy/breaches                     open one {title, detail, discoveredAt, dataTypes[], usersAffected, userIds?[]}
  GET   /admin/privacy/breaches                     list with deadlines (boardDueAt = discovered + 72 h) and overdue flags
  PATCH /admin/privacy/breaches/{id}                {containedAt?, boardNotifiedAt?, boardReference?, rootCause?, status?}
  POST  /admin/privacy/breaches/{id}/notify-users   {message} → in-app notice to each listed affected user; records the time
Privacy perm; every step audited and added to the incident timeline. The alert sink fires `breach_board_notice` when an
open breach passes 48 h without a Board notice."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm
from .kvutil import kv_lock

router = APIRouter()
PRIV = perm("privacy")
H = 3_600_000
AT_ONCE = 5000


def meta(db: Session, iid: str) -> dict:
    r = db.get(M.KV, ("breach", iid)); return dict((r.value if r else None) or {})

def told(m: dict) -> int:
    """How many of the listed people (from the start of the list) have had the notice."""
    return m.get("sentTo", len(m.get("userIds") or []) if m.get("usersNotifiedAt") else 0)

def bj(db: Session, i: M.Incident) -> dict:
    """Without who is affected: up to 100,000 ids, and no page shows them. "usersListed" says how many."""
    m = meta(db, i.id); now = M.now_ms(); disc = m.get("discoveredAt") or i.at
    return {"id": i.id, "title": i.title, "detail": i.detail, "status": i.status, "severity": i.severity, **m, "userIds": None, "discoveredAt": disc,
            "boardDueAt": disc + 72 * H, "boardOverdue": not m.get("boardNotifiedAt") and now > disc + 72 * H,
            "usersPending": len(m.get("userIds") or []) > told(m), "usersListed": len(m.get("userIds") or []), "timeline": i.timeline or [], "at": i.at}

def board_overdue(db: Session, warn_h: int = 48) -> list[str]:
    now = M.now_ms(); out = []
    for i in db.scalars(select(M.Incident).where(M.Incident.kind == "data_breach", M.Incident.status != "resolved")):
        m = meta(db, i.id)
        if not m.get("boardNotifiedAt") and now > (m.get("discoveredAt") or i.at) + warn_h * H: out.append(i.id)
    return out

def _tl(i: M.Incident, by: str, what: str): i.timeline = [*(i.timeline or []), {"at": M.now_ms(), "by": by, "note": what}]

class BreachIn(BaseModel):
    title: str = Field(min_length=3, max_length=200); detail: str = Field(default="", max_length=5000)
    discoveredAt: int | None = Field(default=None, ge=0); dataTypes: list[str] = Field(default_factory=list, max_length=30)
    usersAffected: int = Field(default=0, ge=0); userIds: list[str] = Field(default_factory=list, max_length=100_000)

@router.post("/admin/privacy/breaches")
def open_breach(b: BreachIn, a: M.User = Depends(PRIV), db: Session = Depends(get_db)):
    i = M.Incident(severity="critical", kind="data_breach", title=b.title.strip(), detail=b.detail, status="investigating")
    b.userIds = list(dict.fromkeys(b.userIds))      # nobody gets the notice twice
    db.add(i); db.flush(); _tl(i, a.handle, "breach opened")
    db.merge(M.KV(ns="breach", key=i.id, value={"discoveredAt": b.discoveredAt or M.now_ms(), "dataTypes": [x[:40] for x in b.dataTypes],
                                               "usersAffected": max(b.usersAffected, len(b.userIds)), "userIds": b.userIds}))
    audit(db, a.handle, "breach.open", f"{i.id} {b.title} users={max(b.usersAffected, len(b.userIds))}"); db.commit(); return bj(db, i)

@router.get("/admin/privacy/breaches")
def list_breaches(a: M.User = Depends(PRIV), db: Session = Depends(get_db)):
    rows = db.scalars(select(M.Incident).where(M.Incident.kind == "data_breach").order_by(M.Incident.at.desc()).limit(200))
    return [bj(db, i) for i in rows]

class BreachPatch(BaseModel):
    containedAt: int | None = Field(default=None, ge=0); boardNotifiedAt: int | None = Field(default=None, ge=0)
    boardReference: str | None = Field(default=None, max_length=120); rootCause: str | None = Field(default=None, max_length=2000)
    status: str | None = Field(default=None, pattern="^(investigating|resolved)$")
    addUserIds: list[str] | None = Field(default=None, max_length=20_000)      # more affected people: a long list comes in parts

def _get(db, iid) -> M.Incident:
    i = db.get(M.Incident, iid)
    if not i or i.kind != "data_breach": raise HTTPException(404, "Breach not found")
    return i

@router.patch("/admin/privacy/breaches/{iid}")
def patch(iid: str, b: BreachPatch, a: M.User = Depends(PRIV), db: Session = Depends(get_db)):
    i = _get(db, iid); row = kv_lock(db, "breach", iid); db.refresh(i); m = dict(row.value or {}); ch = b.model_dump(exclude_none=True)
    if more := ch.pop("addUserIds", None):
        have = m.get("userIds") or []; m["sentTo"] = told(m)      # new people only at the end: "sentTo" counts from the start
        m["userIds"] = have + sorted(set(more) - set(have)); m["usersAffected"] = max(m.get("usersAffected") or 0, len(m["userIds"]))
        if len(m["userIds"]) > 100_000: raise HTTPException(400, "At most 100,000 people per breach")
    if ch.get("status") == "resolved" and not (m.get("boardNotifiedAt") or ch.get("boardNotifiedAt")): raise HTTPException(400, "Record the Board notice before resolving")
    if ch.get("status") == "resolved" and len(m.get("userIds") or []) > told(m): raise HTTPException(400, "Tell the affected people before resolving")
    st = ch.pop("status", None)
    m.update(ch); row.value = m; ch |= {"addUserIds": 1} if more else {}
    if st: i.status = st; i.resolved_at = M.now_ms() if st == "resolved" else None
    _tl(i, a.handle, f"updated {sorted(ch) + ([f'status={st}'] if st else [])}"); audit(db, a.handle, "breach.update", f"{iid} {sorted(ch)} {st or ''}"); db.commit()
    return bj(db, i)

class NotifyIn(BaseModel): message: str = Field(min_length=20, max_length=1000)

@router.post("/admin/privacy/breaches/{iid}/notify-users")
def notify(iid: str, b: NotifyIn, a: M.User = Depends(PRIV), db: Session = Depends(get_db)):
    i = _get(db, iid); sent = 0; began = False
    while True:      # AT_ONCE people per commit, with how far it got: a stop half-way loses nobody, and the next press goes on from there
        row = kv_lock(db, "breach", iid); m = dict(row.value or {}); listed = m.get("userIds") or []; at = told(m); new = listed[at:at + AT_ONCE]
        if not listed: raise HTTPException(400, "No affected user ids recorded for this breach")
        if not new: break
        began = True; ids = db.scalars(select(M.User.id).where(M.User.id.in_(new))).all()
        db.add_all([M.Notice(user_id=uid, kind="system", title="Important: a security incident affected your data", body=b.message, route="SecurityCenter") for uid in ids])
        if ids: m["usersNotifiedAt"] = M.now_ms()
        m["usersNotified"] = (m.get("usersNotified") or 0) + len(ids); m["sentTo"] = at + len(new); row.value = m; sent += len(ids)
        db.refresh(i); _tl(i, a.handle, f"notified {len(ids)} users"); audit(db, a.handle, "breach.notify_users", f"{iid} {len(ids)}"); db.commit()
    if not began: raise HTTPException(409, "Everybody on the list has had this notice")      # a second press never sends it twice
    return {**bj(db, i), "sentNow": sent}      # 0: none of them has an account here (any more)
