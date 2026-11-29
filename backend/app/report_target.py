"""What POST /reports points at. No report is lost: what is gone, or of a kind this server doesn't know, is kept and marked for staff (a target deleted quickly must not
protect whoever deleted it). Only a report about nothing at all is refused. "general" is what installed apps send from Privacy & Safety: it opens a Speak Up ticket."""
from fastapi import HTTPException
from sqlalchemy.orm import Session
from . import models as M

GENERAL = "general"
EMPTY = {"", "undefined", "null", "none", "nan", "[object object]"}
CATEGORY = {"harassment": "harassment", "impersonation": "impersonation", "spam": "violation", "misinformation": "violation", "copyright": "violation", "scam": "scam"}


def _kinds() -> dict:
    from .models_ads import Campaign
    from .routes_blink_stickers import BlinkSticker
    return {"status": M.Status, "sticker": BlinkSticker, "campaign": Campaign, "post": M.Post, "user": M.User, "comment": M.Comment, "spark": M.Spark, "review": M.Review}

def well_formed(target) -> str:
    """The target as it is kept, or 400: empty, undefined, null."""
    t = target.strip() if isinstance(target, str) else ""
    kind, sep, i = t.partition(":")
    if t.lower() in EMPTY or (sep and (not kind.strip() or i.strip().lower() in EMPTY)): raise HTTPException(400, "Say what you want to report. Nothing was sent.")
    if len(t) > 80: raise HTTPException(400, "target is too long (80 characters at most)")
    return t

def state(db: Session, target: str) -> str:
    """For staff: here | gone | unknown kind | no target. Looked up when it is read, so a target that goes later says so."""
    if target == GENERAL: return "no target"
    kind, sep, i = target.partition(":")
    if not sep: return "here" if any(db.get(m, target) for m in (M.Post, M.User, M.Spark, M.Comment)) else "gone"
    if kind == "ad": return "here"   # campaigns and house ads: several tables
    m = _kinds().get(kind)
    return "unknown kind" if not m else "here" if db.get(m, i) else "gone"

def general_ticket(db: Session, u: M.User, reason: str) -> M.Ticket:
    """The reporter can be asked back there and sees what becomes of it. Caller commits."""
    from .routes_speakup import HIGH, new_code
    from .security import audit
    now = M.now_ms(); cat = CATEGORY.get(reason.strip().lower(), "complaint")
    t = M.Ticket(code=new_code(db), reporter_id=u.id, category=cat, target_type="none", target_id=None, details=f"Report from Privacy & Safety, without a person or a post: {reason.strip() or 'no reason given'}", evidence=[],
                 priority="high" if cat in HIGH else "normal", status="open", at=now, updated_at=now, history=[{"at": now, "by": u.handle, "status": "open", "public": "We got it. Tell us here who or what it is about: reply with the @ID, the link, or what happened."}])
    db.add(t); db.flush(); audit(db, u.handle, "speakup.create", f"{t.code} {cat} from report"); return t
