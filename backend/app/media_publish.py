"""May this person make this file public? One answer for every place that does."""
from fastapi import HTTPException
from sqlalchemy import String, cast, or_, select
from sqlalchemy.orm import Session
from . import models as M

PROOF_NS = ("org", "pro_verify")   # verification documents


def _is_file(x, mid: str) -> bool: return isinstance(x, str) and x.startswith("/media/") and x[7:].split("?")[0].split(".")[0] == mid


def _has(v, mid: str) -> bool:
    """Only where attachments are kept: never in what somebody wrote. A sentence with a file's address in it decides nothing."""
    if not isinstance(v, dict): return False
    lists = [v.get("evidence"), v.get("attachments"), (v.get("verification") or {}).get("evidence") if isinstance(v.get("verification"), dict) else None]
    return any(_is_file(x, mid) for xs in lists if isinstance(xs, list) for x in xs)


def is_proof(db: Session, mid: str) -> bool:
    """Attached to a report or a support request, or handed in for a verification. The text search only finds rows to look at."""
    like = f"%/media/{mid}%"
    for ev, hist in db.execute(select(M.Ticket.evidence, M.Ticket.history).where(or_(cast(M.Ticket.evidence, String).like(like), cast(M.Ticket.history, String).like(like)))):
        if any(_is_file(x, mid) for x in ev or []) or any(_has(h, mid) for h in hist or []): return True
    return any(_has(v, mid) for v in db.scalars(select(M.KV.value).where(M.KV.ns.in_(PROOF_NS), cast(M.KV.value, String).like(like))))


def private_use(db: Session, mf: M.MediaFile) -> bool:
    """Somebody was given this file in private: a Zap, a chat, a report, a support request or a verification."""
    return bool(mf.view_once) or db.scalar(select(M.MediaGrant.conv_id).where(M.MediaGrant.media_id == mf.id).limit(1)) is not None or is_proof(db, mf.id)


def private_use(db: Session, mf: M.MediaFile) -> bool:
    """Somebody was given this file in private: a Zap, a chat, a report, a support request or a verification."""
    return bool(mf.view_once) or db.scalar(select(M.MediaGrant.conv_id).where(M.MediaGrant.media_id == mf.id).limit(1)) is not None or is_proof(db, mf.id)


def may_publish(db: Session, mf: M.MediaFile, uid: str) -> str | None:
    """None, or why not. A file that is public already stays so."""
    if mf.view_once: return "Snap media can't be reused"
    from .paid_files import is_paid
    if is_paid(db, mf.id): return "People pay for this file. Upload it again to use it here"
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
