"""Hush broadcast channels (vlq #75 GAP-1): one-to-many updates — the owner posts, subscribers read and react.

Rules enforced here:
- Feature switch features.broadcastChannels (off → 403 for everything except staff moderation).
- Anyone can create up to limits.channelsPerUser (default 3) channels. Name 3–60 chars, unique per owner.
- Only the owner posts, edits the channel or deletes its posts. Subscribers read, react (one emoji each) and can mute.
- Public channels are discoverable in search; private channels are reachable only by id/link (no listing).
- Blocks hold both ways: a blocked owner's channel is invisible to you and you can't subscribe.
- New posts notify subscribers who haven't muted the channel (in-app notice; push follows the normal notice pipeline),
  capped per post to limits.channelNotifyMax (default 5000) newest subscribers.
- No ads, ever (Hush is ad-free). Suspended channels are hidden from everyone but staff.

  POST   /channels {name, about?, public?}           GET /channels?q=        GET /channels/mine
  GET    /channels/{id}                              PATCH /channels/{id}    (owner)
  POST   /channels/{id}/subscribe   DELETE /channels/{id}/subscribe   POST /channels/{id}/mute {muted}
  GET    /channels/{id}/posts?before=                POST /channels/{id}/posts {text, mediaUrl?}  (owner)
  DELETE /channels/{id}/posts/{pid} (owner/staff)    POST /channels/{id}/posts/{pid}/react {emoji|null}
  GET    /admin/channels?q=  (moderation.read)       POST /admin/channels/{id}/suspend {suspended, note}
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func, delete, or_
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .models import now_ms
from .models_channels import HushChannel, ChannelSub, ChannelPost, ChannelReaction
from .security import current_user, audit
from .ratelimit import write_limit
from .perms import perm, STAFF_ROLES
from .v2common import blocked_between

router = APIRouter()
PAGE = 30
EMOJI = {"heart", "fire", "laugh", "wow", "sad", "clap"}


def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "broadcastChannels"): raise HTTPException(403, "Channels are switched off")

def _limit(db: Session, u: M.User, key: str, default: int) -> int:
    from . import config_resolver as R
    v = (R.resolve(db, u).get("limits") or {}).get(key)
    return int(v) if isinstance(v, (int, float)) and v > 0 else default

def _visible(db: Session, c: HushChannel | None, u: M.User) -> HushChannel:
    if not c or (c.suspended and u.role not in STAFF_ROLES) or (c.owner_id != u.id and blocked_between(db, u.id, c.owner_id)):
        raise HTTPException(404, "Channel not found")
    return c

def _sub(db: Session, cid: str, uid: str) -> ChannelSub | None: return db.get(ChannelSub, (cid, uid))

def channel_json(db: Session, c: HushChannel, u: M.User, sub: ChannelSub | None = None, owner: M.User | None = None) -> dict:
    from .leaving import hidden_from
    owner = owner or db.get(M.User, c.owner_id)
    return {"id": c.id, "name": c.name, "about": c.about, "public": c.public, "subscribers": c.subscribers, "posts": c.posts, "lastPostAt": c.last_post_at,
            "owner": {"id": owner.id, "handle": owner.handle, "name": owner.name} if owner and not hidden_from(u, owner) else None, "mine": c.owner_id == u.id,
            "subscribed": bool(sub), "muted": bool(sub and sub.muted), "suspended": c.suspended, "at": c.at}

def post_json(db: Session, c: HushChannel, p: ChannelPost, mine_react: str | None) -> dict:
    """Only for somebody who may read the channel (every caller has asked)."""
    from .media_links import link
    return {"id": p.id, "text": p.text, "mediaUrl": link(db, p.media_url, c.owner_id), "reactions": p.reactions or {}, "myReaction": mine_react, "at": p.at, "editedAt": p.edited_at}


class ChannelIn(BaseModel):
    name: str = Field(min_length=3, max_length=60); about: str = Field(default="", max_length=300); public: bool = True

@router.post("/channels")
def create_channel(b: ChannelIn, u: M.User = Depends(write_limit("conv_create")), db: Session = Depends(get_db)):
    _on(db, u)
    n = db.scalar(select(func.count()).select_from(HushChannel).where(HushChannel.owner_id == u.id)) or 0
    if n >= (mx := _limit(db, u, "channelsPerUser", 3)): raise HTTPException(409, f"You can run at most {mx} channels")
    name = " ".join(b.name.split())
    if db.scalar(select(HushChannel.id).where(HushChannel.owner_id == u.id, func.lower(HushChannel.name) == name.lower())): raise HTTPException(409, "You already have a channel with that name")
    c = HushChannel(owner_id=u.id, name=name, about=b.about.strip(), public=b.public)
    db.add(c); db.flush(); db.add(ChannelSub(channel_id=c.id, user_id=u.id)); c.subscribers = 1
    audit(db, u.handle, "channel.create", f"{c.id} {name}"); db.commit()
    return channel_json(db, c, u, _sub(db, c.id, u.id), u)

@router.get("/channels")
def discover(q: str | None = Query(None, max_length=60), cursor: int = Query(0, ge=0), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .routes_feed import blocked_ids
    qy = select(HushChannel).where(HushChannel.public == True, HushChannel.suspended == False)  # noqa: E712
    if q and q.strip(): qy = qy.where(or_(HushChannel.name.ilike(f"%{q.strip()}%"), HushChannel.about.ilike(f"%{q.strip()}%")))
    qy = qy.where(__import__("app.leaving", fromlist=["blocked_sql"]).blocked_sql(HushChannel.owner_id, u.id))
    rows = db.scalars(qy.order_by(HushChannel.subscribers.desc(), HushChannel.at.desc()).offset(cursor).limit(PAGE + 1)).all()
    subs = {s.channel_id: s for s in db.scalars(select(ChannelSub).where(ChannelSub.user_id == u.id, ChannelSub.channel_id.in_([c.id for c in rows] or [""])))}
    return {"items": [channel_json(db, c, u, subs.get(c.id)) for c in rows[:PAGE]], "nextCursor": cursor + PAGE if len(rows) > PAGE else None}

@router.get("/channels/mine")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    subs = {s.channel_id: s for s in db.scalars(select(ChannelSub).where(ChannelSub.user_id == u.id))}
    rows = db.scalars(select(HushChannel).where(HushChannel.id.in_(list(subs) or [""])).order_by(HushChannel.last_post_at.desc().nullslast(), HushChannel.at.desc())).all()
    out = [channel_json(db, c, u, subs.get(c.id)) for c in rows if not c.suspended or c.owner_id == u.id]
    return {"owned": [x for x in out if x["mine"]], "subscribed": [x for x in out if not x["mine"]]}

@router.get("/channels/{cid}")
def get_channel(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); c = _visible(db, db.get(HushChannel, cid), u)
    return channel_json(db, c, u, _sub(db, cid, u.id))

class ChannelPatch(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=60); about: str | None = Field(default=None, max_length=300); public: bool | None = None

@router.patch("/channels/{cid}")
def edit_channel(cid: str, b: ChannelPatch, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); c = _visible(db, db.get(HushChannel, cid), u)
    if c.owner_id != u.id: raise HTTPException(403, "Only the owner can edit this channel")
    if b.name is not None: c.name = " ".join(b.name.split())
    if b.about is not None: c.about = b.about.strip()
    if b.public is not None: c.public = b.public
    audit(db, u.handle, "channel.edit", cid); db.commit(); return channel_json(db, c, u, _sub(db, cid, u.id), u)

@router.post("/channels/{cid}/subscribe")
def subscribe(cid: str, u: M.User = Depends(write_limit("friend_request")), db: Session = Depends(get_db)):
    _on(db, u); c = _visible(db, db.get(HushChannel, cid), u)
    if not _sub(db, cid, u.id): db.add(ChannelSub(channel_id=cid, user_id=u.id)); c.subscribers = (c.subscribers or 0) + 1; db.commit()
    return channel_json(db, c, u, _sub(db, cid, u.id))

@router.delete("/channels/{cid}/subscribe")
def unsubscribe(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); c = db.get(HushChannel, cid)
    if not c: raise HTTPException(404, "Channel not found")
    if c.owner_id == u.id: raise HTTPException(400, "Owners stay subscribed to their own channel")
    if (s := _sub(db, cid, u.id)): db.delete(s); c.subscribers = max(0, (c.subscribers or 1) - 1); db.commit()
    return channel_json(db, c, u, None)

class MuteIn(BaseModel): muted: bool
@router.post("/channels/{cid}/mute")
def mute(cid: str, b: MuteIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); c = _visible(db, db.get(HushChannel, cid), u); s = _sub(db, cid, u.id)
    if not s: raise HTTPException(400, "Subscribe first")
    s.muted = b.muted; db.commit(); return channel_json(db, c, u, s)

@router.get("/channels/{cid}/posts")
def list_posts(cid: str, before: int | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); c = _visible(db, db.get(HushChannel, cid), u)
    if not c.public and not _sub(db, cid, u.id) and u.role not in STAFF_ROLES: raise HTTPException(403, "Subscribe to read this channel")
    qy = select(ChannelPost).where(ChannelPost.channel_id == cid, ChannelPost.deleted == False)  # noqa: E712
    if before: qy = qy.where(ChannelPost.at < before)
    rows = db.scalars(qy.order_by(ChannelPost.at.desc()).limit(PAGE + 1)).all()
    mine = dict(db.execute(select(ChannelReaction.post_id, ChannelReaction.emoji).where(ChannelReaction.user_id == u.id, ChannelReaction.post_id.in_([p.id for p in rows] or [""]))).all())
    return {"items": [post_json(db, c, p, mine.get(p.id)) for p in rows[:PAGE]], "next": rows[PAGE - 1].at if len(rows) > PAGE else None}

class PostIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000); mediaUrl: str | None = Field(default=None, max_length=120, pattern=r"^/media/[\w.-]+$")

@router.post("/channels/{cid}/posts")
def create_post(cid: str, b: PostIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    _on(db, u); c = _visible(db, db.get(HushChannel, cid), u)
    if c.owner_id != u.id: raise HTTPException(403, "Only the owner posts in a channel")
    if c.suspended: raise HTTPException(403, "This channel is suspended")
    if b.mediaUrl:
        mf = db.get(M.MediaFile, b.mediaUrl.split("/")[-1].split(".")[0])
        if not mf or mf.owner_id != u.id or mf.scan_status == "blocked": raise HTTPException(400, "Upload the file first")
    now = now_ms(); p = ChannelPost(channel_id=cid, text=b.text.strip(), media_url=b.mediaUrl, at=now)
    db.add(p); c.posts = (c.posts or 0) + 1; c.last_post_at = now; db.flush()
    cap = _limit(db, u, "channelNotifyMax", 5000)
    subs = db.scalars(select(ChannelSub.user_id).where(ChannelSub.channel_id == cid, ChannelSub.muted == False, ChannelSub.user_id != u.id)  # noqa: E712
                      .order_by(ChannelSub.at.desc()).limit(cap)).all()
    for sid in subs:
        db.add(M.Notice(user_id=sid, module="chat", kind="channel", title=c.name, body=p.text[:140], route="Channel", params={"id": cid}))
    audit(db, u.handle, "channel.post", f"{cid} {p.id} notified={len(subs)}"); db.commit()
    return post_json(db, c, p, None)

@router.delete("/channels/{cid}/posts/{pid}")
def delete_post(cid: str, pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = db.get(HushChannel, cid); p = db.get(ChannelPost, pid)
    if not c or not p or p.channel_id != cid: raise HTTPException(404, "Post not found")
    if c.owner_id != u.id and u.role not in STAFF_ROLES: raise HTTPException(403, "Only the owner can delete posts")
    if not p.deleted: p.deleted = True; p.text = ""; p.media_url = None; c.posts = max(0, (c.posts or 1) - 1)
    audit(db, u.handle, "channel.post_delete", f"{cid} {pid}"); db.commit(); return {"ok": True}

class ReactIn(BaseModel): emoji: str | None = None
@router.post("/channels/{cid}/posts/{pid}/react")
def react(cid: str, pid: str, b: ReactIn, u: M.User = Depends(write_limit("ping")), db: Session = Depends(get_db)):
    _on(db, u); c = _visible(db, db.get(HushChannel, cid), u); p = db.get(ChannelPost, pid)
    if not p or p.channel_id != cid or p.deleted: raise HTTPException(404, "Post not found")
    if not c.public and not _sub(db, cid, u.id): raise HTTPException(403, "Subscribe to react")
    if b.emoji is not None and b.emoji not in EMOJI: raise HTTPException(400, f"emoji must be one of {sorted(EMOJI)}")
    r = db.get(ChannelReaction, (pid, u.id)); counts = dict(p.reactions or {})
    if r: counts[r.emoji] = max(0, counts.get(r.emoji, 1) - 1); db.delete(r)
    if b.emoji: db.add(ChannelReaction(post_id=pid, user_id=u.id, emoji=b.emoji)); counts[b.emoji] = counts.get(b.emoji, 0) + 1
    p.reactions = {k: v for k, v in counts.items() if v}; db.commit()
    return post_json(db, c, p, b.emoji)


# ---------- staff ----------
@router.get("/admin/channels")
def admin_list(q: str | None = Query(None, max_length=60), a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    qy = select(HushChannel)
    if q and q.strip(): qy = qy.where(HushChannel.name.ilike(f"%{q.strip()}%"))
    rows = db.scalars(qy.order_by(HushChannel.subscribers.desc()).limit(200)).all()
    owners = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_([c.owner_id for c in rows] or [""])))}
    return [channel_json(db, c, a, None, owners.get(c.owner_id)) for c in rows]

class SuspendIn(BaseModel): suspended: bool; note: str = Field(min_length=3, max_length=300)
@router.post("/admin/channels/{cid}/suspend")
def admin_suspend(cid: str, b: SuspendIn, a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    c = db.get(HushChannel, cid)
    if not c: raise HTTPException(404, "Channel not found")
    c.suspended = b.suspended
    db.add(M.Notice(user_id=c.owner_id, module="chat", kind="system", title=f"Channel {'suspended' if b.suspended else 'restored'}: {c.name}", body=b.note))
    audit(db, a.handle, "channel.suspend" if b.suspended else "channel.restore", f"{cid} {b.note[:120]}"); db.commit()
    return channel_json(db, c, a, None)
