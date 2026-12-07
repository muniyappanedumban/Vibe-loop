"""R136 item 3 (features.accessRequests, OFF): a person asks for a feature; staff say yes or no. A yes is one AccessGrant in access.py, nothing of its own.
Each feature has a policy of what must be in place before one can ask. Every request is decided by a person, and adults-only features stay so: no
policy can switch either off.
  POST /me/access/requests {feature, mode, note?}   GET /me/access/requests   POST /me/access/requests/{id}/withdraw
  GET  /admin/access/requests?status&cursor         POST /admin/access/requests/{id}/decide {action: approve|reject, reason}   (never one's own)
  GET  /admin/access/policies                       PUT  /admin/access/policies/{feature}"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, ForeignKey, Index, String, select, text, tuple_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column
from . import models as M
from .access import ADULT_ONLY, AccessGrant, may_give
from .db import Base, get_db
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user
from .trust_models import DOC_KINDS, NEVER_NEEDED, TrustDoc, TrustSeal

router = APIRouter(tags=["access"])
NS, DAY = "access_policy", 86_400_000
WAIT = text("status = 'pending'")


class AccessRequest(Base):
    __tablename__ = "access_requests"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("aq"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    feature: Mapped[str] = mapped_column(String(60)); mode: Mapped[str] = mapped_column(String(5), default="both")
    note: Mapped[str] = mapped_column(String(300), default=""); status: Mapped[str] = mapped_column(String(10), default="pending")      # pending|approved|rejected|withdrawn
    reason: Mapped[str] = mapped_column(String(300), default=""); decided_by: Mapped[str | None] = mapped_column(String(40), nullable=True)      # never sent to the person
    sent_at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms); decided_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    __table_args__ = (Index("uq_access_requests_waiting", "user_id", "feature", unique=True, postgresql_where=WAIT, sqlite_where=WAIT),
                      Index("ix_access_requests_queue", "status", "sent_at", "id"))


def _on(db: Session, u: M.User):
    from .realtime import feature
    if not (feature(db, u, "access_v2") and feature(db, u, "accessRequests")): raise HTTPException(404, "Not found")

def asker(u: M.User = Depends(current_user), db: Session = Depends(get_db)) -> M.User: _on(db, u); return u
def staff(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)) -> M.User: _on(db, a); return a

def _known(feature: str) -> str:
    from .entitlements import keys
    if feature not in keys(): raise HTTPException(404, "Unknown feature")
    return feature


class Policy(BaseModel):
    verification: bool = False; mobile: bool = False                           # a live RealMark seal; a confirmed number
    documents: list[str] = Field(default_factory=list, max_length=5)           # accepted kinds (trust_docs)
    admin_approval: bool = False; valid_days: int | None = Field(default=None, ge=1, le=3650)      # only an owner or admin decides; None = no end
    renew: Literal["none", "ask"] = "ask"                                     # may they ask again when it ends

def policy(db: Session, feature: str) -> Policy:
    r = db.get(M.KV, (NS, feature)); return Policy(**((r.value if r else None) or {}))

def _pj(db: Session, f: str) -> dict: return {"feature": f, **policy(db, f).model_dump(), "manual_review": True, "adults_only": f in ADULT_ONLY, "pinned": ["manual_review", "adults_only"]}


def missing(db: Session, u: M.User, feature: str) -> list[str]:
    """What this person still needs before the request can be sent, and again before it is approved."""
    from .adult import is_known_adult
    p = policy(db, feature); now = M.now_ms(); out = []
    if feature in ADULT_ONLY and not is_known_adult(u): out.append("adult")
    if p.mobile and not __import__("app.phone_accounts", fromlist=["has_mobile"]).has_mobile(db, u): out.append("mobile")
    if p.verification and not db.scalar(select(TrustSeal.user_id).where(TrustSeal.user_id == u.id, TrustSeal.type == "realmark", TrustSeal.status == "active",
                                                                       (TrustSeal.until.is_(None)) | (TrustSeal.until > now))): out.append("verification")
    if p.documents:
        have = set(db.scalars(select(TrustDoc.kind).where(TrustDoc.user_id == u.id, TrustDoc.status == "accepted", (TrustDoc.valid_until.is_(None)) | (TrustDoc.valid_until > now))))
        out += [f"document:{k}" for k in p.documents if k not in have]
    return out

def _ended(db: Session, r: AccessRequest) -> bool:
    """Has what was given for this request ended (or been taken back)?"""
    return not db.scalar(select(AccessGrant.id).where(AccessGrant.subject == "user", AccessGrant.subject_id == r.user_id, AccessGrant.feature == r.feature, AccessGrant.revoked_at.is_(None),
                                                      (AccessGrant.end_at.is_(None)) | (AccessGrant.end_at > M.now_ms())).limit(1))

def _can_again(db: Session, r: AccessRequest) -> bool:
    if r.status == "pending": return False
    return r.status != "approved" or (_ended(db, r) and policy(db, r.feature).renew == "ask")

def _json(db: Session, r: AccessRequest) -> dict:
    return {"id": r.id, "feature": r.feature, "mode": r.mode, "note": r.note, "status": r.status, "reason": r.reason or None, "sentAt": r.sent_at, "decidedAt": r.decided_at, "canResubmit": _can_again(db, r)}


class AskIn(BaseModel):
    feature: str = Field(min_length=2, max_length=60); mode: Literal["glow", "hush", "both"] = "both"; note: str = Field(default="", max_length=300)

@router.post("/me/access/requests")
def ask(b: AskIn, u: M.User = Depends(asker), _: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    f = _known(b.feature)
    if (m := missing(db, u, f)): raise HTTPException(409, {"code": "not_ready", "missing": m, "message": "Some checks come first"})
    last = db.scalar(select(AccessRequest).where(AccessRequest.user_id == u.id, AccessRequest.feature == f).order_by(AccessRequest.sent_at.desc(), AccessRequest.id.desc()).limit(1))
    if last and not _can_again(db, last): raise HTTPException(409, "Your request is already waiting" if last.status == "pending" else "You have this already")
    r = AccessRequest(user_id=u.id, feature=f, mode=b.mode, note=b.note.strip()); db.add(r)
    try: db.flush()
    except IntegrityError: db.rollback(); raise HTTPException(409, "Your request is already waiting")
    db.commit(); return _json(db, r)

@router.get("/me/access/requests")
def mine(u: M.User = Depends(asker), db: Session = Depends(get_db)):
    return [_json(db, r) for r in db.scalars(select(AccessRequest).where(AccessRequest.user_id == u.id).order_by(AccessRequest.sent_at.desc(), AccessRequest.id.desc()).limit(100))]

@router.post("/me/access/requests/{rid}/withdraw")
def withdraw(rid: str, u: M.User = Depends(asker), db: Session = Depends(get_db)):
    r = db.get(AccessRequest, rid[:40], with_for_update=True)
    if not r or r.user_id != u.id: raise HTTPException(404, "Not found")
    if r.status != "pending": raise HTTPException(409, f"Already {r.status}")
    r.status, r.decided_at = "withdrawn", M.now_ms(); db.commit(); return _json(db, r)


@router.get("/admin/access/requests")
def queue(status: Literal["pending", "approved", "rejected", "withdrawn"] = "pending", cursor: str = Query("", max_length=60), a: M.User = Depends(staff), db: Session = Depends(get_db)):
    R = AccessRequest; q = select(R, M.User).join(M.User, M.User.id == R.user_id).where(R.status == status)
    at, _, i = cursor.partition("_")
    if at.isdigit() and len(at) < 16: q = q.where(tuple_(R.sent_at, R.id) > (int(at), i))
    rows = db.execute(q.order_by(R.sent_at, R.id).limit(31)).all(); more = len(rows) > 30; rows = rows[:30]      # few: each row's checks are looked up
    return {"items": [{**_json(db, r), "user": {"id": u.id, "handle": u.handle}, "missing": missing(db, u, r.feature), "own": u.id == a.id} for r, u in rows],
            "next": f"{rows[-1][0].sent_at}_{rows[-1][0].id}" if more else None}

class DecideIn(BaseModel): action: Literal["approve", "reject"]; reason: str = Field(min_length=5, max_length=300)

@router.post("/admin/access/requests/{rid}/decide")
def decide(rid: str, b: DecideIn, req: Request, a: M.User = Depends(staff), db: Session = Depends(get_db)):
    r = db.get(AccessRequest, rid[:40], with_for_update=True)
    if not r: raise HTTPException(404, "Not found")
    if r.user_id == a.id: raise HTTPException(403, "Somebody else has to decide your own request")
    if r.status != "pending": raise HTTPException(409, f"Already {r.status}")
    p = policy(db, r.feature); u = db.get(M.User, r.user_id); now = M.now_ms(); why = b.reason.strip()
    if p.admin_approval and a.role not in ("owner", "super_admin", "admin"): raise HTTPException(403, "Only an owner or admin decides this one")
    if b.action == "approve":
        may_give(db, a, r.feature, "free", req)
        if u.suspended or (u.settings or {}).get("deletedAt"): raise HTTPException(409, "This account is closed or suspended")
        if (m := missing(db, u, r.feature)): raise HTTPException(409, {"code": "not_ready", "missing": m, "message": "Their checks aren't complete any more"})
        db.add(AccessGrant(subject="user", subject_id=u.id, feature=r.feature, mode=r.mode, model="free", start_at=now, end_at=now + p.valid_days * DAY if p.valid_days else None,
                           reason=f"request {r.id}: {why}"[:300], by_admin=a.id))
    r.status, r.reason, r.decided_by, r.decided_at = ("approved" if b.action == "approve" else "rejected"), why, a.id, now
    db.add(M.Notice(user_id=u.id, kind="account", title="Your access request was approved" if b.action == "approve" else "Your access request was not approved", body=why))
    audit(db, a.handle, f"access.request_{b.action}", f"{r.id} {u.id} {r.feature} {why[:120]}"); db.commit(); return _json(db, r)

@router.get("/admin/access/policies")
def policies(a: M.User = Depends(staff), db: Session = Depends(get_db)):
    from .entitlements import keys
    return [_pj(db, f) for f in sorted(keys())]

class PolicyIn(Policy): reason: str = Field(min_length=5, max_length=300)

@router.put("/admin/access/policies/{feature}")
def put_policy(feature: str, b: PolicyIn, a: M.User = Depends(staff), db: Session = Depends(get_db)):
    f = _known(feature); bad = [k for k in b.documents if k not in DOC_KINDS or k in NEVER_NEEDED]
    if bad: raise HTTPException(400, "Can't be asked for: " + ", ".join(bad)[:200])      # R128: GST and Udyam are never needed
    from .kvutil import kv_lock
    r = kv_lock(db, NS, f, {}); old = r.value; r.value = b.model_dump(exclude={"reason"})
    audit(db, a.handle, "access.policy", f"{f} {old} -> {r.value} {b.reason.strip()}"[:300]); db.commit(); return _pj(db, f)
