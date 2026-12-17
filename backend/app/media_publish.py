"""May this person make this file public? One answer for every place that does."""
from fastapi import HTTPException
from sqlalchemy import String, cast, or_, select
from sqlalchemy.orm import Session
from . import models as M

PROOF_NS = ("org", "pro_verify", "bizorder", "shopbrand", "learncert", "special")   # verification documents; the photos of an order (shop_proof); proofs of a finished course; papers of a special account


def _is_file(x, mid: str) -> bool: return isinstance(x, str) and x.startswith("/media/") and x[7:].split("?")[0].split(".")[0] == mid


def _has(v, mid: str) -> bool:
    """Only where attachments are kept: never in what somebody wrote. A sentence with a file's address in it decides nothing."""
    if not isinstance(v, dict): return False
    lists = [v.get("evidence"), v.get("attachments"), (v.get("verification") or {}).get("evidence") if isinstance(v.get("verification"), dict) else None]
    return any(_is_file(x, mid) for xs in lists if isinstance(xs, list) for x in xs)


def attached(t: M.Ticket, mf: M.MediaFile) -> bool:
    """Did the reporter attach this file of theirs to the report or to one of their replies? A file somebody else names there isn't attached."""
    return t.reporter_id == mf.owner_id and (any(_is_file(x, mf.id) for x in t.evidence or [])
        or any(_has({"attachments": h.get("attachments")}, mf.id) for h in t.history or [] if isinstance(h, dict) and h.get("from") == "user"))


def is_proof(db: Session, mf: M.MediaFile) -> bool:
    """Attached to a report or a support request, or handed in for a verification. The text search only finds rows to look at."""
    like = f"%/media/{mf.id}%"
    rows = db.scalars(select(M.Ticket).where(M.Ticket.reporter_id == mf.owner_id, or_(cast(M.Ticket.evidence, String).like(like), cast(M.Ticket.history, String).like(like))))
    return any(attached(t, mf) for t in rows) or any(_has(v, mf.id) for v in db.scalars(select(M.KV.value).where(M.KV.ns.in_(PROOF_NS), cast(M.KV.value, String).like(like))))


def private_use(db: Session, mf: M.MediaFile) -> bool:
    """Somebody was given this file in private: a Zap, a chat, a report, a support request or a verification."""
    return bool(mf.view_once) or db.scalar(select(M.MediaGrant.conv_id).where(M.MediaGrant.media_id == mf.id).limit(1)) is not None or is_proof(db, mf)


def may_publish(db: Session, mf: M.MediaFile, uid: str) -> str | None:
    """None, or why not. A file that is public already stays so."""
    if mf.view_once: return "A picture meant to be seen once can't be reused"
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


def goes_live(db: Session, url, uid: str, what: str = "This picture"):
    """Staff (or business) content becomes visible: its own uploaded file becomes public NOW, not when a draft was saved. Only one's own file that was never given
    to anybody in private; an https address or no file changes nothing. Old rows are never rewritten: they are published again by saving them live."""
    if not isinstance(url, str) or not url.startswith("/media/"): return
    from .media_links import plain
    mf = db.get(M.MediaFile, plain(url)[7:].split(".")[0])
    if mf is None or (why := may_publish(db, mf, uid)): raise HTTPException(400, f"{what} must be your own upload, never sent to anybody in private")
    if mf.scan_status != "clean": raise HTTPException(400, f"{what} is still being checked")
    mf.public = True


def files_in(x) -> list[str]:
    """Every /media/ address anywhere in a stored document (config layers, layouts)."""
    out = []
    def walk(v):
        if isinstance(v, str) and v.startswith("/media/"): out.append(v)
        elif isinstance(v, list): [walk(y) for y in v]
        elif isinstance(v, dict): [walk(y) for y in v.values()]
    walk(x); return list(dict.fromkeys(out))
