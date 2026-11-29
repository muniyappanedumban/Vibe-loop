"""May this person make this file public? One answer for every place that does."""
from fastapi import HTTPException
from sqlalchemy import String, cast, or_, select
from sqlalchemy.orm import Session
from . import models as M

PROOF_NS = ("org", "pro_verify")   # verification documents


def is_proof(db: Session, mid: str) -> bool:
    """Attached to a report or a support request, or handed in for a verification."""
    like = f"%/media/{mid}.%"
    return db.scalar(select(M.Ticket.id).where(or_(cast(M.Ticket.evidence, String).like(like), cast(M.Ticket.history, String).like(like))).limit(1)) is not None \
        or db.scalar(select(M.KV.key).where(M.KV.ns.in_(PROOF_NS), cast(M.KV.value, String).like(like)).limit(1)) is not None


def private_use(db: Session, mf: M.MediaFile) -> bool:
    """Somebody was given this file in private: a Zap, a chat, a report, a support request or a verification."""
    return bool(mf.view_once) or db.scalar(select(M.MediaGrant.conv_id).where(M.MediaGrant.media_id == mf.id).limit(1)) is not None or is_proof(db, mf.id)


def may_publish(db: Session, mf: M.MediaFile, uid: str) -> str | None:
    """None, or why not. A file that is public already stays so."""
    if mf.view_once: return "Snap media can't be reused"
    if mf.public: return None
    if mf.owner_id != uid: return "Upload the media first"
    if private_use(db, mf):
        return "This file is private. Upload it again to use it here"
    return None


def publish_for_review(db: Session, mf: M.MediaFile | None, uid: str, what: str):
    """Approval by staff: the same answer, but one sentence for every reason. How a person's file was used elsewhere is not the reviewer's business."""
    if mf is None or may_publish(db, mf, uid): raise HTTPException(400, f"{what} can't be shown publicly. Reject it and ask for a new upload")
    mf.public = True


def publish(db: Session, mf: M.MediaFile, uid: str):
    if why := may_publish(db, mf, uid): raise HTTPException(400, why)
    mf.public = True
