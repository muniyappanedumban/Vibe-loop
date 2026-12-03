"""What "Remove" on a report takes away (PATCH /admin/reports/{id}). Before, only posts and Moods went: a reported comment, review, sticker, idea, business update, job or
Blink was marked "removed" and everybody could still see it. Whoever wrote it is told once. Nothing here acts on a person, a group or an advertisement: those have pages of their own."""
from fastapi import HTTPException
from sqlalchemy.orm import Session
from . import models as M

WHAT = {"post": "Drop", "comment": "comment", "review": "review", "sticker": "sticker", "idea": "idea", "biz_update": "business update", "job": "job", "spark": "Blink"}

def _find(db: Session, kind: str, i: str):
    from .routes_blink_stickers import BlinkSticker
    if kind in ("idea", "biz_update"): return db.get(M.KV, (kind, i), with_for_update=True)
    return db.get({"post": M.Post, "comment": M.Comment, "review": M.Review, "sticker": BlinkSticker, "job": M.JobPost, "spark": M.Spark}[kind], i, with_for_update=True)

def _owner(db: Session, kind: str, x) -> str | None:
    if kind in ("idea", "biz_update"): return (x.value or {}).get("by")
    if kind == "sticker": x = db.get(M.Spark, x.spark_id)
    return getattr(x, {"comment": "by", "job": "owner_id"}.get(kind, "author_id"), None)

def _hide(db: Session, kind: str, x) -> bool:
    """True: it was there for others until now."""
    now = M.now_ms()
    if kind == "post": was, x.hidden = not x.hidden, True
    elif kind == "comment": was, x.held = not x.held, True      # kept for an appeal; nobody can release it
    elif kind == "review": was, x.status = x.status == "visible", "hidden"
    elif kind == "idea": was = x.value.get("status") != "hidden"; x.value = {**x.value, "status": "hidden"}
    elif kind == "job": was, x.status = x.status == "open", "held"      # the owner can't open it again
    elif kind == "spark": from .blink_rule import alive; was = alive(x); x.expires_at = min(x.expires_at or now, now)
    else: was = True; db.delete(x)      # sticker, business update
    return was

def take_away(db: Session, target: str, staff: M.User) -> str | None:
    """What was taken away, or None: nothing of a kind this can remove, or gone already. The caller commits."""
    kind, sep, i = target.partition(":")
    tries = [(kind, i)] if sep else [("post", target), ("comment", target), ("spark", target)]      # older apps send only the number
    for k, n in tries:
        x = _find(db, k, n) if k in WHAT else None
        if x is None: continue
        owner = _owner(db, k, x)
        if owner == staff.id: raise HTTPException(403, "Somebody else has to decide about what you wrote yourself")
        if _hide(db, k, x) and owner: db.add(M.Notice(user_id=owner, kind="system", title=f"Your {WHAT[k]} was removed", body="It broke our rules. Contact Support if you think this is a mistake."))
        return WHAT[k]
    return None
