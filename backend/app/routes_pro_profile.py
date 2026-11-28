"""Professional profile (HGV2-03, vlq #153; V2 spec §01/§15/§17): headline, skills, experience, education, portfolio,
open-to-work and an explicit opt-in before anyone can apply to jobs. Verification is evidence-based, reviewed by staff,
never bought. Kept apart from the social profile: a separate kv record (ns "pro_profile"), separate visibility.

  GET/PUT /me/pro-profile                     own profile (adults only — hiring is 18+, owner decision 16)
  DELETE  /me/pro-profile                     remove it (and any pending verification)
  GET     /users/{handle}/pro-profile         others: respects visibility (public | connections | private) and blocks
  POST    /me/pro-profile/verify              {kind: work_email|document|portfolio, note, evidence: [own /media/ urls]}
  GET     /admin/pro-verifications?status=    staff queue (perm "moderation")
  POST    /admin/pro-verifications/{uid}      {decision: verified|rejected, note}
can_apply(db, u) is the gate the hiring module (#170) must use: adult + profile exists + jobApplicationsOptIn.
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .perms import perm
from .ratelimit import enforce, client_ip

router = APIRouter()
NS, VNS = "pro_profile", "pro_verify"
URL = r"^https://[^\s<>\"']{3,300}$"


class Exp(BaseModel):
    title: str = Field(min_length=1, max_length=100); org: str = Field(default="", max_length=120)
    start: str = Field(pattern=r"^\d{4}-\d{2}$"); end: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}$")
    current: bool = False; description: str = Field(default="", max_length=1000); location: str = Field(default="", max_length=80)

class Edu(BaseModel):
    school: str = Field(min_length=1, max_length=120); degree: str = Field(default="", max_length=120)
    start: str | None = Field(default=None, pattern=r"^\d{4}$"); end: str | None = Field(default=None, pattern=r"^\d{4}$")

class Item(BaseModel):
    title: str = Field(min_length=1, max_length=100); url: str | None = Field(default=None, pattern=URL)
    mediaUrl: str | None = Field(default=None, pattern=r"^/media/[\w.-]+$"); description: str = Field(default="", max_length=500)

class ProIn(BaseModel):
    headline: str = Field(default="", max_length=120); about: str = Field(default="", max_length=2000)
    skills: list[str] = Field(default_factory=list, max_length=50); experience: list[Exp] = Field(default_factory=list, max_length=30)
    education: list[Edu] = Field(default_factory=list, max_length=15); portfolio: list[Item] = Field(default_factory=list, max_length=30)
    location: str = Field(default="", max_length=80); workModes: list[str] = Field(default_factory=list, max_length=3)
    openToWork: bool = False; jobApplicationsOptIn: bool = False
    visibility: str = Field(default="public", pattern="^(public|connections|private)$")


def _ua(db: Session, path: str, u: M.User | None = None):
    from .user_app import setting
    return setting(db, path, u)

def _available(db: Session, u: M.User) -> bool:
    """Regional availability: access.proProfiles resolved for this user's state/zone (admin sets it per region)."""
    return bool(_ua(db, "access.proProfiles", u))

def _adult(u: M.User) -> bool:
    from .routes_trust import is_teen
    return not is_teen(u)

def get(db: Session, uid: str) -> dict | None:
    r = db.get(M.KV, (NS, uid)); return dict(r.value) if r else None

def can_apply(db: Session, u: M.User) -> bool:
    p = get(db, u.id)
    return bool(p and p.get("jobApplicationsOptIn") and _adult(u) and not u.suspended)

def _verification(db: Session, uid: str) -> dict | None:
    r = db.get(M.KV, (VNS, uid)); return dict(r.value) if r else None

def _out(db: Session, u: M.User, p: dict, own: bool) -> dict:
    v = _verification(db, u.id) or {}
    out = {**p, "handle": u.handle, "name": u.name, "verified": v.get("status") == "verified", "verifiedKind": v.get("kind") if v.get("status") == "verified" else None}
    if own: out["verification"] = {k: v.get(k) for k in ("status", "kind", "at", "decidedAt", "note")} if v else None
    else: out.pop("jobApplicationsOptIn", None)
    return out


@router.get("/me/pro-profile")
def my_profile(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = get(db, u.id)
    return {"exists": bool(p), "eligible": _adult(u), "profile": _out(db, u, p, True) if p else None}

@router.put("/me/pro-profile")
def put_profile(b: ProIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _adult(u): raise HTTPException(403, "Professional profiles are for adults (18+)")
    if u.suspended: raise HTTPException(403, "Not available while the account is restricted")
    if not _available(db, u): raise HTTPException(403, "Professional profiles aren't available in your area yet")
    skills = []
    for s in b.skills:
        s = " ".join(s.split())[:40]
        if s and s.lower() not in {x.lower() for x in skills}: skills.append(s)
    if any(w not in ("onsite", "remote", "hybrid") for w in b.workModes): raise HTTPException(400, "workModes: onsite, remote or hybrid")
    from .routes_uploads import media_for
    for it in b.portfolio:
        if it.mediaUrl:
            mf = media_for(db, it.mediaUrl)
            if not mf or mf.owner_id != u.id: raise HTTPException(400, "Portfolio files must be your own uploads")
    for e in b.experience:
        if e.end and e.end < e.start: raise HTTPException(400, f"'{e.title}': end is before start")
    val = {**b.model_dump(), "skills": skills, "updatedAt": M.now_ms()}
    from .kvutil import kv_lock
    r = kv_lock(db, NS, u.id, {"createdAt": M.now_ms()})   # race-safe: parallel first saves can't collide on the key
    # Publication approval (admin switch): every save goes back to staff review before others can see it.
    pub = "pending" if _ua(db, "safety.proPublishApproval") else "published"
    r.value = {**val, "publication": pub, "createdAt": (r.value or {}).get("createdAt") or M.now_ms()}
    audit(db, u.handle, "pro_profile.save", f"skills={len(skills)} exp={len(b.experience)} optIn={b.jobApplicationsOptIn} vis={b.visibility}"); db.commit()
    return my_profile(u, db)

@router.delete("/me/pro-profile")
def delete_profile(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    for ns in (NS, VNS):
        r = db.get(M.KV, (ns, u.id))
        if r: db.delete(r)
    audit(db, u.handle, "pro_profile.delete", ""); db.commit()
    return {"exists": False}


@router.get("/users/{handle}/pro-profile")
def view_profile(handle: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .v2common import find_by_handle
    from .routes_feed import blocked_ids
    t = find_by_handle(db, handle)
    nf = HTTPException(404, "No professional profile")
    if not t or t.suspended or (t.settings or {}).get("deletedAt") or t.id in blocked_ids(db, u): raise nf
    p = get(db, t.id)
    if not p: raise nf
    if t.id != u.id:
        if p.get("publication", "published") != "published": raise nf   # waiting for (or refused) staff approval
        vis = p.get("visibility", "public")
        if vis == "private": raise nf
        if vis == "connections":
            follows = lambda a, b: db.scalar(select(M.Edge.user_id).where(M.Edge.user_id == a, M.Edge.target == b, M.Edge.kind == "follow").limit(1)) is not None
            if not (follows(u.id, t.id) and follows(t.id, u.id)): raise nf
    return _out(db, t, p, t.id == u.id)


class VerifyIn(BaseModel):
    kind: str = Field(pattern="^(work_email|document|portfolio)$"); note: str = Field(min_length=10, max_length=1000)
    evidence: list[str] = Field(default_factory=list, max_length=5)

@router.post("/me/pro-profile/verify")
def request_verification(b: VerifyIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    enforce("appeal", "proverify:" + u.id, client_ip(req))
    if not get(db, u.id): raise HTTPException(400, "Create your professional profile first")
    v = _verification(db, u.id)
    if v and v.get("status") == "pending": raise HTTPException(409, "A verification request is already being reviewed")
    from .routes_uploads import media_for
    for url in b.evidence:
        mf = media_for(db, url)
        if not url.startswith("/media/") or not mf or mf.owner_id != u.id: raise HTTPException(400, "Evidence must be your own uploads")
        if mf.public: raise HTTPException(400, "Evidence must be a private upload (not used in a post)")
    val = {"status": "pending", "kind": b.kind, "note": b.note, "evidence": b.evidence, "at": M.now_ms(), "decidedAt": None, "decidedBy": None}
    from .kvutil import kv_put
    kv_put(db, VNS, u.id, val)
    audit(db, u.handle, "pro_profile.verify_request", b.kind); db.commit()
    return my_profile(u, db)


@router.get("/admin/pro-verifications")
def admin_queue(status: str = "pending", a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    rows = db.scalars(select(M.KV).where(M.KV.ns == VNS)).all()
    items = []
    for r in rows:
        v = r.value or {}
        if status != "all" and v.get("status") != status: continue
        t = db.get(M.User, r.key); p = get(db, r.key) or {}
        if not t: continue
        items.append({"userId": t.id, "handle": t.handle, "name": t.name, "headline": p.get("headline"), "skills": p.get("skills", [])[:10], **v})
    return {"items": sorted(items, key=lambda x: x.get("at") or 0)}

class DecideIn(BaseModel):
    decision: str = Field(pattern="^(verified|rejected)$"); note: str = Field(min_length=3, max_length=500)

@router.post("/admin/pro-verifications/{uid}")
def admin_decide(uid: str, b: DecideIn, a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    r = db.get(M.KV, (VNS, uid), with_for_update=True)
    if not r or (r.value or {}).get("status") != "pending": raise HTTPException(404, "No pending request")
    if uid == a.id: raise HTTPException(403, "You can't decide your own verification")
    r.value = {**r.value, "status": b.decision, "decidedAt": M.now_ms(), "decidedBy": a.handle, "note": b.note}
    db.add(M.Notice(user_id=uid, kind="system", title="Professional profile " + ("verified" if b.decision == "verified" else "not verified"),
                    body=b.note if b.decision == "rejected" else "Your professional profile now shows a verified badge."))
    t = db.get(M.User, uid)
    audit(db, a.handle, "admin.pro_verify", f"{t.handle if t else uid} {b.decision} · {b.note[:120]}"); db.commit()
    return {"userId": uid, "status": b.decision}


@router.get("/admin/pro-publications")
def pub_queue(a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    rows = db.scalars(select(M.KV).where(M.KV.ns == NS)).all()
    out = []
    for r in rows:
        v = r.value or {}
        if v.get("publication") == "pending":
            t = db.get(M.User, r.key)
            out.append({"userId": r.key, "handle": t.handle if t else None, "headline": v.get("headline"), "updatedAt": v.get("updatedAt")})
    return {"items": sorted(out, key=lambda x: x.get("updatedAt") or 0)}


class PubIn(BaseModel):
    decision: str = Field(pattern="^(published|rejected)$"); note: str = Field(min_length=3, max_length=300)


@router.post("/admin/pro-publications/{uid}")
def pub_decide(uid: str, b: PubIn, a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    if not db.get(M.KV, (NS, uid)): raise HTTPException(404, "No professional profile")
    r = kv_lock(db, NS, uid)
    if (r.value or {}).get("publication") != "pending": raise HTTPException(409, "Not waiting for approval")
    r.value = {**r.value, "publication": b.decision, "publicationNote": b.note, "publicationBy": a.handle, "publicationAt": M.now_ms()}
    audit(db, a.handle, "pro_profile.publication", f"{uid} {b.decision} · {b.note}"); db.commit()
    return {"userId": uid, "publication": b.decision}
