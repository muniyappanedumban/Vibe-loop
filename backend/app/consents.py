"""ENT-11 consent and notice records (DPDP Act s.6: consent must be free, specific, informed, and provable; withdrawal as
easy as giving it). Append-only history: every accept/withdraw is a new row.
  GET  /legal/versions                    public: current version of each document
  GET  /me/consents                       my current state per document + which need re-consent (version changed)
  POST /me/consents                       {document, version, accepted} — version must be the current one
  GET  /me/consents/history               features.consentHistory (OFF): every accept and withdraw of mine, newest first, with dates
  GET  /admin/privacy/consents?userId=    privacy perm: a user's full history
  GET  /admin/privacy/consents/stats      privacy perm: accepted count per document/version
  PUT  /admin/legal/versions              privacy perm, audited: publish new versions (users are asked again)
Documents: terms, privacy (required for the service), marketing (optional; campaigns can respect it), voice (optional;
EM-09-048 — only listed while features.saathiVoice is on; see voice_consent.py), face (optional; owner 26 Dec: my own avatar from
my own photo, my_avatar.py — listed for adults while features.myAvatar is on, and as long as it was given, so it can always be taken back;
taking it back deletes the avatar that came from it, and the drawn pictures kept of it)."""
import hashlib
from fastapi import APIRouter, Depends, HTTPException, Request, Query
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, Boolean, select, func
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .security import audit, current_user_any
from .perms import perm
from .config_resolver import BASE
from .feature_registry import META

router = APIRouter()
BASE["features"].setdefault("consentHistory", False); META["consentHistory"] = ("core", "vibeloop8", "normal", [])      # 26 Dec UX gap 13: every version I accepted, not only the latest
PRIV = perm("privacy")
DOCS = ("terms", "privacy", "marketing", "voice", "face")
REQUIRED = ("terms", "privacy")
DEFAULT_VERSIONS = {"terms": "2026-11-01", "privacy": "2026-11-01", "marketing": "2026-11-01", "voice": "2026-11-28", "face": "2026-12-26b"}      # b: the words now also name the drawn pictures kept after a second yes (avatar_use.py)


class ConsentRecord(Base):
    __tablename__ = "consent_records"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(40), index=True); document: Mapped[str] = mapped_column(String(16))
    version: Mapped[str] = mapped_column(String(20)); accepted: Mapped[bool] = mapped_column(Boolean)
    ip_hash: Mapped[str] = mapped_column(String(16), default=""); user_agent: Mapped[str] = mapped_column(String(120), default="")
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms, index=True)


def versions(db: Session) -> dict:
    r = db.get(M.KV, ("legal", "versions")); return {**DEFAULT_VERSIONS, **((r.value if r else None) or {})}

def state(db: Session, uid: str) -> dict:
    v = versions(db); out = {}
    for d in DOCS:
        last = db.scalar(select(ConsentRecord).where(ConsentRecord.user_id == uid, ConsentRecord.document == d).order_by(ConsentRecord.id.desc()).limit(1))
        cur = bool(last and last.accepted and last.version == v[d])
        out[d] = {"current": v[d], "acceptedVersion": last.version if last and last.accepted else None, "accepted": cur,
                  "needsConsent": d in REQUIRED and not cur, "at": last.at if last else None}
    return out

def marketing_ok(db: Session, uids: set[str]) -> set[str]:
    """Who, among these accounts, currently agrees to marketing (latest record accepted, at the current version).
    Notification campaigns send only to them (DPDP s.6: consent must be specific; marketing is optional)."""
    if not uids: return set()
    cur = versions(db)["marketing"]
    last = select(ConsentRecord.user_id, func.max(ConsentRecord.id).label("mid")).where(ConsentRecord.document == "marketing", ConsentRecord.user_id.in_(uids)) \
        .group_by(ConsentRecord.user_id).subquery()
    return set(db.scalars(select(ConsentRecord.user_id).join(last, ConsentRecord.id == last.c.mid).where(ConsentRecord.accepted.is_(True), ConsentRecord.version == cur)))

def history(db: Session, uid: str) -> list[dict]:
    return [{"document": r.document, "version": r.version, "accepted": r.accepted, "at": r.at}
            for r in db.scalars(select(ConsentRecord).where(ConsentRecord.user_id == uid).order_by(ConsentRecord.id))]

@router.get("/legal/versions")
def get_versions(db: Session = Depends(get_db)): return versions(db)

def face_open(db: Session, u: M.User) -> bool:
    from .adult import is_known_adult
    from .realtime import feature
    return feature(db, u, "myAvatar") and is_known_adult(u)

@router.get("/me/consents")
def my_consents(u: M.User = Depends(current_user_any), db: Session = Depends(get_db)):
    s = state(db, u.id)
    from .voice_consent import switch_on
    if not switch_on(db, u): s.pop("voice", None)
    if not s["face"]["acceptedVersion"] and not face_open(db, u): s.pop("face")
    return {"documents": s, "needsConsent": [d for d, x in s.items() if x["needsConsent"]]}

@router.get("/me/consents/history")
def my_history(u: M.User = Depends(current_user_any), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "consentHistory"): raise HTTPException(404, "Not available")
    from .voice_consent import switch_on
    voice = switch_on(db, u)
    rows = db.scalars(select(ConsentRecord).where(ConsentRecord.user_id == u.id).order_by(ConsentRecord.id.desc()).limit(500)).all()
    return {"items": [{"document": r.document, "version": r.version, "accepted": r.accepted, "at": r.at} for r in rows if voice or r.document != "voice"]}

class ConsentIn(BaseModel):
    document: str = Field(pattern="^(" + "|".join(DOCS) + ")$"); version: str = Field(min_length=1, max_length=20); accepted: bool

@router.post("/me/consents")
def give(b: ConsentIn, req: Request, u: M.User = Depends(current_user_any), db: Session = Depends(get_db)):
    from .voice_consent import switch_on
    if b.document == "voice" and not switch_on(db, u): raise HTTPException(404, "Voice help isn't available")
    if b.document == "face":
        from .my_avatar import one_at_a_time, withdrawn
        one_at_a_time(db, u.id)      # an avatar being kept right now waits, and then sees the answer
    if b.document == "face" and b.accepted and not face_open(db, u): raise HTTPException(404, "Your own avatar isn't available")
    if b.version != versions(db)[b.document] and not (b.document == "face" and not b.accepted): raise HTTPException(409, "That isn't the current version — reload and read the latest")
    from .ratelimit import client_ip
    ip = client_ip(req); iph = hashlib.sha256(f"consent:{ip}".encode()).hexdigest()[:16] if ip else ""
    db.add(ConsentRecord(user_id=u.id, document=b.document, version=b.version, accepted=b.accepted, ip_hash=iph, user_agent=(req.headers.get("user-agent") or "")[:120]))
    gone = withdrawn(db, u.id) if b.document == "face" and not b.accepted else []
    audit(db, u.handle, "consent.accept" if b.accepted else "consent.withdraw", f"{b.document} {b.version}"); db.commit()
    if gone:
        from .avatar_use import _erase
        _erase(db, gone)
    return my_consents(u, db)

@router.get("/admin/privacy/consents")
def admin_user(userId: str = Query(..., max_length=40), a: M.User = Depends(PRIV), db: Session = Depends(get_db)):
    if not db.get(M.User, userId): raise HTTPException(404, "User not found")
    return {"userId": userId, "state": state(db, userId), "history": history(db, userId)}

@router.get("/admin/privacy/consents/stats")
def stats(a: M.User = Depends(PRIV), db: Session = Depends(get_db)):
    rows = db.execute(select(ConsentRecord.document, ConsentRecord.version, ConsentRecord.accepted, func.count(func.distinct(ConsentRecord.user_id)))
                      .group_by(ConsentRecord.document, ConsentRecord.version, ConsentRecord.accepted)).all()
    return {"versions": versions(db), "rows": [{"document": d, "version": v, "accepted": acc, "users": n} for d, v, acc, n in rows]}

@router.put("/admin/legal/versions")
def put_versions(b: dict, a: M.User = Depends(PRIV), db: Session = Depends(get_db)):
    v = versions(db)
    for k, x in b.items():
        if k not in DOCS: raise HTTPException(400, f"Unknown document: {k}")
        if not isinstance(x, str) or not 1 <= len(x) <= 20: raise HTTPException(400, f"{k}: version is 1–20 characters")
        v[k] = x
    db.merge(M.KV(ns="legal", key="versions", value=v)); audit(db, a.handle, "legal.versions", str(b)); db.commit(); return v
