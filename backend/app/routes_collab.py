"""EM-13-111 Collaboration requests. Tagging @someone as a Drop's collaborator used to show their name straight away with
no consent; now they get a request and the label appears only after they accept (decline removes it). The state is a KV
row "collab"/<post id> {partner, status: pending|accepted|declined}; posts from before this change have no row and stay
as they were. GET /me/collab-requests (pending for me), POST /collab-requests/{post_id} {accept}."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from .leaving import gone_for
from .db import get_db
from . import models as M
from .security import current_user

router = APIRouter()


def ask(db: Session, p: M.Post, u: M.User):
    t = db.scalar(select(M.User).where(M.User.handle == ('@' + (p.collab or '').lstrip('@')).lower()))
    if not t: return
    if t.id == u.id: raise HTTPException(400, "You can't collab with yourself")
    from .v2common import blocked_between
    if blocked_between(db, u.id, t.id): raise HTTPException(404, 'Collab partner @ID not found')
    db.add(M.KV(ns="collab", key=p.id, value={"partner": t.id, "status": "pending", "by": u.id, "at": M.now_ms()}))
    from .social_notify import activity
    activity(db, t.id, u, "collab", "wants you as a collaborator on a Drop", "CollabRequests", {"id": p.id}, p.text or "")


@router.get("/me/collab-requests")
def my_requests(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    # stays open when the section is off: a request names them once accepted, so they must see it to decline (only accepting is switched)
    rows = [r for r in db.scalars(select(M.KV).where(M.KV.ns == "collab")) if (r.value or {}).get("partner") == u.id and r.value.get("status") == "pending"]
    out = []
    for r in rows[:100]:
        p = db.get(M.Post, r.key); a = db.get(M.User, r.value.get("by"))
        if p and not p.hidden and p.audience != "quiet" and not gone_for(u, a):      # "Only me": nobody else is asked
            out.append({"postId": p.id, "text": __import__("app.serial", fromlist=["post_label"]).post_label(p, 200), "at": r.value.get("at"), "from": {"id": a.id, "name": a.name, "handle": a.handle}})
    return out


class DecideIn(BaseModel): accept: bool

@router.post("/collab-requests/{pid}")
def decide(pid: str, b: DecideIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if b.accept: from .realtime import section_on; section_on(db, u, "collabRequests")      # declining always works
    r = db.get(M.KV, ("collab", pid))
    if not r or (r.value or {}).get("partner") != u.id: raise HTTPException(404, "Request not found")
    r.value = {**r.value, "status": "accepted" if b.accept else "declined", "decidedAt": M.now_ms()}
    if not b.accept:
        p = db.get(M.Post, pid)
        if p: p.collab = None
    db.commit(); return {"status": r.value["status"]}
