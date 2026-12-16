"""Trial videos (owner 16 Dec 2026, "OK all"): a video is shown to people who don't follow its author first. features.trialVideo, OFF, and the person's own off switch.

Post.audience "trial": its author, and adults who aren't the author's follower or friend (someone who follows because of it, i.e. since it began, keeps it). Never on the profile,
the website or any list that asks for "public". It runs for limits.trialHours; after that nobody new sees it and the author decides: share with everyone, or end (Only me).
Nothing is shared by itself. Numbers are real counts only; the comparison is said only when there is enough to compare.

  GET  /me/trials                      mine: running, over, shared, ended, with views, likes and new followers
  POST /posts/{pid}/trial/share        everyone, dated now
  POST /posts/{pid}/trial/end          Only me
KV ns "trialvid", key <post id>: {owner, at, until, end?}."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import audit, current_user
from . import models as M

SHORT, LONG = 24, 168      # hours: the shortest and longest choice in Settings (user_app.py)
NAME, NS, AUD = "trialVideo", "trialvid", "trial"
BASE["features"].setdefault(NAME, False); META[NAME] = ("glow", "vibeloop5", "normal", [])
router = APIRouter(tags=["trial-videos"])


def on(db: Session, u: M.User) -> bool:
    from .adult import is_known_adult
    from .feature_center import may
    from .realtime import feature
    return feature(db, u, NAME) is True and may(db, u, NAME) and is_known_adult(u)

def _row(db: Session, pid: str) -> dict:
    r = db.get(M.KV, (NS, pid)); return r.value if r and isinstance(r.value, dict) else {}

def _running(db: Session, uid: str) -> int:
    return db.scalar(select(func.count()).select_from(M.Post).join(M.KV, (M.KV.ns == NS) & (M.KV.key == M.Post.id)).where(M.Post.author_id == uid, M.Post.audience == AUD, M.Post.hidden == False)) or 0  # noqa: E712

def check_create(db: Session, u: M.User, video: bool, planned: bool, collab: bool) -> None:
    from .private_account import is_private
    from .user_app import limit
    if not on(db, u): raise HTTPException(403, "Trial videos aren't available")
    if not video: raise HTTPException(400, "Only a video can be tried on new people first")
    if planned: raise HTTPException(400, "A trial starts now. Take the planned time off")
    if collab: raise HTTPException(400, "A trial video has no collaborator")
    if is_private(u): raise HTTPException(400, "Your account is private, so new people can't see your videos")
    db.get(M.User, u.id, with_for_update=True)
    if _running(db, u.id) >= (n := limit(db, "limits.trialMost", 5, 1, 50, user=u)): raise HTTPException(409, f"You can run up to {n} trials at once. Share or end one first")

def begin(db: Session, p: M.Post, u: M.User) -> None:
    from .user_app import limit
    now = M.now_ms(); db.merge(M.KV(ns=NS, key=p.id, value={"owner": u.id, "at": now, "until": now + limit(db, "limits.trialHours", 72, SHORT, LONG, user=u) * 3_600_000}))

def may_see(db: Session, p: M.Post, me: M.User) -> bool:
    """For can_see(): one that lost its row, or whose time is over, is nobody's but the author's. The switch OFF closes running ones too."""
    from .adult import is_known_adult
    from .realtime import feature
    v = _row(db, p.id)
    if p.author_id == me.id: return True
    if not v or v.get("end") or v.get("until", 0) <= M.now_ms() or not is_known_adult(me) or feature(db, me, NAME) is not True: return False
    f = db.get(M.Edge, (me.id, "follow", p.author_id))
    if f and f.at < v["at"]: return False
    from .v2common import are_friends
    return not are_friends(db, me.id, p.author_id)

def _usual(db: Session, u: M.User, p: M.Post) -> str | None:
    """Likes for every view against the middle of the author's last public videos. Only with at least 5 videos and 50 views on each side."""
    rows = db.execute(select(M.Post.id, M.Post.views).where(M.Post.author_id == u.id, M.Post.media_kind == "video", M.Post.audience == "public", M.Post.hidden == False, M.Post.id != p.id, M.Post.views >= 50)  # noqa: E712
                      .order_by(M.Post.at.desc()).limit(10)).all()
    if len(rows) < 5 or (p.views or 0) < 50: return None
    likes = dict(db.execute(select(M.PostReaction.post_id, func.count()).where(M.PostReaction.post_id.in_([r[0] for r in rows] + [p.id])).group_by(M.PostReaction.post_id)).all())
    usual = sorted(likes.get(i, 0) / v for i, v in rows)[len(rows) // 2]; this = likes.get(p.id, 0) / p.views
    return "better" if this > usual * 1.1 else "lower" if this < usual * 0.9 else "same"

@router.get("/me/trials")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not on(db, u): raise HTTPException(404, "Not available")
    now = M.now_ms(); out = []
    for p, v in db.execute(select(M.Post, M.KV.value).join(M.KV, (M.KV.ns == NS) & (M.KV.key == M.Post.id)).where(M.Post.author_id == u.id, M.Post.hidden == False).order_by(M.KV.value["at"].as_string().desc()).limit(50)):  # noqa: E712
        state = ("over" if v["until"] <= now else "running") if p.audience == AUD else "shared" if v.get("how") == "shared" or p.audience == "public" else "ended"
        stop = v.get("end") or min(now, v["until"])
        out.append({"id": p.id, "text": p.text, "mediaUrl": p.media_url, "state": state, "at": v["at"], "until": v["until"], "views": p.views or 0,
                    "likes": db.scalar(select(func.count()).select_from(M.PostReaction).where(M.PostReaction.post_id == p.id)) or 0,
                    "followers": db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.kind == "follow", M.Edge.target == u.id, M.Edge.at >= v["at"], M.Edge.at <= stop)) or 0,
                    "compared": _usual(db, u, p) if p.audience == AUD else None})
    return {"items": out}

def _mine(db: Session, pid: str, u: M.User) -> tuple[M.Post, M.KV]:
    p = db.get(M.Post, pid, with_for_update=True); r = db.get(M.KV, (NS, pid))
    if not p or p.author_id != u.id or p.hidden or p.audience != AUD or not r: raise HTTPException(404, "Not a trial of yours")
    return p, r

@router.post("/posts/{pid}/trial/share")
def share(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import rji_shield, safety_words
    from .social_notify import mentions
    from .v2common import publishing_open
    publishing_open(db); p, r = _mine(db, pid, u); now = M.now_ms()
    r.value = {**r.value, "end": now, "how": "shared"}; p.audience = "public"; p.at = now
    mentions(db, p.text, u, p, "in a post"); safety_words.post(db, u, p); audit(db, u.handle, "post.trial.share", pid); db.commit(); rji_shield.after_post(db, p, u)
    return {"audience": "public"}

@router.post("/posts/{pid}/trial/end")
def end(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p, r = _mine(db, pid, u); r.value = {**r.value, "end": M.now_ms(), "how": "ended"}; p.audience = "quiet"; db.commit()
    return {"audience": "quiet"}
