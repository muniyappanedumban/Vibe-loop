"""Lawful-request desk (owner 12 Dec, line agreed with vibeloop1): the ONLY way staff may look up where a person is or who they are
for a safety case is through a request from a court or the police, logged here, approved by a SECOND security admin, released as a
fixed list of fields, and audited at every step. There is no phone-number location lookup anywhere in VibeLoop and none is added
here: VibeLoop holds no live location (Safe Arrival / SOS sharing is the person's own, opt-in, and goes to people they chose).

features.lawfulRequestDesk OFF. KV ns "lawful" key = request id:
  {id, at, by, authority, reference, basis, uid, fields, reason, status: logged|approved|released|refused|withdrawn, approvedBy, approvedAt,
   releasedAt, releasedFields, refusedBy, note}
Fields that may be released (RELEASABLE); anything else is refused at log time. Never: message or call content (encrypted; the server
cannot read it), passwords, payment card data, exact live location (not held).
  POST   /admin/lawful                 log (security perm; the logger cannot approve their own request)
  POST   /admin/lawful/{id}/approve    second security admin, step-up (admin_change scope); then
  POST   /admin/lawful/{id}/release    by the approver or the logger, after approval: returns the fields and writes releasedFields
  POST   /admin/lawful/{id}/refuse · /withdraw
  GET    /admin/lawful?status=         list (no released data in the list) · GET /admin/lawful/{id}
A release notice is kept in the audit (who, what fields, which request). The person is NOT told (a lawful request may forbid it);
the owner and security admins get a Notice on every release."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .kvutil import kv_lock
from .perms import perm
from .security import audit
from .stepup import require_step_up

BASE["features"].setdefault("lawfulRequestDesk", False)
from .feature_registry import META
META["lawfulRequestDesk"] = ("trust", "safety", "high", [])
router = APIRouter(tags=["lawful"])
NS = "lawful"
RELEASABLE = {"accountId": "account id and handle", "displayName": "display name", "emailOnFile": "e-mail address on file", "phoneOnFile": "phone number on file (as given by the person)",
              "profileState": "State and town from the profile (self-declared)", "createdAt": "account creation time", "lastSeenAt": "last time the app was open (if the person shows it)",
              "accountStanding": "account standing and open reports", "publicPosts": "ids of public posts (content is public anyway)"}
NEVER = "Never released: message or call content (end-to-end encrypted, the server cannot read it), passwords, card data, live location (VibeLoop does not hold it)."
SEC = perm("security")

def on(db: Session) -> bool:
    from .realtime import feature
    return bool(feature(db, None, "lawfulRequestDesk"))

def _need_on(db):
    if not on(db): raise HTTPException(404, "The lawful-request desk is off")

def _get(db: Session, rid: str) -> M.KV:
    r = kv_lock(db, NS, rid, None)
    if not r.value: raise HTTPException(404, "No such request")
    return r

class LogIn(BaseModel):
    authority: str = Field(min_length=3, max_length=120)          # "Cyber Crime Police Station, Dharmapuri" / "Hon'ble Court of ..."
    reference: str = Field(min_length=3, max_length=80)           # the order / notice number
    basis: str = Field(min_length=3, max_length=200)              # section cited, e.g. "s.94 BNSS notice dated ..."
    uid: str = Field(min_length=1, max_length=40)
    fields: list[str] = Field(min_length=1, max_length=9)
    reason: str = Field(min_length=10, max_length=600)

@router.get("/admin/lawful/fields")
def fields(db: Session = Depends(get_db), _=Depends(SEC)):
    return {"releasable": RELEASABLE, "never": NEVER, "on": on(db)}

@router.post("/admin/lawful")
def log(b: LogIn, db: Session = Depends(get_db), a: M.User = Depends(SEC)):
    _need_on(db)
    bad = [f for f in b.fields if f not in RELEASABLE]
    if bad: raise HTTPException(422, f"Not releasable: {', '.join(bad)}. {NEVER}")
    if not db.get(M.User, b.uid): raise HTTPException(404, "No such person")
    rid = M.nid("lr"); v = {"id": rid, "at": M.now_ms(), "by": a.id, "byHandle": a.handle, "authority": b.authority, "reference": b.reference, "basis": b.basis, "uid": b.uid,
                           "fields": sorted(set(b.fields)), "reason": b.reason, "status": "logged"}
    db.add(M.KV(ns=NS, key=rid, value=v)); audit(db, a.handle, "lawful.log", f"{rid} {b.authority} {b.reference} uid={b.uid} fields={','.join(v['fields'])}"); db.commit()
    return v

def _view(v: dict) -> dict: return {k: x for k, x in v.items() if k != "released"}

@router.get("/admin/lawful")
def mine(status: str | None = Query(None, max_length=12), db: Session = Depends(get_db), _=Depends(SEC)):
    rows = [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS)) if r.value and (not status or r.value.get("status") == status)]
    return {"items": sorted((_view(v) for v in rows), key=lambda x: -x["at"])[:200], "never": NEVER}

@router.get("/admin/lawful/{rid}")
def one(rid: str, db: Session = Depends(get_db), a: M.User = Depends(SEC)):
    v = _get(db, rid).value; audit(db, a.handle, "lawful.read", rid); db.commit(); return _view(v)

@router.post("/admin/lawful/{rid}/approve")
def approve(rid: str, db: Session = Depends(get_db), a: M.User = Depends(SEC), _s=Depends(require_step_up("admin_change", always=True))):
    _need_on(db); r = _get(db, rid); v = dict(r.value)
    if v["status"] != "logged": raise HTTPException(409, f"Request is {v['status']}")
    if v["by"] == a.id: raise HTTPException(403, "A second security admin must approve; you logged this request")
    v.update(status="approved", approvedBy=a.id, approvedByHandle=a.handle, approvedAt=M.now_ms()); r.value = v
    audit(db, a.handle, "lawful.approve", rid); db.commit(); return _view(v)

def _collect(db: Session, u: M.User, fields: list[str]) -> dict:
    out = {}
    for f in fields:
        if f == "accountId": out[f] = {"id": u.id, "handle": u.handle}
        elif f == "displayName": out[f] = u.display_name
        elif f == "emailOnFile": out[f] = __import__("app.v2common", fromlist=["x"]).real_email(u.email) or None
        elif f == "phoneOnFile": out[f] = u.phone
        elif f == "profileState": out[f] = {"state": u.state, "town": getattr(u, "town", None)}
        elif f == "createdAt": out[f] = u.created_at
        elif f == "lastSeenAt": out[f] = getattr(u, "last_seen_at", None) if getattr(u, "last_seen_visible", True) else "hidden by the person"
        elif f == "accountStanding": out[f] = {"role": u.role, "deleted": bool((u.settings or {}).get("deletedAt")), "openReports": int(db.scalar(select(func.count()).select_from(M.Report).where(M.Report.target == f"user:{u.id}", M.Report.status == "open")) or 0)}
        elif f == "publicPosts": out[f] = [p.id for p in db.scalars(select(M.Post).where(M.Post.author_id == u.id).order_by(M.Post.created_at.desc()).limit(200))]
    return out

@router.post("/admin/lawful/{rid}/release")
def release(rid: str, db: Session = Depends(get_db), a: M.User = Depends(SEC), _s=Depends(require_step_up("admin_change", always=True))):
    _need_on(db); r = _get(db, rid); v = dict(r.value)
    if v["status"] != "approved": raise HTTPException(409, f"Request is {v['status']}; approval by a second admin comes first")
    if a.id not in (v["by"], v.get("approvedBy")): raise HTTPException(403, "Only the logger or the approver may release")
    u = db.get(M.User, v["uid"])
    if not u: raise HTTPException(404, "The person no longer exists")
    data = _collect(db, u, v["fields"])
    v.update(status="released", releasedAt=M.now_ms(), releasedBy=a.id, releasedFields=sorted(data)); r.value = v
    audit(db, a.handle, "lawful.release", f"{rid} uid={u.id} fields={','.join(sorted(data))}")
    for s in db.scalars(select(M.User).where(M.User.role.in_(("owner", "security_admin")))):
        db.add(M.Notice(user_id=s.id, kind="security", title="Lawful request released", body=f"{a.handle} released {len(data)} field(s) for {v['authority']} ({v['reference']}).", route="AdminLawful", params={"id": rid}))
    db.commit(); return {**_view(v), "data": data, "never": NEVER}

@router.post("/admin/lawful/{rid}/{act}")
def close(rid: str, act: Literal["refuse", "withdraw"], note: str = Query("", max_length=300), db: Session = Depends(get_db), a: M.User = Depends(SEC)):
    r = _get(db, rid); v = dict(r.value)
    if v["status"] in ("released", "refused", "withdrawn"): raise HTTPException(409, f"Request is {v['status']}")
    if act == "withdraw" and v["by"] != a.id: raise HTTPException(403, "Only the logger withdraws")
    v.update(status="refused" if act == "refuse" else "withdrawn", closedBy=a.id, closedAt=M.now_ms(), note=note); r.value = v
    audit(db, a.handle, f"lawful.{act}", rid); db.commit(); return _view(v)
