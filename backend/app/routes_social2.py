"""Social v2: comment edit/pin, Mood viewers + reactions, notification delete + paging, Hood (town) kick/ban."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .v2common import shown_params, user_json

router = APIRouter()

# ---------- Comments v2 ----------
class CommentEdit(BaseModel): text: str = Field(min_length=1, max_length=1000)

@router.patch("/comments/{cid}")
def edit_comment(cid: str, b: CommentEdit, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_feed import comment_json
    c = db.get(M.Comment, cid)
    if not c: raise HTTPException(404, "Comment not found")
    if c.by != u.id: raise HTTPException(403, "Only the author can edit a comment")
    text = b.text.strip()
    if not text: raise HTTPException(400, "Comment can't be empty")
    from .routes_feed import viewable_post
    p = viewable_post(db, c.post_id, u)
    if text != c.text and not c.held:      # a new text passes what a new comment passes
        from .private_account import holds; c.held = holds(db, db.get(M.User, p.author_id), u, text)
    c.text, c.edited_at = text, M.now_ms()
    from . import safety_words; safety_words.comment(db, u, p, c)
    db.commit(); return comment_json(db, c, u)

@router.post("/comments/{cid}/pin")
def pin_comment(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Post author pins one comment to the top (pinning another replaces it; pinning the same one again unpins)."""
    from .routes_feed import comment_json
    c = db.get(M.Comment, cid); p = db.get(M.Post, c.post_id) if c else None
    if not c or not p or c.held: raise HTTPException(404, "Comment not found")
    if p.author_id != u.id: raise HTTPException(403, "Only the post's author can pin comments")
    from .routes_feed import comment_shown
    try: comment_shown(db, c, u)
    except HTTPException:
        if not c.pinned: raise
        c.pinned = False; db.commit()   # a pinned comment the author can't see any more can be taken down, unread
        return {"id": c.id, "postId": c.post_id, "pinned": False, "text": "", "user": None, "hidden": True}
    was = bool(c.pinned)
    for other in db.scalars(select(M.Comment).where(M.Comment.post_id == p.id, M.Comment.pinned == True)): other.pinned = False  # noqa: E712
    c.pinned = not was; db.commit(); return comment_json(db, c, u)

# ---------- Mood viewers + reactions ----------
def _visible_status(db: Session, sid: str, u: M.User) -> M.Status:
    from .routes_chat import status_visible, mood_ttl
    from .moments import mood_life_ms
    s = db.get(M.Status, sid)
    if not s or s.at <= M.now_ms() - mood_life_ms(db, s.id, mood_ttl(db, u)) or not status_visible(db, s, u): raise HTTPException(404, "Vibe not found")
    return s

class ViewIn(BaseModel): moji: int | None = Field(default=None, ge=1, le=1000)

@router.post("/status/{sid}/view")
def view_status(sid: str, b: ViewIn | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Record that I saw this Mood; with `moji`, also react (sending it again with another moji replaces the reaction)."""
    s = _visible_status(db, sid, u)
    if s.user_id == u.id: return {"ok": True}
    from . import moods
    if b and b.moji is not None: moods.need(db, s, u, "react")
    elif not moods.seen_ok(u): return {"ok": True}      # they don't tell others what they viewed
    v = db.get(M.StatusView, (s.id, u.id))
    if not v: v = M.StatusView(status_id=s.id, viewer_id=u.id, at=M.now_ms()); db.add(v)
    if b and b.moji is not None:
        v.moji = b.moji
        from .v2common import chat_notice
        chat_notice(db, s.user_id, "status", f"{u.name} reacted to your Mood", "", "Vibes", {"id": s.id})
    db.commit(); return {"ok": True, "moji": v.moji}

@router.get("/status/{sid}/viewers")
def status_viewers(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = db.get(M.Status, sid)
    if not s or s.user_id != u.id: raise HTTPException(404, "Vibe not found")
    from . import moods
    rows = db.scalars(select(M.StatusView).where(M.StatusView.status_id == s.id).order_by(M.StatusView.at.desc()).limit(500)).all()
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({r.viewer_id for r in rows})))} if rows else {}
    both = moods.rules(db, u)["viewers"] and moods.seen_ok(u)      # it works both ways: who doesn't tell isn't told. A reaction is said openly and always shows
    rows = [r for r in rows if r.moji or (both and moods.seen_ok(users.get(r.viewer_id)))]
    return {"count": len(rows), "hidden": not both, "reactions": sum(1 for r in rows if r.moji),
            "items": [{"user": user_json(users[r.viewer_id]), "at": r.at, "moji": r.moji} for r in rows if r.viewer_id in users]}

# ---------- Notifications v2 ----------
def _notice_json(n: M.Notice) -> dict:
    return {"id": n.id, "module": n.module or "social", "kind": n.kind, "title": n.title, "body": n.body, "at": n.at, "read": n.read, "route": n.route, "params": shown_params(n)}

@router.get("/notices")
def list_notices(before: int | None = Query(None, ge=0), kind: str | None = Query(None, max_length=20), limit: int = Query(30, ge=1, le=100),
                 beforeId: str | None = Query(None, max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Keyset paging: pass the last item's `at` as `before` and its id as `beforeId` (several can share a millisecond)."""
    q = select(M.Notice).where(M.Notice.user_id == u.id)
    if kind == "unread": q = q.where(M.Notice.read == False)  # noqa: E712
    elif kind: q = q.where(M.Notice.kind == kind)
    if before is not None: q = q.where(or_(M.Notice.at < before, and_(M.Notice.at == before, M.Notice.id < beforeId)) if beforeId else M.Notice.at < before)
    from .config_resolver import resolve
    from .push import GLOW_ONLY, HUSH_NAMED
    on = resolve(db, u)["modules"]      # a side the admin switched off: its notices are kept and come back with it; account, money and safety ones always show
    if on.get("chat") is not True: q = q.where(M.Notice.kind.not_in(HUSH_NAMED - {"orbit", "mention"} | {"screenshot", "mood"}), or_(M.Notice.module != "chat", M.Notice.kind.not_in(GLOW_ONLY | {"mention"})))
    if on.get("social") is not True: q = q.where(or_(M.Notice.module == "chat", M.Notice.kind.not_in(GLOW_ONLY | {"mention"})))
    rows = db.scalars(q.order_by(M.Notice.at.desc(), M.Notice.id.desc()).limit(limit + 1)).all()
    from .duress import visible_notices; rows = visible_notices(db, u.id, rows)
    from .notify_look import why_of, why_on; why = why_on(db, u)
    return {"items": [_notice_json(n) | ({"why": why_of(n)} if why else {}) for n in rows[:limit]], "nextBefore": rows[limit - 1].at if len(rows) > limit else None, "nextBeforeId": rows[limit - 1].id if len(rows) > limit else None}

@router.delete("/notices/{nid}")
def delete_notice(nid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    n = db.get(M.Notice, nid)
    if not n or n.user_id != u.id: raise HTTPException(404, "Not found")
    db.delete(n); db.commit(); return {"ok": True}

@router.delete("/notices")
def clear_read_notices(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    n = db.execute(delete(M.Notice).where(M.Notice.user_id == u.id, M.Notice.read == True)).rowcount  # noqa: E712
    db.commit(); return {"deleted": n}

# ---------- Hoods: kick / ban ----------
RANK = {"member": 0, "moderator": 1, "admin": 2, "owner": 3}
class BanIn(BaseModel): reason: str = Field(default="", max_length=200)

def _moderate(db: Session, tid: str, uid: str, u: M.User):
    db.get(M.Town, tid, with_for_update=True)          # before any member is read: not while the Hood is being handed over
    from .routes_chat import get_town
    t, mem = get_town(db, tid, u)
    if not mem or RANK.get(mem.role, 0) < 1: raise HTTPException(403, "Only Hood moderators, admins and the owner can do this")
    if uid == u.id: raise HTTPException(409, "You can't remove yourself — use Leave")
    target = db.get(M.TownMember, (t.id, uid))
    if target and RANK.get(target.role, 0) >= RANK[mem.role]: raise HTTPException(403, "You can only remove members ranked below you")
    return t, target

@router.post("/towns/{tid}/members/{uid}/kick")
def kick(tid: str, uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t, target = _moderate(db, tid, uid, u)
    if not target: raise HTTPException(404, "Not a member")
    db.delete(target); from .group_perms import left; left(db, t.id, uid)
    if t.invite_code:                                                     # sweep 4: a kicked member can't walk back in with the old code
        from .routes_chat import new_code; t.invite_code = new_code()
    audit(db, u.handle, "town.kick", f"{t.id} {uid}"); db.commit(); return {"ok": True}

@router.post("/towns/{tid}/members/{uid}/ban")
def ban(tid: str, uid: str, b: BanIn | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t, target = _moderate(db, tid, uid, u)
    if not db.get(M.User, uid): raise HTTPException(404, "Unknown user")
    if target: db.delete(target)
    from .group_perms import left; left(db, t.id, uid)
    if not db.get(M.TownBan, (t.id, uid)): db.add(M.TownBan(town_id=t.id, user_id=uid, by=u.id, reason=(b.reason if b else "")))
    audit(db, u.handle, "town.ban", f"{t.id} {uid}"); db.commit(); return {"ok": True}

@router.delete("/towns/{tid}/bans/{uid}")
def unban(tid: str, uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t, _ = _moderate(db, tid, uid, u)
    row = db.get(M.TownBan, (t.id, uid))
    if not row: raise HTTPException(404, "Not banned")
    me, by = db.get(M.TownMember, (t.id, u.id)), db.get(M.TownMember, (t.id, row.by))
    if by and RANK.get(by.role, 0) > RANK.get(me.role if me else "member", 0): raise HTTPException(403, "Only someone ranked at least as high as who banned them can lift it")   # sweep 4
    db.delete(row); audit(db, u.handle, "town.unban", f"{t.id} {uid}"); db.commit(); return {"ok": True}

@router.get("/towns/{tid}/bans")
def list_bans(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_chat import get_town
    t, mem = get_town(db, tid, u)
    if not mem or RANK.get(mem.role, 0) < 1: raise HTTPException(403, "Moderators only")
    rows = db.scalars(select(M.TownBan).where(M.TownBan.town_id == t.id).order_by(M.TownBan.at.desc())).all()
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({r.user_id for r in rows})))} if rows else {}
    return [{"user": user_json(users[r.user_id]), "reason": r.reason, "at": r.at} for r in rows if r.user_id in users]

@router.get("/towns/{tid}/members")
def list_members(tid: str, offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Members of a Hood, highest role first (members only)."""
    from sqlalchemy import case, func
    from .routes_chat import get_town
    t, mem = get_town(db, tid, u)
    if not mem: raise HTTPException(403, "Join this Hood to see its members")
    from .leaving import hidden_from
    rank = case({"owner": 0, "admin": 1, "moderator": 2}, value=M.TownMember.role, else_=3)
    rows = db.scalars(select(M.TownMember).where(M.TownMember.town_id == t.id).order_by(rank, M.TownMember.at).offset(offset).limit(limit + 1)).all()
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({r.user_id for r in rows})))} if rows else {}
    total = db.scalar(select(func.count()).select_from(M.TownMember).where(M.TownMember.town_id == t.id))
    return {"total": total, "items": [{"user": user_json(users[r.user_id]), "role": r.role, "at": r.at, "me": r.user_id == u.id} for r in rows[:limit] if r.user_id in users and not hidden_from(u, users[r.user_id])],
            "nextOffset": offset + limit if len(rows) > limit else None}

# ---------- Signature features (each behind an admin switch) ----------
def _on(db: Session, u: M.User, key: str):
    from .realtime import feature
    if not feature(db, u, key): raise HTTPException(403, "This feature is switched off")

# Echo — 10-second voice reactions on posts
ECHO_MAX_SEC = 10
class EchoIn(BaseModel):
    url: str = Field(min_length=3, max_length=200); durationSec: int = Field(ge=1, le=60)

def _echo_json(db: Session, e: M.Echo, me: M.User) -> dict:
    by = db.get(M.User, e.by)
    return {"id": e.id, "postId": e.post_id, "user": user_json(by) if by else None, "url": e.url, "durationSec": e.duration_sec, "at": e.at, "mine": e.by == me.id}

@router.post("/posts/{pid}/echoes")
def add_echo(pid: str, b: EchoIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_feed import viewable_post
    _on(db, u, "echoes"); p = viewable_post(db, pid, u)
    mf = db.get(M.MediaFile, b.url.split("/")[-1].split(".")[0])
    if not mf or mf.owner_id != u.id: raise HTTPException(400, "Upload the voice clip first")
    if mf.kind != "audio": raise HTTPException(400, "An Echo must be an audio clip")
    dur = mf.duration_sec or b.durationSec
    from .user_app import setting
    mx = int(setting(db, "limits.echoMaxSec", u) or ECHO_MAX_SEC)   # R96: admin value (default 10)
    if dur > mx + 0.5: raise HTTPException(400, f"Echoes are up to {mx} seconds")
    if db.scalar(select(func.count()).select_from(M.Echo).where(M.Echo.post_id == p.id, M.Echo.by == u.id)) >= 3: raise HTTPException(429, "Up to 3 Echoes per post")
    e = M.Echo(post_id=p.id, by=u.id, url=b.url, duration_sec=int(round(dur))); db.add(e)
    if p.author_id != u.id: db.add(M.Notice(user_id=p.author_id, kind="reaction", title=f"{u.name} left a voice reply on your post", body="10-second voice reaction", route="Comments", params={"id": p.id}))
    db.commit(); return _echo_json(db, e, u)

@router.get("/posts/{pid}/echoes")
def list_echoes(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_feed import viewable_post, blocked_ids
    _on(db, u, "echoes"); p = viewable_post(db, pid, u)
    from .leaving import away_sql
    ok = M.Echo.by.in_([u.id, p.author_id]) if p.audience == "chosen" and p.author_id != u.id else True      # nobody but the author learns who else was chosen
    rows = list(db.scalars(select(M.Echo).where(M.Echo.post_id == p.id, ok, away_sql(M.Echo.by, u.id)).order_by(M.Echo.at.desc()).limit(100)))   # in the query: hidden echoes no longer use up the 100
    return [_echo_json(db, e, u) for e in rows]

@router.delete("/echoes/{eid}")
def delete_echo(eid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    e = db.get(M.Echo, eid); p = db.get(M.Post, e.post_id) if e else None
    if not e or not p: raise HTTPException(404, "Echo not found")
    if u.id not in (e.by, p.author_id): raise HTTPException(403, "Only the speaker or the post's author can delete this")
    db.delete(e); db.commit(); return {"ok": True}

# Mood Ring — each person's live Mood as a ring colour on their avatar
@router.get("/moods/rings")
def mood_rings(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """{userId: {bg, moji, at}} for the newest active Mood of each person whose Moods I can see."""
    _on(db, u, "moodRing")
    from .routes_chat import list_status
    out: dict = {}
    for s in list_status(limit=100, u=u, db=db):
        uid = u.id if s["by"] == "me" else s["by"]
        if uid and uid not in out: out[uid] = {"bg": s.get("bg"), "moji": s.get("moji"), "kind": s.get("kind"), "at": s.get("at")}
    return out

# Feed Dial — the user tunes their own For You: friends <-> discover, calm <-> hype
class DialIn(BaseModel):
    friends: float = Field(ge=0, le=1); hype: float = Field(ge=0, le=1)
    boosts: bool | None = None  # Spark Boost: False = never show me boosted posts (kept when omitted)

@router.get("/me/feed-dial")
def get_dial(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "feedDial"); d = (u.social or {}).get("feedDial") or {}
    return {"friends": d.get("friends", 0.5), "hype": d.get("hype", 0.5), "boosts": d.get("boosts", True)}

@router.put("/me/feed-dial")
def put_dial(b: DialIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh; fresh(db, u)
    _on(db, u, "feedDial")
    old = (u.social or {}).get("feedDial") or {}
    boosts = old.get("boosts", True) if b.boosts is None else b.boosts
    u.social = {**(u.social or {}), "feedDial": {"friends": round(b.friends, 2), "hype": round(b.hype, 2), "boosts": boosts}}; db.commit()
    return {"friends": round(b.friends, 2), "hype": round(b.hype, 2), "boosts": boosts}

# ---------- Mood Circle: mute someone's Moods ----------
@router.get("/me/mood-mutes")
def mood_mutes(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(M.MoodMute).where(M.MoodMute.user_id == u.id).order_by(M.MoodMute.at.desc())).all()
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({r.muted_id for r in rows})))} if rows else {}
    return [{"user": user_json(users[r.muted_id]), "at": r.at} for r in rows if r.muted_id in users]

@router.post("/me/mood-mutes/{uid}")
def mute_moods(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if uid == u.id or not db.get(M.User, uid[:40]): raise HTTPException(404, "Unknown user")
    if not db.get(M.MoodMute, (u.id, uid)): db.add(M.MoodMute(user_id=u.id, muted_id=uid)); db.commit()
    return {"ok": True}

@router.delete("/me/mood-mutes/{uid}")
def unmute_moods(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    row = db.get(M.MoodMute, (u.id, uid[:40]))
    if row: db.delete(row); db.commit()
    return {"ok": True}

# ---------- Hood Watch: rules, join approvals, moderator deletes (features.hoodWatch) ----------
def _mod(db: Session, tid: str, u: M.User, min_rank: int = 1):
    from .routes_chat import get_town
    from .realtime import feature
    if not feature(db, u, "hoodWatch"): raise HTTPException(403, "Hood moderation tools are switched off")
    t, mem = get_town(db, tid, u)
    if not mem or RANK.get(mem.role, 0) < min_rank: raise HTTPException(403, "Only Hood moderators, admins and the owner can do this")
    return t, mem

class HoodSettingsIn(BaseModel):
    rules: str | None = Field(default=None, max_length=2000); approval: bool | None = None
    name: str | None = Field(default=None, min_length=3, max_length=60); about: str | None = Field(default=None, max_length=500)

@router.patch("/towns/{tid}/settings")
def hood_settings(tid: str, b: HoodSettingsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t, _ = _mod(db, tid, u, 2)  # admins + owner
    if b.rules is not None: t.rules = b.rules.strip() or None
    if b.approval is not None: t.approval = b.approval
    if b.name is not None or b.about is not None:
        name = " ".join(b.name.split()) if b.name is not None else t.name
        if len(name) < 3: raise HTTPException(400, "A name has at least 3 letters")
        from .job_board import _clean
        _clean(name if name != t.name else None, b.about if b.about != t.about else None); t.name = name       # only what changed
        if b.about is not None: t.about = b.about.strip()
    audit(db, u.handle, "town.settings", f"{t.id} rules={'yes' if t.rules else 'no'} approval={t.approval}"); db.commit()
    from .routes_chat import town_json
    return town_json(db, t, u)

class HoodOwnerIn(BaseModel): uid: str = Field(min_length=1, max_length=40)

@router.post("/towns/{tid}/owner")
def hood_owner(tid: str, b: HoodOwnerIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The owner hands the Hood to one of its admins and stays as an admin. Before this an owner could never leave."""
    db.get(M.Town, tid, with_for_update=True)          # one hand-over at a time
    t, mem = _mod(db, tid, u, 3); new = db.get(M.TownMember, (t.id, b.uid)); who = db.get(M.User, b.uid)
    from .leaving import gone_for
    from .v2common import blocked_between
    if not new or not who or new.role != "admin" or who.suspended or blocked_between(db, u.id, who.id) or gone_for(u, who): raise HTTPException(409, "Pick one of the Hood's admins")
    mem.role, new.role, t.owner_id = "admin", "owner", who.id
    db.add(M.Notice(user_id=who.id, kind="system", title=f"You now run the local group {t.name}", body=f"{u.name} handed it to you.")); audit(db, u.handle, "town.owner", f"{t.id} -> {who.id}"); db.commit()
    from .routes_chat import town_json
    return town_json(db, t, u)

@router.get("/towns/{tid}/requests")
def hood_requests(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t, _ = _mod(db, tid, u)
    rows = db.scalars(select(M.TownJoinRequest).where(M.TownJoinRequest.town_id == t.id).order_by(M.TownJoinRequest.at)).all()
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({r.user_id for r in rows})))} if rows else {}
    return [{"user": user_json(users[r.user_id]), "note": r.note, "at": r.at} for r in rows if r.user_id in users]

@router.post("/towns/{tid}/requests/{uid}/{decision}")
def hood_decide(tid: str, uid: str, decision: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if decision not in ("approve", "reject"): raise HTTPException(400, "approve or reject")
    t, _ = _mod(db, tid, u)
    r = db.get(M.TownJoinRequest, (t.id, uid[:40]))
    if not r: raise HTTPException(404, "No pending request")
    db.delete(r)
    from .leaving import gone_for
    from .campus_buzz import may_enter      # L997: nobody under 18 enters a campus Town
    who = db.get(M.User, r.user_id); was = db.get(M.TownMember, (t.id, r.user_id))
    joined = decision == "approve" and not was and not db.get(M.TownBan, (t.id, r.user_id)) and not gone_for(u, who) and may_enter(db, t, who)      # banned or gone since asking: not let in
    if joined: db.add(M.TownMember(town_id=t.id, user_id=r.user_id, role="member"))
    from .v2common import chat_notice
    if who and not gone_for(None, who):      # told what really happened: never "Welcome" to somebody who wasn't let in
        chat_notice(db, r.user_id, "town", f"{'Welcome to' if joined or was else 'Not approved for'} {t.name}", "", "TownRoom" if joined or was else "Towns", {"id": t.id})
    audit(db, u.handle, f"town.request_{decision}", f"{t.id} {uid}"); db.commit(); return {"ok": True}

@router.delete("/towns/{tid}/messages/{mid}")
def hood_delete_message(tid: str, mid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t, _ = _mod(db, tid, u)
    m = db.get(M.TownMessage, mid[:40]); ch = db.get(M.TownChannel, m.channel_id) if m else None
    if not m or not ch or ch.town_id != t.id: raise HTTPException(404, "Message not found")
    db.delete(m); audit(db, u.handle, "town.message_delete", f"{t.id} {mid} by {m.sender}"); db.commit(); return {"ok": True}

@router.delete("/towns/{tid}/board/{bid}")
def hood_delete_board(tid: str, bid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t, _ = _mod(db, tid, u)
    x = db.get(M.TownBoard, bid[:40])
    if not x or x.town_id != t.id: raise HTTPException(404, "Board post not found")
    from .town_board import forget_post; forget_post(db, x.id)     # L1025: its pin and comments go with it
    db.delete(x); audit(db, u.handle, "town.board_delete", f"{t.id} {bid}"); db.commit(); return {"ok": True}
