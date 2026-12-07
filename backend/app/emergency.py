"""R138 B: emergency info, kept by the person for a real emergency, and a break-glass opening by staff. features.emergency_info is OFF.

emergency_info: one row per person. Everything but the times is one crypto_store ciphertext (MultiFernet, MASTER_KEY, rotated by the R97
job; vibeloop1: no new env key). No ID document field. Never in admin search, exports, reports or analytics. The person reads, saves (consent
+ notice version) and hard-deletes it; account erasure deletes it.
Break-glass: a staff member asks (reason risk_to_life | missing_person | child_safety | medical_emergency, proof ref, note); a DIFFERENT
super admin or owner approves with step-up; then only the asker may view it, read-only, for 15 minutes, with step-up; every call is written
to emergency_access_log (append-only; on Postgres a trigger refuses UPDATE/DELETE). The person is told at the opening (who by role, when,
reason, minutes). Police requests are not here: they go through the Grievance / Nodal process."""
import json
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, Index, String, Text, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column
from . import models as M
from .db import Base, get_db
from .perms import perm
from .security import audit, current_user
from .stepup import require_step_up

router = APIRouter(tags=["emergency"])
STAFF = perm("users")
REASONS = ("risk_to_life", "missing_person", "child_safety", "medical_emergency")
VIEW_MS = 15 * 60_000
NOTICE_VERSION = "2026-12-03"


class EmergencyInfo(Base):
    __tablename__ = "emergency_info"
    user_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    data_enc: Mapped[str] = mapped_column(Text)
    consent_version: Mapped[str] = mapped_column(String(20)); consented_at: Mapped[int] = mapped_column(BigInteger); updated_at: Mapped[int] = mapped_column(BigInteger)


class EmergencyRequest(Base):
    __tablename__ = "emergency_requests"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("er"))
    user_id: Mapped[str] = mapped_column(String(40)); requester_id: Mapped[str] = mapped_column(String(40))
    reason: Mapped[str] = mapped_column(String(24)); proof_ref: Mapped[str] = mapped_column(String(120)); note: Mapped[str] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(10), default="pending")
    approver_id: Mapped[str | None] = mapped_column(String(40), nullable=True); decided_reason: Mapped[str | None] = mapped_column(String(300), nullable=True)
    requested_at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms); decided_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    approved_until: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    __table_args__ = (Index("ix_emergency_requests_status", "status", "requested_at"),
                      Index("uq_emergency_requests_pending", "user_id", "requester_id", unique=True, postgresql_where=text("status = 'pending'"), sqlite_where=text("status = 'pending'")))


class EmergencyAccessLog(Base):
    __tablename__ = "emergency_access_log"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("el"))
    request_id: Mapped[str] = mapped_column(String(40)); actor_id: Mapped[str] = mapped_column(String(40)); action: Mapped[str] = mapped_column(String(20))
    detail: Mapped[str] = mapped_column(String(300), default=""); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


def _on(db: Session, u: M.User | None):
    from .realtime import feature
    if not feature(db, u, "emergency_info"): raise HTTPException(404, "Not found")


def _senior(a: M.User):
    """The consent notice promises "two senior staff together": the one who asks and views is senior too, not only the one who approves."""
    if a.role not in ("super_admin", "owner"): raise HTTPException(403, "Only a super admin can ask for emergency info")


def _log(db: Session, rid: str, actor: str, action: str, detail: str = ""):
    db.add(EmergencyAccessLog(request_id=rid, actor_id=actor, action=action, detail=detail[:300]))


class Contact(BaseModel):
    name: str = Field(min_length=1, max_length=80); relation: str = Field(min_length=1, max_length=40); phone: str = Field(pattern=r"^\+?[0-9 ]{8,16}$")


class InfoIn(BaseModel):
    contacts: list[Contact] = Field(default_factory=list, max_length=2)
    bloodGroup: Literal["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"] | None = None
    medicalNotes: str | None = Field(default=None, max_length=300); city: str | None = Field(default=None, max_length=80)
    consent: bool = False; noticeVersion: str | None = None


def _read(r: EmergencyInfo) -> dict:
    from .crypto_store import decrypt
    return json.loads(decrypt(r.data_enc) or "{}")


def _json(r: EmergencyInfo) -> dict:
    d = _read(r)
    return {"contacts": d.get("contacts") or [], "bloodGroup": d.get("bloodGroup"), "medicalNotes": d.get("medicalNotes"), "city": d.get("city"),
            "consentVersion": r.consent_version, "updatedAt": r.updated_at}


@router.get("/me/emergency-info")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(EmergencyInfo, u.id)      # also while OFF: what is kept can always be seen and deleted
    if not r: raise HTTPException(404, "No emergency info")
    return _json(r)


@router.put("/me/emergency-info")
def save(b: InfoIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    if b.consent is not True or b.noticeVersion != NOTICE_VERSION: raise HTTPException(400, "Read the notice and agree to save emergency info")
    from .crypto_store import encrypt
    data = encrypt(json.dumps({"contacts": [c.model_dump() for c in b.contacts], "bloodGroup": b.bloodGroup,
                               "medicalNotes": (b.medicalNotes or "").strip() or None, "city": (b.city or "").strip() or None}))
    now = M.now_ms(); r = db.get(EmergencyInfo, u.id, with_for_update=True)
    if r: r.data_enc, r.consent_version, r.consented_at, r.updated_at = data, b.noticeVersion, now, now
    else: r = EmergencyInfo(user_id=u.id, data_enc=data, consent_version=b.noticeVersion, consented_at=now, updated_at=now); db.add(r)
    db.commit(); return _json(r)


@router.delete("/me/emergency-info")
def delete(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Hard delete (no copy is kept). Works also while the feature is OFF: the notice says "you can delete it at any time"."""
    if (r := db.get(EmergencyInfo, u.id)): db.delete(r); db.commit()
    return {"ok": True}


@router.get("/me/emergency-info/openings")
def openings(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Who opened it: one line per request, like the notice. Also while OFF and after the info is deleted. Never the info, the proof or a staff name."""
    rows = db.execute(select(EmergencyRequest, EmergencyAccessLog).join(EmergencyAccessLog, EmergencyAccessLog.request_id == EmergencyRequest.id)
                      .where(EmergencyRequest.user_id == u.id, EmergencyAccessLog.action == "view").order_by(EmergencyAccessLog.at)).all()
    out: dict[str, dict] = {}
    for r, l in rows:      # the first view counts, with the role held then
        out.setdefault(r.id, {"id": r.id, "by": l.detail or "staff", "reason": r.reason, "at": l.at, "minutes": VIEW_MS // 60_000})
    return {"items": list(out.values())[::-1]}


def export(db: Session, uid: str) -> dict | None:
    r = db.get(EmergencyInfo, uid)
    if not r: return None
    d = _read(r); return {**d, "readable": bool(d), "consentedAt": r.consented_at, "updatedAt": r.updated_at}


def erase(db: Session, uid: str):
    if (r := db.get(EmergencyInfo, uid)): db.delete(r)


# ---------------- break-glass ----------------
class AskIn(BaseModel):
    userShortId: str = Field(min_length=5, max_length=8); reason: Literal["risk_to_life", "missing_person", "child_safety", "medical_emergency"]
    proofRef: str = Field(min_length=3, max_length=120); note: str = Field(default="", max_length=300)


def _rj(r: EmergencyRequest, me: M.User, db: Session) -> dict:
    u = db.get(M.User, r.user_id); asker = db.get(M.User, r.requester_id)
    return {"id": r.id, "userShortId": u.short_id if u else None, "reason": r.reason, "proofRef": r.proof_ref, "note": r.note, "status": _status(r),
            "requestedBy": asker.role if asker else None, "requestedAt": r.requested_at, "decidedAt": r.decided_at, "approvedUntil": r.approved_until,
            "mine": r.requester_id == me.id, "canDecide": _status(r) == "pending" and r.requester_id != me.id and me.role in ("super_admin", "owner")}


def _status(r: EmergencyRequest) -> str:
    if r.status == "approved" and r.approved_until and r.approved_until < M.now_ms(): return "expired"      # approved, never opened in time; "viewed" stays viewed
    return r.status


@router.post("/admin/emergency/requests")
def ask(b: AskIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _on(db, a); _senior(a)
    from .short_id import find
    u = find(db, b.userShortId)
    if not u: raise HTTPException(404, "No account has this ID")
    if u.id == a.id: raise HTTPException(403, "Not for your own account")
    mine_ = db.scalars(select(EmergencyRequest).where(EmergencyRequest.user_id == u.id, EmergencyRequest.requester_id == a.id,
                                                      EmergencyRequest.status.in_(("pending", "approved", "viewed")))).all()
    if any(x.status == "pending" or (x.approved_until or 0) >= M.now_ms() for x in mine_): raise HTTPException(409, "You already have an open request for this person")
    r = EmergencyRequest(user_id=u.id, requester_id=a.id, reason=b.reason, proof_ref=b.proofRef.strip(), note=b.note.strip())
    db.add(r)
    try: db.flush()
    except IntegrityError: db.rollback(); raise HTTPException(409, "You already have an open request for this person")      # two at the same moment: the index decides
    _log(db, r.id, a.id, "request", b.reason); audit(db, a.handle, "emergency.request", f"{r.id} {b.reason}"); db.commit()
    return _rj(r, a, db)


@router.get("/admin/emergency/requests")
def list_(status: str | None = None, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _on(db, a)
    q = select(EmergencyRequest).order_by(EmergencyRequest.requested_at.desc()).limit(300)
    if a.role not in ("super_admin", "owner"): q = q.where(EmergencyRequest.requester_id == a.id)      # vibeloop5 LOW: only the asker's own, unless a decider
    rows = db.scalars(q).all()
    return {"items": [_rj(r, a, db) for r in rows if not status or _status(r) == status]}


class DecideIn(BaseModel): reason: str = Field(min_length=5, max_length=300)

@router.post("/admin/emergency/requests/{rid}/{action}")
def decide(rid: str, action: Literal["approve", "refuse"], b: DecideIn, a: M.User = Depends(STAFF), _s=Depends(require_step_up("admin_change")),
           db: Session = Depends(get_db)):
    _on(db, a)
    if a.role not in ("super_admin", "owner"): raise HTTPException(403, "A super admin decides emergency openings")
    r = db.get(EmergencyRequest, rid, with_for_update=True)
    if not r: raise HTTPException(404, "Request not found")
    if r.requester_id == a.id: raise HTTPException(403, "Somebody else has to decide your own request")
    if r.status != "pending": raise HTTPException(409, "Already decided")
    now = M.now_ms(); r.status = "approved" if action == "approve" else "refused"; r.approver_id, r.decided_reason, r.decided_at = a.id, b.reason.strip(), now
    if action == "approve": r.approved_until = now + VIEW_MS
    _log(db, rid, a.id, action, b.reason); audit(db, a.handle, f"emergency.{action}", f"{rid} {b.reason[:150]}"); db.commit()
    return _rj(r, a, db)


@router.get("/admin/emergency/requests/{rid}/view")
def view(rid: str, response: Response, a: M.User = Depends(STAFF), _s=Depends(require_step_up("admin_change")), db: Session = Depends(get_db)):
    _on(db, a); _senior(a)
    response.headers["Cache-Control"] = "no-store"
    r = db.get(EmergencyRequest, rid, with_for_update=True)
    if not r or r.requester_id != a.id: raise HTTPException(404, "Request not found")
    if r.status not in ("approved", "viewed"): raise HTTPException(403, "Not approved")
    if (r.approved_until or 0) < M.now_ms(): raise HTTPException(410, "The 15 minutes are over")
    info = db.get(EmergencyInfo, r.user_id)
    first = r.status == "approved"; r.status = "viewed"
    _log(db, rid, a.id, "view", a.role)
    if first:      # the person is told at the opening (not at the approval): who by role, when, why, for how many minutes
        db.add(M.Notice(user_id=r.user_id, kind="security", route="EmergencyInfo", title="Your emergency info was opened",
                        body=f"By VibeLoop staff ({a.role}) for {r.reason.replace('_', ' ')}, for up to 15 minutes."))
    audit(db, a.handle, "emergency.view", rid); db.commit()
    d = _read(info) if info else {}
    return {"contacts": d.get("contacts") or [], "bloodGroup": d.get("bloodGroup"), "medicalNotes": d.get("medicalNotes"), "city": d.get("city"),
            "watermark": f"{a.handle} · {rid} · {M.now_ms()}", "expiresAt": r.approved_until}
