"""RIGHTS-2 creator upload rights: declare → quarantine → review → approve, with takedown, appeal and repeat-infringer records.
Applies to creator sounds (source=original), which other people can reuse. When KV rights/settings.uploadReview is on
(default), POST /sounds needs a rights declaration and the sound starts `pending` (not listed, not attachable — not even
by its creator) until a rights reviewer approves it.
  declaration kinds: own_work | licensed | public_domain | permission. Licensed/permission need a licence/evidence; NonCommercial
  or NoDerivatives licences are refused up front (sounds are reused and trimmed on a commercial platform).
  review: approve → sound active · reject (reason) → sound hidden · takedown (reason, on an approved one) → hidden + strike
  appeal: the creator may appeal a reject/takedown once → back in the queue (APPEALED); approve restores and withdraws the strike
  repeat infringer: strikes = rights takedowns + Copyright Desk takedowns (copyright_notices). At strikeLimit (default 3)
  the account can't upload new sounds. Staff see strikes per creator.
Reuses: Sound Library (sounds), Copyright Desk (its takedowns count as strikes), rights reviewer role (perm `rights`)."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, Text, select, func
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .security import audit, current_user
from .perms import perm

router = APIRouter()
RIGHTS = perm("rights")
KINDS = ("own_work", "licensed", "public_domain", "permission")


class UploadDeclaration(Base):
    __tablename__ = "upload_declarations"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("udc"))
    sound_id: Mapped[str] = mapped_column(String(40), index=True); user_id: Mapped[str] = mapped_column(String(40), index=True)
    kind: Mapped[str] = mapped_column(String(16)); license_name: Mapped[str] = mapped_column(String(80), default="")
    evidence_ref: Mapped[str] = mapped_column(String(300), default=""); statement: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(16), default="PENDING_REVIEW", index=True)  # PENDING_REVIEW|APPROVED|REJECTED|TAKEN_DOWN|APPEALED
    reviewer: Mapped[str | None] = mapped_column(String(120), nullable=True); reason: Mapped[str] = mapped_column(String(300), default="")
    appeal: Mapped[str] = mapped_column(Text, default=""); appealed: Mapped[int] = mapped_column(Integer, default=0)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms, index=True); decided_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

class RightsStrike(Base):
    __tablename__ = "rights_strikes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(40), index=True); declaration_id: Mapped[str] = mapped_column(String(40), index=True)
    reason: Mapped[str] = mapped_column(String(300)); by: Mapped[str] = mapped_column(String(120))
    withdrawn: Mapped[int] = mapped_column(Integer, default=0); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


def settings(db: Session) -> dict:
    from .rights import settings as rs
    s = rs(db); return {"uploadReview": s.get("uploadReview", True), "strikeLimit": int(s.get("strikeLimit", 3))}

def strikes(db: Session, uid: str) -> int:
    n = db.scalar(select(func.count()).select_from(RightsStrike).where(RightsStrike.user_id == uid, RightsStrike.withdrawn == 0)) or 0
    from .routes_copyright import CopyrightNotice
    c = db.scalar(select(func.count()).select_from(CopyrightNotice).where(CopyrightNotice.author_id == uid, CopyrightNotice.status.in_(("taken_down", "countered")))) or 0
    return int(n) + int(c)

class DeclIn(BaseModel):
    kind: str = Field(pattern="^(" + "|".join(KINDS) + ")$"); licenseName: str = Field(default="", max_length=80)
    evidenceRef: str = Field(default="", max_length=300); statement: str = Field(min_length=10, max_length=2000); agree: bool

def check_declaration(db: Session, u: M.User, d: DeclIn | None):
    """Called by POST /sounds before the sound is created. Raises on a refused declaration."""
    s = settings(db)
    if not s["uploadReview"]: return
    if strikes(db, u.id) >= s["strikeLimit"]: raise HTTPException(403, "Your account can't add new sounds after repeated rights takedowns. You can appeal open decisions in Settings → Copyright.")
    if not d: raise HTTPException(400, "Tell us where this sound comes from (rights declaration) before sharing it")
    if not d.agree: raise HTTPException(400, "Confirm that you have the right to share this sound")
    if d.kind in ("licensed", "permission") and not (d.licenseName.strip() and (d.evidenceRef.strip() or d.kind == "licensed")): raise HTTPException(400, "Add the licence (and proof of permission)")
    from .rights import is_nc, is_nd
    if is_nc(d.licenseName): raise HTTPException(400, "NonCommercial licences (CC BY-NC) can't be shared on VibeLoop")
    if is_nd(d.licenseName): raise HTTPException(400, "NoDerivatives licences (CC BY-ND) can't be shared — sounds get trimmed and remixed")

def on_sound_created(db: Session, u: M.User, sound, d: DeclIn | None):
    if not settings(db)["uploadReview"]: return None
    sound.status = "pending"
    x = UploadDeclaration(sound_id=sound.id, user_id=u.id, kind=d.kind, license_name=d.licenseName.strip(), evidence_ref=d.evidenceRef.strip(), statement=d.statement.strip())
    db.add(x); audit(db, u.handle, "rights.declare", f"{x.id} sound {sound.id} {d.kind}"); return x

def dj(x: UploadDeclaration, db: Session, staff: bool = False) -> dict:
    from .models_sounds import Sound
    s = db.get(Sound, x.sound_id)
    d = {"id": x.id, "soundId": x.sound_id, "soundTitle": s.title if s else None, "soundStatus": s.status if s else None, "kind": x.kind,
         "licenseName": x.license_name, "evidenceRef": x.evidence_ref, "statement": x.statement, "status": x.status, "reason": x.reason,
         "appeal": x.appeal, "canAppeal": x.status in ("REJECTED", "TAKEN_DOWN") and not x.appealed, "at": x.at, "decidedAt": x.decided_at}
    if staff: d |= {"userId": x.user_id, "reviewer": x.reviewer, "strikes": strikes(db, x.user_id)}
    return d

def _set_sound(db: Session, sid: str, status: str):
    from .models_sounds import Sound
    s = db.get(Sound, sid)
    if s: s.status = status

def _notice(db, uid, title, body): db.add(M.Notice(user_id=uid, kind="copyright", title=title, body=body[:500], route="Copyright"))

@router.get("/me/rights/declarations")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(UploadDeclaration).where(UploadDeclaration.user_id == u.id).order_by(UploadDeclaration.at.desc()).limit(200))
    return {"strikes": strikes(db, u.id), "strikeLimit": settings(db)["strikeLimit"], "items": [dj(x, db) for x in rows]}

class AppealIn(BaseModel): statement: str = Field(min_length=10, max_length=2000)

@router.post("/me/rights/declarations/{did}/appeal")
def appeal(did: str, b: AppealIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    x = db.get(UploadDeclaration, did, with_for_update=True)
    if not x or x.user_id != u.id: raise HTTPException(404, "Not found")
    if x.status not in ("REJECTED", "TAKEN_DOWN") or x.appealed: raise HTTPException(409, "This decision can't be appealed")
    x.appeal, x.appealed, x.status = b.statement.strip(), 1, "APPEALED"
    audit(db, u.handle, "rights.appeal", x.id); db.commit(); return dj(x, db)

@router.get("/admin/rights/declarations")
def queue(status: str | None = Query("PENDING_REVIEW"), limit: int = Query(200, ge=1, le=1000), a: M.User = Depends(RIGHTS), db: Session = Depends(get_db)):
    q = select(UploadDeclaration).order_by(UploadDeclaration.at).limit(limit)
    if status == "open": q = q.where(UploadDeclaration.status.in_(("PENDING_REVIEW", "APPEALED")))
    elif status: q = q.where(UploadDeclaration.status == status)
    counts = dict(db.execute(select(UploadDeclaration.status, func.count()).group_by(UploadDeclaration.status)).all())
    return {"counts": counts, "items": [dj(x, db, True) for x in db.scalars(q)], "settings": settings(db)}

@router.get("/admin/rights/strikes")
def repeat_infringers(a: M.User = Depends(RIGHTS), db: Session = Depends(get_db)):
    from .routes_copyright import CopyrightNotice
    ids = set(db.scalars(select(RightsStrike.user_id).where(RightsStrike.withdrawn == 0)).all()) | set(db.scalars(select(CopyrightNotice.author_id).where(CopyrightNotice.status.in_(("taken_down", "countered")))).all())
    lim = settings(db)["strikeLimit"]; out = sorted(({"userId": i, "strikes": strikes(db, i)} for i in ids), key=lambda r: -r["strikes"])
    return {"strikeLimit": lim, "users": [{**r, "repeatInfringer": r["strikes"] >= lim} for r in out]}

class DecideIn(BaseModel): reason: str = Field(default="", max_length=300)

@router.post("/admin/rights/declarations/{did}/{action}")
def decide(did: str, action: str, b: DecideIn, a: M.User = Depends(RIGHTS), db: Session = Depends(get_db)):
    if action not in ("approve", "reject", "takedown"): raise HTTPException(404, "Unknown action")
    x = db.get(UploadDeclaration, did, with_for_update=True)
    if not x: raise HTTPException(404, "Not found")
    if x.user_id == a.id: raise HTTPException(403, "You can't review your own upload")
    if action != "approve" and len(b.reason.strip()) < 3: raise HTTPException(400, "Give a reason")
    if action in ("approve", "reject") and x.status not in ("PENDING_REVIEW", "APPEALED"): raise HTTPException(409, f"Declaration is {x.status}")
    if action == "takedown" and x.status != "APPROVED": raise HTTPException(409, f"Declaration is {x.status}")
    was_appeal = x.status == "APPEALED"
    x.reviewer, x.decided_at, x.reason = a.handle, M.now_ms(), b.reason.strip()
    if action == "approve":
        x.status = "APPROVED"; _set_sound(db, x.sound_id, "active")
        if was_appeal:
            for s in db.scalars(select(RightsStrike).where(RightsStrike.declaration_id == x.id, RightsStrike.withdrawn == 0)): s.withdrawn = 1
        _notice(db, x.user_id, "Your sound is live", "Rights check passed — people can use your sound now." if not was_appeal else "Your appeal was accepted and the sound is back.")
    elif action == "reject":
        x.status = "REJECTED"; _set_sound(db, x.sound_id, "hidden")
        _notice(db, x.user_id, "Sound not approved", f"{x.reason}" + ("" if was_appeal else " You can appeal once from Settings → Copyright."))
    else:
        x.status = "TAKEN_DOWN"; _set_sound(db, x.sound_id, "hidden")
        db.add(RightsStrike(user_id=x.user_id, declaration_id=x.id, reason=x.reason, by=a.handle))
        _notice(db, x.user_id, "Sound taken down", f"{x.reason} This counts as a rights strike. You can appeal once from Settings → Copyright.")
    audit(db, a.handle, f"rights.upload_{action}", f"{x.id} sound {x.sound_id} {x.reason}"[:300]); db.commit()
    return dj(x, db, True)
