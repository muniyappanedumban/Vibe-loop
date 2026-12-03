"""R44 item 4, "chat privacy mode": a chat whose messages are removed from VibeLoop a while after they're sent.

Two layers (owner spec 1 Dec): the admin offers it (features.fadeChat for Hush, OFF unless switched on; Glow with the R44 conv.module
migration) and sets the bounds (limits.fadeMinSec / limits.fadeMaxSec over the fixed options 1 h / 24 h / 7 d); a person turns it on for
one chat (PATCH /conv/{cid} {fadeSec}). In force = offered AND chosen AND inside the bounds. Turning it off is always allowed.
- Start time and status: the chat says since when, for how long, and in words "Messages are removed from VibeLoop 24 hours after they're
  sent". Never "unrecoverable": someone may have copied, forwarded or photographed a message, and we say nothing we can't keep.
- Removal: the hourly sweep deletes messages past their time, except in a chat under a moderation or legal hold (staff, audited, with a
  reason). Held messages are still hidden from the members as before; they're only kept for the hold, and removed once it is lifted.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm

router = APIRouter()
STAFF = perm("privacy")
OPTIONS = (3600, 86400, 604800)
LABEL = {3600: "1 hour", 86400: "24 hours", 604800: "7 days"}
HOLD_NS = "chathold"


def bounds(db: Session, u: M.User | None) -> tuple[int, int]:
    from .user_app import setting
    lo, hi = setting(db, "limits.fadeMinSec", u), setting(db, "limits.fadeMaxSec", u)
    lo = lo if isinstance(lo, int) and not isinstance(lo, bool) else OPTIONS[0]
    hi = hi if isinstance(hi, int) and not isinstance(hi, bool) else OPTIONS[-1]
    return lo, hi


from .config_resolver import BASE
BASE["features"].setdefault("chatPrivacyMode", True)   # global master (owner spec 21:20); ON because it carries the fade timer people have today
BASE["features"].setdefault("glowFadeChat", False)     # the Glow mode's switch (new: OFF); Hush's is the existing fadeChat


def _memo(db: Session, u: M.User | None, module: str = "hush") -> dict:
    """Asked once per request and mode (a chat list asks for every chat): no query per chat."""
    k = ("chat_privacy", getattr(u, "id", None), module); m = db.info.get(k)
    if m is None:
        from .realtime import feature
        mode_on = feature(db, u, "glowFadeChat") if module == "glow" else feature(db, u, "fadeChat")
        on = feature(db, u, "chatPrivacyMode") and mode_on; lo, hi = bounds(db, u)
        m = db.info[k] = {"offered": on, "options": [s for s in OPTIONS if lo <= s <= hi] if on else []}
    return m


def _mod(c) -> str: return "glow" if getattr(c, "module", None) == "glow" else "hush"


def offered(db: Session, u: M.User | None, c=None) -> bool: return _memo(db, u, _mod(c))["offered"]


def options(db: Session, u: M.User | None, c=None) -> list[int]: return list(_memo(db, u, _mod(c))["options"])


def check(db: Session, u: M.User, sec: int | None, c=None):
    """PATCH /conv/{cid} fadeSec: off is always allowed; on only while offered (master AND this chat's mode) and inside the bounds."""
    if sec is None: return
    if not offered(db, u, c): raise HTTPException(403, "Fading chats are turned off")
    if sec not in OPTIONS: raise HTTPException(400, "fadeSec must be null, 3600, 86400 or 604800")
    if sec not in options(db, u, c): raise HTTPException(400, f"Pick one of: {', '.join(LABEL[s] for s in options(db, u, c)) or 'none right now'}")


def in_force(db: Session, c: M.Conv, u: M.User | None) -> int | None:
    """The seconds in force for new messages, or None. A chat chosen earlier stops fading new messages when the admin turns it off."""
    return c.fade_sec if c.fade_sec and offered(db, u, c) else None


def status(db: Session, c: M.Conv, u: M.User | None) -> dict:
    sec = in_force(db, c, u); since = ((c.state or {}).get("_fade") or {}).get("since")
    return {"offered": offered(db, u, c), "chosen": c.fade_sec, "inForce": bool(sec), "since": since if sec else None, "options": options(db, u, c),
            "words": f"Messages are removed from VibeLoop {LABEL.get(sec, '')} after they're sent. Anyone in the chat may still have copied them." if sec else None}      # whether staff hold it is not the members' to see (and would cost a query per chat in the list)


def started(c: M.Conv, sec: int | None, uid: str):
    st = dict(c.state or {})
    if sec: st["_fade"] = {"since": M.now_ms(), "by": uid, "sec": sec}
    else: st.pop("_fade", None)
    c.state = st


def history_off(db: Session) -> bool:
    """features.editHistory is ON for nobody: not in the code, in no layer, and no schedule speaks of it."""
    from . import config_resolver as R
    m = R._meta(db)
    return not (R.BASE["features"].get("editHistory") or any(((v or {}).get("features") or {}).get("editHistory") for v in m["layers"].values() if isinstance(v, dict))
                or "editHistory" in str(m["schedules"]))


def drop_history(db: Session, batch: int = 2000) -> int:
    """Switched off again: the earlier texts nobody can see any more go (P18). The forward count stays; chats under a hold are left alone."""
    if not history_off(db): return 0
    held = select(M.KV.key).where(M.KV.ns == HOLD_NS)
    rows = list(db.scalars(select(M.ChatMsg).where(M.ChatMsg.meta.is_not(None), M.ChatMsg.meta["hist"].as_string().is_not(None), M.ChatMsg.conv_id.not_in(held))
                           .limit(batch).with_for_update(skip_locked=True)))
    for x in rows: x.meta = {k: v for k, v in x.meta.items() if k != "hist"} or None
    db.commit(); return len(rows)


def sweep(db: Session, now: int | None = None, batch: int = 2000) -> int:
    """Removes messages past their time, skipping chats under a hold. Called hourly (purge loop)."""
    now = now or M.now_ms()
    held = select(M.KV.key).where(M.KV.ns == HOLD_NS)
    ids = db.scalars(select(M.ChatMsg.id).where(M.ChatMsg.expires_at.is_not(None), M.ChatMsg.expires_at < now, M.ChatMsg.conv_id.not_in(held)).limit(batch)).all()
    if ids: db.execute(delete(M.ChatMsg).where(M.ChatMsg.id.in_(ids)))
    db.commit()
    try: drop_history(db, batch)
    except Exception: db.rollback(); __import__("logging").getLogger("vibeloop").exception("edit history not cleared")
    return len(ids)


class HoldIn(BaseModel):
    kind: str = Field(pattern="^(moderation|legal)$"); reason: str = Field(min_length=5, max_length=300)


@router.get("/admin/conv/holds")
def holds(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Every chat under a moderation or legal hold (R44 privacy page, vibeloop5): which chat, what kind, why, who, when. No message text."""
    rows = db.scalars(select(M.KV).where(M.KV.ns == HOLD_NS)).all()   # holds are few (staff place each one, with a reason): all of them, newest first
    out = [{"cid": r.key, **{k: (r.value or {}).get(k) for k in ("kind", "reason", "by", "at")}} for r in rows]
    return sorted(out, key=lambda h: -(h["at"] or 0))


@router.put("/admin/conv/{cid}/hold")
def hold(cid: str, b: HoldIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if not db.get(M.Conv, cid): raise HTTPException(404, "Chat not found")
    if b.kind != "legal" and (r := db.get(M.KV, (HOLD_NS, cid))) and (r.value or {}).get("kind") == "legal": raise HTTPException(409, "This chat is under a legal hold")
    db.merge(M.KV(ns=HOLD_NS, key=cid, value={"kind": b.kind, "reason": b.reason, "by": a.handle, "at": M.now_ms()}))
    audit(db, a.handle, "chat.hold", f"{cid} {b.kind}: {b.reason}"[:300]); db.commit()
    return {"held": True, "kind": b.kind}


@router.delete("/admin/conv/{cid}/hold")
def release(cid: str, reason: str = "", a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    r = db.get(M.KV, (HOLD_NS, cid))
    if not r: raise HTTPException(404, "No hold on this chat")
    if (r.value or {}).get("kind") == "legal":
        if len(reason.strip()) < 3: raise HTTPException(400, "Say why the legal hold ends")
        if (c := db.get(M.Conv, cid)) and a.id in (c.members or []): raise HTTPException(403, "Somebody who isn't in this chat has to end its legal hold")
    db.delete(r); audit(db, a.handle, "chat.hold.release", f"{cid} {reason}"[:300]); db.commit()
    return {"held": False}
