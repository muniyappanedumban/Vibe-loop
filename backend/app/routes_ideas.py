"""CAT10K M082 Feedback (vibeloop4): an idea board where people suggest features and vote, and staff say what happens.
  POST /ideas                     {title, body, module: hush|glow|both}            (A01 in-app suggestion, A06 idea board)
  GET  /ideas?sort=top|new&status=&module=                                          (A06)
  POST /ideas/{id}/vote           toggle my vote (one per person)                   (A02 feature request vote)
  GET  /me/ideas                  ideas I posted, with status                       (A09 feedback history, A05 status)
  POST /admin/ideas/{id}/status   {status: open|planned|in_progress|done|declined, note}   staff (perm "support")
  GET  /admin/ideas               staff list incl. consented screenshots (A04 screenshot consent)
  POST /admin/ideas/{id}/merge    {into}                                            staff: duplicate ideas → votes merge
The author is shown as a first name only (A08 feedback privacy); staff see the handle. Authors get a notice on status
changes (A07 follow-up). No migration: kv ns "idea" (key = idea id), votes inside the idea record (voter ids, capped).
"""
import secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .perms import perm
from . import catalog10k as K

router = APIRouter()
NS = "idea"
STAFF = perm("support")
ITEM = {"screenshot": K.item_id(82, 4, 1), "suggest": K.item_id(82, 1, 1), "vote": K.item_id(82, 2, 1), "board": K.item_id(82, 6, 1), "status": K.item_id(82, 5, 1)}
STATUSES = ("open", "planned", "in_progress", "done", "declined", "merged")


def _app(module: str) -> str: return "hush" if module == "hush" else "glow"

def _pub(db: Session, v: dict, u: M.User, staff=False) -> dict:
    a = db.get(M.User, v["by"])
    out = {k: v.get(k) for k in ("id", "title", "body", "module", "status", "note", "at", "mergedInto")}
    out.update(votes=len(v.get("voters", [])), voted=u.id in v.get("voters", []), mine=v["by"] == u.id,
               author=(a.name.split(" ")[0] if a else "Someone"))
    if staff: out["authorHandle"] = a.handle if a else None; out["screenshot"] = v.get("screenshot")   # staff only, never public
    elif v["by"] == u.id: out["hasScreenshot"] = bool(v.get("screenshot"))
    return out


class IdeaIn(BaseModel):
    title: str = Field(min_length=5, max_length=120); body: str = Field(default="", max_length=2000); module: Literal["hush", "glow", "both"] = "both"
    screenshotUrl: str | None = Field(default=None, max_length=200)   # A04: own private upload, staff-only
    screenshotConsent: bool = False                                    # must be true to attach — it may show personal content

@router.post("/ideas")
def add(b: IdeaIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    K.require_on(db, ITEM["suggest"], _app(b.module))
    from .ratelimit import enforce
    enforce("appeal", "idea:" + u.id)
    if u.suspended: raise HTTPException(403, "Not available while the account is restricted")
    shot = None
    if b.screenshotUrl:
        K.require_on(db, ITEM["screenshot"], _app(b.module))
        if not b.screenshotConsent: raise HTTPException(400, "Tick the box to agree that our team can see this screenshot")
        mf = db.get(M.MediaFile, b.screenshotUrl.split("/")[-1].split(".")[0]) if b.screenshotUrl.startswith("/media/") else None
        if not mf or mf.owner_id != u.id or mf.kind != "image": raise HTTPException(400, "Attach a screenshot you uploaded")
        shot = {"url": b.screenshotUrl, "consentAt": M.now_ms()}
    iid = "idea_" + secrets.token_hex(5)
    v = {"id": iid, "by": u.id, "title": " ".join(b.title.split()), "body": b.body.strip(), "module": b.module, "status": "open", "note": "",
         "at": M.now_ms(), "voters": [u.id], "screenshot": shot}
    db.add(M.KV(ns=NS, key=iid, value=v)); audit(db, u.handle, "idea.add", iid); db.commit()
    return _pub(db, v, u)

@router.get("/ideas")
def board(sort: Literal["top", "new"] = "top", status: str | None = None, module: Literal["hush", "glow"] | None = None,
          limit: int = Query(50, ge=1, le=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    K.require_on(db, ITEM["board"], module or "glow")
    rows = [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS))]
    rows = [v for v in rows if v.get("status") != "merged" and (not status or v.get("status") == status) and (not module or v.get("module") in (module, "both"))]
    rows.sort(key=(lambda v: (-len(v.get("voters", [])), -v["at"])) if sort == "top" else (lambda v: -v["at"]))
    return {"items": [_pub(db, v, u) for v in rows[:limit]]}

@router.post("/ideas/{iid}/vote")
def vote(iid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, iid), with_for_update=True)
    if not r or r.value.get("status") in ("merged", "declined", "done"): raise HTTPException(404, "Idea not open for votes")
    K.require_on(db, ITEM["vote"], _app(r.value.get("module", "both")))
    voters = list(r.value.get("voters", []))
    if u.id in voters: voters.remove(u.id)
    elif len(voters) < 100_000: voters.append(u.id)
    r.value = {**r.value, "voters": voters}; db.commit()
    return _pub(db, r.value, u)

@router.get("/me/ideas")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    K.require_on(db, ITEM["status"], "glow")
    rows = sorted((r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS)) if (r.value or {}).get("by") == u.id), key=lambda v: -v["at"])
    return {"items": [_pub(db, v, u) for v in rows]}


class StatusIn(BaseModel): status: Literal["open", "planned", "in_progress", "done", "declined"]; note: str = Field(default="", max_length=500)

@router.post("/admin/ideas/{iid}/status")
def set_status(iid: str, b: StatusIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, iid), with_for_update=True)
    if not r: raise HTTPException(404, "No such idea")
    r.value = {**r.value, "status": b.status, "note": b.note.strip(), "statusAt": M.now_ms(), "statusBy": a.handle}
    label = {"planned": "is planned", "in_progress": "is being built", "done": "is live", "declined": "won't be built", "open": "is open again"}[b.status]
    db.add(M.Notice(user_id=r.value["by"], kind="system", title=f"Your idea {label}", body=(b.note or r.value["title"])[:200]))
    audit(db, a.handle, "admin.idea_status", f"{iid} {b.status}"); db.commit()
    return _pub(db, r.value, a, staff=True)

class MergeIn(BaseModel): into: str = Field(min_length=3, max_length=40)

@router.get("/admin/ideas")
def admin_list(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    rows = sorted((r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS))), key=lambda v: (-len(v.get("voters", [])), -v["at"]))
    return {"items": [_pub(db, v, a, staff=True) for v in rows[:300]]}

@router.post("/admin/ideas/{iid}/merge")
def merge(iid: str, b: MergeIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if iid == b.into: raise HTTPException(400, "Pick a different idea")
    src, dst = db.get(M.KV, (NS, iid), with_for_update=True), db.get(M.KV, (NS, b.into), with_for_update=True)
    if not src or not dst or dst.value.get("status") == "merged": raise HTTPException(404, "No such idea")
    dst.value = {**dst.value, "voters": list(dict.fromkeys([*dst.value.get("voters", []), *src.value.get("voters", [])]))}
    src.value = {**src.value, "status": "merged", "mergedInto": b.into}
    db.add(M.Notice(user_id=src.value["by"], kind="system", title="Your idea was combined with a similar one", body=dst.value["title"][:200]))
    audit(db, a.handle, "admin.idea_merge", f"{iid} → {b.into}"); db.commit()
    return _pub(db, dst.value, a, staff=True)
