"""R164 members table, step 3: reads from conv_members behind features.membersTable (OFF = the JSON list, exactly as before).
See models_conv_members for the steps."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from . import models as M
from .models_conv_members import ConvMember
from .security import current_user

BASE["features"].setdefault("membersTable", False); META["membersTable"] = ("hush", "vibeloop9", "normal", [])
router = APIRouter()


def copied(db: Session) -> bool:
    """The backfill has gone through every chat at least once. Until then an older chat may have no rows, so reads stay on the JSON list."""
    if "vl_members_copied" not in db.info:
        mark = db.get(M.KV, ("convMembers", "backfill")); db.info["vl_members_copied"] = bool(mark and (mark.value or {}).get("finishedAt"))
    return db.info["vl_members_copied"]


def table_on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return bool(u) and feature(db, u, "membersTable") and copied(db)


def mine(db: Session, u: M.User, uid: str | None = None):
    """SQL filter on convs: the chats `uid` (or u) is in. The table's (user_id, conv_id) index with the switch on, the JSON list's GIN index without."""
    uid = uid or u.id
    if not table_on(db, u): return M.has_member(M.Conv.members, uid)
    return M.Conv.id.in_(select(ConvMember.conv_id).where(ConvMember.user_id == uid))


def shown(db: Session, c: M.Conv, me: str) -> list[str]:
    """Whose cards a chat carries in an answer: everybody else in it, or the first `memberLimit` of a bigger group when the caller asked for that."""
    ids = [i for i in c.members or [] if i != me]; cap = db.info.get("vl_member_cap")
    return ids[:cap] if cap and c.group else ids


def copy_loop(stop, every_sec: float = 300):
    """Switched on in the admin panel: the backfill runs by itself, a few batches at a time, and goes on where it stopped."""
    from .db import SessionLocal
    from .realtime import feature
    from . import conv_members_backfill as B
    while not stop.wait(every_sec):
        try:
            while not stop.is_set():
                with SessionLocal() as db:
                    if not feature(db, None, "membersTable") or copied(db): break
                if B.run(stop_after=5 * B.BATCH)["finished"]: break
        except Exception:
            import logging; logging.getLogger("vibeloop.members").exception("members copy")


def is_member(db: Session, c: M.Conv, u: M.User) -> bool:
    """get_conv: one primary-key lookup with the switch on, the JSON list without."""
    if not table_on(db, u): return u.id in (c.members or [])
    return db.get(ConvMember, (c.id, u.id)) is not None


@router.get("/conv/{cid}/members")
def members(cid: str, after: str = Query("", max_length=40), limit: int = Query(200, ge=1, le=500), cards: bool = False, ids: str = Query("", max_length=4200), q: str = Query("", max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A chat's members, by id, a page at a time (for groups too big to send whole). Only with membersTable on.
    ?cards=1 adds `users`: the same name cards as in a chat's `members`.
    ?ids=a,b (up to 100): only these, if they are in the chat (names of who wrote). ?q= : members whose name or @ID has these words."""
    if not table_on(db, u): raise HTTPException(403, "Not enabled")
    from .routes_chat import get_conv
    c = get_conv(db, cid, u)
    rows = select(ConvMember.user_id).where(ConvMember.conv_id == c.id, ConvMember.user_id > after)
    if ids: rows = rows.where(ConvMember.user_id.in_([i for i in ids.split(",") if i][:100]))
    if w := q.strip().lstrip("@"):
        like = "%" + w.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        rows = rows.join(M.User, M.User.id == ConvMember.user_id).where(M.User.name.ilike(like, escape="\\") | M.User.handle.ilike(like, escape="\\"))
    ids = list(db.scalars(rows.order_by(ConvMember.user_id).limit(limit + 1)))
    more = len(ids) > limit; ids = ids[:limit]; nxt = ids[-1] if more else None
    from .leaving import gone_for
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(ids)))} if ids else {}
    ids = [i for i in ids if not gone_for(u, users.get(i))]      # who is suspended, erased or leaving isn't listed (the page cursor still moves past them)
    if not cards: return {"items": ids, "next": nxt}
    from .routes_chat import user_json
    from .trust import add_seals
    return {"items": ids, "next": nxt, "users": add_seals(db, [user_json(users[i]) for i in ids if i in users], "hush")}
