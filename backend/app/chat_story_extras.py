"""Small additions to chats, Stories and comments (owner 16 Dec, yes to the features page). Each has its own switch, all OFF: while one is
off its routes answer 404 and nothing else changes. They extend what is there: a play-once voice note is a Zap with sound, a chat's
history rule sits on the group, the person's own choices are in /me/extras.

  groupHistory    how much a new member of a group may read    GET/PUT /conv/{cid}/history; since() is asked by every reader of messages
  voiceOnce       a voice note that plays once                 MsgIn viewOnce + kind voice (routes_chat.send_into, open_once)
  replyPrivately  answer a group message in a chat of two      MsgIn privateReplyTo
  storyComments   comments under a Story, gone with it         GET/POST /sparks/{sid}/comments, DELETE /sparks/{sid}/comments/{id}
  photoComment    a comment about one photo of a set           main.comment slide; routes_feed.list_comments slide
  yourActivity    my likes and comments, and taking back many  GET /me/activity, POST /me/activity/remove"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_, delete, func, not_, select, true, update
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit
from .realtime import feature
from .security import current_user

for _n, _side in (("groupHistory", "hush"), ("voiceOnce", "hush"), ("replyPrivately", "hush"), ("storyComments", "glow"), ("photoComment", "glow"), ("yourActivity", "glow"), ("clearChat", "hush")):
    BASE["features"].setdefault(_n, False); META[_n] = (_side, "vibeloop2", "normal", [])
router = APIRouter(tags=["extras"])
COMMENT, SLIDE, MINE_MAX, RULES_MAX, REMOVE_MAX = "storycomment", "comment_slide", 5, 50, 100
ONCE_DAYS = 14


def need(db: Session, u: M.User, key: str) -> None:
    if not feature(db, u, key): raise HTTPException(404, "Not available")


# ---------- how much a new member may read ----------
# The group keeps [{from, n}]: from that moment on, a person who joins reads the last n messages from before they joined (None = all).
# A later choice never opens or closes anything for people who are already in. Works on with the switch off: closing stays closed.
def _rules(c: M.Conv) -> list[dict]: return ((c.state or {}).get("_g") or {}).get("history") or []

def since(db: Session, c: M.Conv | None, uid: str) -> int:
    """The time of the oldest message this member may read; 0 = everything. Also "Clear chat" (clearChat): only for the person who cleared."""
    cleared = int(((c.state or {}).get(uid) or {}).get("clearedAt") or 0) if c is not None else 0
    return max(cleared, _group_since(db, c, uid))

def _group_since(db: Session, c: M.Conv | None, uid: str) -> int:
    if c is None or not c.group or not (rules := _rules(c)): return 0
    from .models_conv_members import ConvMember
    joined = db.scalar(select(ConvMember.joined_at).where(ConvMember.conv_id == c.id, ConvMember.user_id == uid))
    if not joined: return 0
    rule = next((r for r in reversed(rules) if r["from"] <= joined), None)
    if rule is None or rule["n"] is None or uid == c.created_by: return 0
    if not rule["n"]: return joined
    at = db.scalar(select(M.ChatMsg.at).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.at < joined, M.ChatMsg.kind != "system", M.ChatMsg.deleted == False)  # noqa: E712
                   .order_by(M.ChatMsg.at.desc(), M.ChatMsg.id.desc()).offset(rule["n"] - 1).limit(1))
    return at or 0

def may_read(db: Session, convs, uid: str):
    """The same rule as one SQL condition, for a read across chats."""
    cuts = [(c.id, s) for c in convs if (s := since(db, c, uid))]
    return and_(*[not_(and_(M.ChatMsg.conv_id == i, M.ChatMsg.at < s)) for i, s in cuts]) if cuts else true()

@router.post("/conv/{cid}/clear")
def clear_chat(cid: str, u: M.User = Depends(write_limit("edge")), db: Session = Depends(get_db)):
    """Clear chat (switch clearChat, OFF): every message so far leaves MY copy; the others keep theirs. Copies already received stay with them."""
    from .routes_chat import get_conv, set_state
    need(db, u, "clearChat"); c = get_conv(db, cid, u); set_state(c, u.id, clearedAt=M.now_ms()); db.commit()
    return {"ok": True, "note": "Cleared for you. Other people keep their copies."}

class HistoryIn(BaseModel): messages: Literal["new", "25", "100", "all"]
N = {"new": 0, "25": 25, "100": 100, "all": None}

def _history(c: M.Conv) -> dict:
    n = _rules(c)[-1]["n"] if _rules(c) else None
    return {"messages": next(k for k, v in N.items() if v == n)}

@router.get("/conv/{cid}/history")
def get_history(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_groups import group
    c = group(db, cid, u); need(db, u, "groupHistory"); return _history(c)

@router.put("/conv/{cid}/history")
def put_history(cid: str, b: HistoryIn, u: M.User = Depends(write_limit("edge")), db: Session = Depends(get_db)):
    from .routes_groups import changed, group, need_admin, save
    c = group(db, cid, u); need(db, u, "groupHistory"); need_admin(c, u); db.refresh(c, with_for_update=True)
    if _history(c)["messages"] == b.messages: return _history(c)
    g = dict((c.state or {}).get("_g") or {}); rules = _rules(c)
    if len(rules) >= RULES_MAX: raise HTTPException(409, "This was changed too many times in this group")
    g["history"] = [*rules, {"from": M.now_ms(), "n": N[b.messages]}]; save(c, g)
    said = {"new": "only messages sent after they join", "25": "the last 25 messages", "100": "the last 100 messages", "all": "all earlier messages"}[b.messages]
    changed(db, c, u, f"{u.name} changed this group: new members can read {said}"); return _history(c)


# ---------- answer a group message in a chat of two ----------
def private_reply(db: Session, c: M.Conv, u: M.User, mid: str) -> dict:
    """The ref of a message in our chat of two that answers the other person's words in a group we are both in."""
    need(db, u, "replyPrivately")
    from .routes_chat import get_msg
    m, g = get_msg(db, mid, u)
    if c.group or not g.group or m.sender == u.id or m.sender not in c.members or m.sender not in g.members: raise HTTPException(400, "You can only answer someone from a group you are both in")
    if m.deleted or m.enc or m.kind in ("viewonce", "snap", "system"): raise HTTPException(409, "This message can't be answered privately")
    return {"type": "groupReply", "id": m.id, "group": g.title, "text": m.text[:200], "kind": m.kind}      # their own words, back to them


# ---------- comments under a Story ----------
class StoryCommentIn(BaseModel): text: str = Field(min_length=1, max_length=200)

def _may_comment(db: Session, a: M.User, u: M.User) -> bool:
    from .social_extras import PREFS, _v
    from .v2common import are_friends
    w = _v(db, PREFS, a.id).get("storyComments", "friends")
    return a.id == u.id or w == "all" or (w == "friends" and are_friends(db, a.id, u.id))

def _rows(db: Session, sid: str): return db.scalars(select(M.KV).where(M.KV.ns == COMMENT, M.KV.key.startswith(f"{sid}:", autoescape=True))).all()

@router.get("/sparks/{sid}/comments")
def story_comments(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .leaving import Away
    from .routes_v6 import live_spark
    from .v2common import user_json
    need(db, u, "storyComments"); s = live_spark(db, sid, u); a = db.get(M.User, s.author_id)
    rows = sorted((r for r in _rows(db, s.id) if not r.value.get("held") or u.id in (r.value["by"], s.author_id)), key=lambda r: r.value["at"])
    ids = {r.value["by"] for r in rows}; away = Away(db, u).load(ids)
    people = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(ids), M.User.suspended == False))} if ids else {}  # noqa: E712
    return {"items": [{"id": r.key.split(":", 1)[1], "text": r.value["text"], "at": r.value["at"], "user": user_json(people[r.value["by"]]), "mine": r.value["by"] == u.id,
                       "canRemove": u.id in (r.value["by"], s.author_id), **({"held": True} if r.value.get("held") and u.id == s.author_id else {})}
                      for r in rows if r.value["by"] in people and r.value["by"] not in away][-200:], "may": _may_comment(db, a, u)}

@router.post("/sparks/{sid}/comments")
def add_story_comment(sid: str, b: StoryCommentIn, u: M.User = Depends(write_limit("comment")), db: Session = Depends(get_db)):
    from .private_account import holds
    from .routes_trust import assert_not_restricted
    from .routes_v6 import live_spark
    from .v2common import publishing_open
    need(db, u, "storyComments"); publishing_open(db); assert_not_restricted(u); s = live_spark(db, sid, u); a = db.get(M.User, s.author_id, with_for_update=True)
    if not _may_comment(db, a, u): raise HTTPException(403, "This person chose who can comment on their stories")
    text = b.text.strip()
    if not text: raise HTTPException(400, "Write something")
    if a.id != u.id and sum(r.value["by"] == u.id for r in _rows(db, s.id)) >= MINE_MAX: raise HTTPException(409, f"You can leave {MINE_MAX} comments on one story")
    cid = M.nid("sc"); held = holds(db, a, u, text)
    db.add(M.KV(ns=COMMENT, key=f"{s.id}:{cid}", value={"by": u.id, "text": text, "at": M.now_ms(), "held": held}))
    if a.id != u.id and not held:
        from .social_notify import activity; activity(db, a.id, u, "comment", "commented on your story", "Sparks", {"id": s.id}, text)
    db.commit(); return {"id": cid}

@router.delete("/sparks/{sid}/comments/{cid}")
def drop_story_comment(sid: str, cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Its writer or the Story's author; works with the switch off too."""
    s = db.get(M.Spark, sid[:40]); r = db.get(M.KV, (COMMENT, f"{sid[:40]}:{cid[:40]}"))
    if not s or not r or u.id not in (r.value.get("by"), s.author_id): raise HTTPException(404, "Comment not found")
    db.delete(r); db.commit(); return {"ok": True}

def purge(db: Session) -> int:
    """Comments go with their Story: ended, or taken away."""
    sid = func.split_part(M.KV.key, ":", 1)
    live = select(M.Spark.id).where((M.Spark.expires_at.is_(None)) | (M.Spark.expires_at > M.now_ms()))
    n = db.execute(delete(M.KV).where(M.KV.ns == COMMENT, sid.not_in(live)).execution_options(synchronize_session=False)).rowcount; db.commit(); return n


# ---------- a comment about one photo of a set ----------
def photos(p: M.Post) -> int:
    return len(p.media or [])

def put_slide(db: Session, u: M.User, p: M.Post, cid: str, slide) -> None:
    """slide: 1 for the first photo. Called before the comment is stored, so a wrong number stores nothing."""
    if slide is None: return
    need(db, u, "photoComment")
    if not isinstance(slide, int) or isinstance(slide, bool) or not 1 <= slide <= photos(p) or photos(p) < 2: raise HTTPException(400, "That photo isn't in this post")
    db.add(M.KV(ns=SLIDE, key=cid, value={"by": u.id, "n": slide}))

def slides(db: Session, u: M.User, ids: list[str]) -> dict[str, int]:
    if not ids or not feature(db, u, "photoComment"): return {}
    return {k.key: k.value["n"] for k in db.scalars(select(M.KV).where(M.KV.ns == SLIDE, M.KV.key.in_(ids)))}

def on_slide(n: int):
    return M.Comment.id.in_(select(M.KV.key).where(M.KV.ns == SLIDE, M.KV.value["n"].as_integer() == n))


# ---------- my activity ----------
@router.get("/me/activity")
def my_activity(cursor: int = Query(0, ge=0), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Counts, and my comments, newest first. My likes are in /me/likes, my posts in /users/me/posts."""
    need(db, u, "yourActivity")
    n = lambda t, c: db.scalar(select(func.count()).select_from(t).where(c)) or 0
    rows = db.execute(select(M.Comment, M.Post.text).join(M.Post, M.Post.id == M.Comment.post_id).where(M.Comment.by == u.id)
                      .order_by(M.Comment.at.desc(), M.Comment.id).offset(cursor).limit(41)).all()
    return {"likes": n(M.PostReaction, M.PostReaction.user_id == u.id), "comments": n(M.Comment, M.Comment.by == u.id), "posts": n(M.Post, M.Post.author_id == u.id), "most": REMOVE_MAX,
            "items": [{"id": c.id, "postId": c.post_id, "text": c.text, "photo": bool(c.media_url), "at": c.at, "on": _title(db, c.post_id, t, u)} for c, t in rows[:40]],
            "nextCursor": cursor + 40 if len(rows) > 40 else None}

def _title(db: Session, pid: str, text: str, u: M.User) -> str:
    """What I may still see of the post; my own comment stays mine to find and remove."""
    from .routes_feed import viewable_post
    try: viewable_post(db, pid, u); return text[:60]
    except HTTPException: return ""

class RemoveIn(BaseModel):
    comments: list[str] = Field(default=[], max_length=REMOVE_MAX); likes: list[str] = Field(default=[], max_length=REMOVE_MAX)

@router.post("/me/activity/remove")
def remove_many(b: RemoveIn, u: M.User = Depends(write_limit("edge")), db: Session = Depends(get_db)):
    """Takes back my own comments and likes. Somebody else's are left alone and not counted."""
    need(db, u, "yourActivity")
    mine = list(db.scalars(select(M.Comment.id).where(M.Comment.id.in_(b.comments), M.Comment.by == u.id))) if b.comments else []
    if mine:
        db.execute(update(M.Comment).where(M.Comment.reply_to.in_(mine)).values(reply_to=None)); db.execute(delete(M.KV).where(M.KV.ns == SLIDE, M.KV.key.in_(mine)))
        db.execute(delete(M.Comment).where(M.Comment.id.in_(mine)))
    likes = db.execute(delete(M.PostReaction).where(M.PostReaction.user_id == u.id, M.PostReaction.post_id.in_(b.likes))).rowcount if b.likes else 0
    db.commit(); return {"comments": len(mine), "likes": likes}
