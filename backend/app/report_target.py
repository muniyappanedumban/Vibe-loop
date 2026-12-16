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
    return {"status": M.Status, "sticker": BlinkSticker, "campaign": Campaign, "post": M.Post, "user": M.User, "comment": M.Comment, "spark": M.Spark, "review": M.Review, "product": M.Product, "job": M.JobPost, "msg": M.ChatMsg}

def well_formed(target) -> str:
    """The target as it is kept, or 400: empty, undefined, null."""
    t = target.strip() if isinstance(target, str) else ""
    kind, sep, i = t.partition(":")
    if t.lower() in EMPTY or (sep and (not kind.strip() or i.strip().lower() in EMPTY)): raise HTTPException(400, "Say what you want to report. Nothing was sent.")
    if len(t) > 80: raise HTTPException(400, "target is too long (80 characters at most)")
    return t

def states(db: Session, targets: list[str]) -> dict[str, str]:
    """For staff: here | gone | unknown kind | no target. Looked up when it is read, so a target that goes later says so; a few questions, however long the list."""
    from sqlalchemy import select
    kinds, out, want = _kinds(), {}, {}
    for t in set(targets):
        kind, sep, i = t.partition(":")
        if t == GENERAL: out[t] = "no target"
        elif sep and kind == "ad": out[t] = "here"   # campaigns and house ads: several tables
        elif kind in ("idea", "biz_update"): out[t] = "here" if db.get(M.KV, (kind, i)) else "gone"      # the idea board, business updates: in KV
        elif kind == "town": out[t] = "here" if db.get(M.Town, i) else "gone"      # a Hood reported as a whole (roadmap M83)
        elif sep and kind not in kinds: out[t] = "unknown kind"
        else: want.setdefault(kind if sep else "", {})[i if sep else t] = t
    for kind, ids in want.items():
        have = set()
        for m in ((kinds[kind],) if kind else (M.Post, M.User, M.Spark, M.Comment)): have |= set(db.scalars(select(m.id).where(m.id.in_(list(ids)))))
        out |= {t: "here" if i in have else "gone" for i, t in ids.items()}
    return out

def of_person(uid: str) -> list:
    """Queries for every target that is this person's: their profile and what they made."""
    from sqlalchemy import literal, select
    from .models_ads import Advertiser
    k = _kinds(); C, S = k["campaign"], k["sticker"]
    out = [select(literal(uid)), select(literal("user:" + uid)), select(M.Post.id).where(M.Post.author_id == uid), select(M.Spark.id).where(M.Spark.author_id == uid), select(M.Comment.id).where(M.Comment.by == uid),
           select("campaign:" + C.id).join(Advertiser, Advertiser.id == C.advertiser_id).where(Advertiser.owner_id == uid), select("sticker:" + S.id).join(M.Spark, M.Spark.id == S.spark_id).where(M.Spark.author_id == uid)]
    for name, m in k.items():
        col = next((getattr(m, c) for c in ("author_id", "owner_id", "user_id", "by") if c in m.__table__.c), None)
        if col is not None and name != "user": out.append(select(f"{name}:" + m.id).where(col == uid))
    return out

def owner(db: Session, target: str) -> str | None:
    """Whose it is: a bare id is a person's, a post's, a Blink's or a comment's, as in states()."""
    kind, sep, i = target.partition(":")
    if not sep:
        if db.get(M.User, target): return target
        x = db.get(M.Post, target) or db.get(M.Spark, target) or db.get(M.Comment, target)
        return getattr(x, "author_id", None) or getattr(x, "by", None)
    if kind in ("idea", "biz_update"): return ((x := db.get(M.KV, (kind, i[:80]))) and x.value or {}).get("by")
    if kind == "town": return getattr(db.get(M.Town, i[:40]), "owner_id", None)      # a reported Hood is its owner's to answer for
    m = _kinds().get(kind); r = db.get(m, i) if m and (m.__table__.c.id.type.python_type is str) else None
    if kind == "user": return r and r.id
    if kind == "campaign" and r:
        from .models_ads import Advertiser
        r = db.get(Advertiser, r.advertiser_id)
    if kind == "sticker" and r: r = db.get(M.Spark, r.spark_id)
    return next((v for k in ("author_id", "owner_id", "user_id", "by") if (v := getattr(r, k, None))), None)

def state(db: Session, target: str) -> str: return states(db, [target])[target]

def general_ticket(db: Session, u: M.User, reason: str) -> M.Ticket:
    """The reporter can be asked back there and sees what becomes of it. Caller commits."""
    from .routes_speakup import HIGH, URGENT, new_code
    from .security import audit
    now = M.now_ms(); cat = CATEGORY.get(reason.strip().lower(), "complaint")
    from sqlalchemy import select
    old = db.scalar(select(M.Ticket).where(M.Ticket.reporter_id == u.id, M.Ticket.category == cat, M.Ticket.target_type == "none", M.Ticket.status == "open", M.Ticket.details.startswith("Report from Privacy & Safety")).order_by(M.Ticket.at.desc()).limit(1))
    if old:   # tapped again: one open ticket per person and kind, with a line more
        old.history = [*(old.history or []), {"at": now, "by": u.handle, "status": old.status, "public": f"Reported again: {reason.strip() or 'no reason given'}"}][-50:]; old.updated_at = now; db.flush(); return old
    t = M.Ticket(code=new_code(db), reporter_id=u.id, category=cat, target_type="none", target_id=None, details=f"Report from Privacy & Safety, without a person or a post: {reason.strip() or 'no reason given'}", evidence=[],
                 priority="urgent" if cat in URGENT else "high" if cat in HIGH else "normal", status="open", at=now, updated_at=now, history=[{"at": now, "by": u.handle, "status": "open", "public": "We got it. Tell us here who or what it is about: reply with the @ID, the link, or what happened."}])
    db.add(t); db.flush(); audit(db, u.handle, "speakup.create", f"{t.code} {cat} from report"); return t
