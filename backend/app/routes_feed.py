"""v4 paged feed + comments (paged list, delete, like). /bootstrap stays as is."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select, func, case, delete, update, or_
from sqlalchemy.orm import Session
from .db import get_db
from . import plain_json
from . import models as M
from .security import current_user
from .serial import post_json, posts_json, me_id
from .v2common import user_json

router = APIRouter()
PAGE = 20

def can_see(db: Session, p: M.Post, me: M.User, circles: set | None = None, hidden: set | None = None, skip_audience: bool = False) -> bool:
    """Audience "circle" = the author's Inner Circle (friends.close). circles = preloaded authors whose circle I'm in.
    v6: private profiles → accepted followers only. hidden = preloaded routes_v6.hidden_private().
    skip_audience (L744 private links): the author chose who gets the link, so only the audience steps are skipped (who it was for, a
    private profile, members); scheduling, the author's deletion and leaving still count."""
    if p.author_id == me.id: return True
    if p.audience == "quiet" and not skip_audience: return False      # "Only me" in the app: its author, nobody else by any read (staff only through a report or a case)
    if p.audience == "chosen":      # chosen people (chosen_posts): asked first and also for a private link; what follows still counts
        from .chosen_posts import may_see as chosen
        if not chosen(db, p, me): return False
    if p.audience == "trial":      # trial videos: people who don't follow the author yet, while it runs; what follows still counts
        from .trial_videos import may_see as trial
        if not trial(db, p, me): return False
    if p.publish_at is not None: return False  # scheduled: only the author until it goes live
    from .v2common import pending
    if p.author_id in pending(db): return False  # the author's deletion is waiting: hidden, as if gone
    if hidden is not None:
        if p.author_id in hidden: return False
    else:
        a = db.get(M.User, p.author_id)
        from .private_account import is_private
        from .leaving import leaving
        if leaving(a): return False
        if skip_audience: return True
        if is_private(a) and not db.get(M.Edge, (me.id, "follow", a.id)): return False
    if p.audience == "members":      # R105: paying members only, while admin and creator both have it on (members_posts)
        from .members_posts import may_see
        return may_see(db, p, me)
    if p.audience != "circle": return True
    if circles is not None: return p.author_id in circles
    from .v2common import blocked_between
    f = db.get(M.Friend, (p.author_id, me.id)); return bool(f and f.close) and not blocked_between(db, p.author_id, me.id)

def my_circles(db: Session, me: M.User) -> set:
    from .v2common import _not_blocked
    return set(db.scalars(select(M.Friend.user_id).where(M.Friend.friend_id == me.id, M.Friend.close == True, _not_blocked(M.Friend.user_id, me.id))))  # noqa: E712

def blocked_ids(db: Session, me: M.User) -> set:
    """Both directions: people I blocked and people who blocked me."""
    from .v2common import pending_deletion_ids
    return set(db.scalars(select(M.Edge.target).where(M.Edge.user_id == me.id, M.Edge.kind == "block"))) | \
           set(db.scalars(select(M.Edge.user_id).where(M.Edge.target == me.id, M.Edge.kind == "block"))) | (pending_deletion_ids(db) - {me.id})  # pending deletion: hidden

def viewable_post(db: Session, pid: str, me: M.User) -> M.Post:
    """IDOR guard for every post interaction: exists, not removed, audience allows me, no block either way."""
    p = db.get(M.Post, pid)
    if not p or p.hidden or not can_see(db, p, me) or (p.author_id != me.id and p.author_id in __import__("app.leaving", fromlist=["Blocked"]).Blocked(db, me.id)): raise HTTPException(404, "Post not found")
    return p

def viewable_posts(db: Session, ids, me: M.User) -> set[str]:
    """viewable_post's answer for many at once, with as many questions for fifty as for one."""
    posts = list(db.scalars(select(M.Post).where(M.Post.id.in_(set(ids))))) if ids else []
    if not posts: return set()
    from .private_account import is_private
    by = {p.author_id for p in posts}; authors = list(db.scalars(select(M.User).where(M.User.id.in_(by))))
    from .v2common import pending; pending(db).load(by)   # scale: can_see asks pending per author; one keyed load for the page, not one per Drop
    followed = set(db.scalars(select(M.Edge.target).where(M.Edge.user_id == me.id, M.Edge.kind == "follow", M.Edge.target.in_(by))))
    closed = (by - {a.id for a in authors}) | {a.id for a in authors if is_private(a) and a.id not in followed}; circles, blocked = my_circles(db, me), __import__("app.leaving", fromlist=["Blocked"]).Blocked(db, me.id).load(by)
    return {p.id for p in posts if not p.hidden and can_see(db, p, me, circles, closed) and (p.author_id == me.id or p.author_id not in blocked)}

@plain_json.get(router, "/feed")
def feed(mode: Literal["foryou", "circle", "trending", "fresh", "mood", "interests", "topics"] = "foryou", cursor: str = Query("0", max_length=400),
         tag: str | None = Query(None, max_length=30), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """cursor: the nextCursor of the page before (a number; with features.feedPrecompute For You pages by a keyset string instead)."""
    from . import feed_scale as FS; cursor = str(cursor)      # direct callers (tests, bootstrap) may still pass the old int
    keyset = mode == "foryou" and not cursor.isdigit()
    if not cursor.isdigit() and not (keyset and FS.on(db, u)): raise HTTPException(422, "cursor must be a whole number ≥ 0")
    from .user_app import setting, LEGACY_TABS
    tabs = {LEGACY_TABS.get(t, t).lower() for t in (setting(db, "defaults.glow.feedTabs", u) or [])}
    # "topics" is its own section (features.topicFollow), not one of the admin's stream tabs
    if tabs and mode != "topics" and mode not in tabs: raise HTTPException(403, "This feed is turned off")
    topics: set[str] = set()
    if mode == "topics":
        from .routes_topics import _on, my_topics
        _on(db, u); topics = set(my_topics(db, u))
        if not topics: return {"mode": mode, "items": [], "nextCursor": None}
    from .leaving import blocked_sql
    circles = my_circles(db, u)
    from .routes_v6 import hidden_private
    hid = hidden_private(db, u)
    FS.publish_due_now_and_then(db)      # scale: the worker's schedule loop publishes; a request only now and then (was: every request)
    q = select(M.Post).where(M.Post.hidden == False, M.Post.publish_at.is_(None))  # noqa: E712
    from .chosen_posts import sql as chosen_sql; q = q.where(chosen_sql(u.id))
    q = q.where(blocked_sql(M.Post.author_id, u.id))      # blocks, scheduled deletions, deactivated: inside the query
    if mode == "circle":
        from .v2common import followed_by, friends_of
        mine = set(followed_by(db, u.id)) | set(friends_of(db, u.id))
        q = q.where(M.Post.author_id.in_(mine | {u.id}))
    if mode in ("mood", "interests"):
        if not tag: raise HTTPException(400, "Pick a mood or interest")
        q = q.where(func.lower(M.Post.mood if mode == "mood" else M.Post.interest) == tag.lower()).order_by(M.Post.at.desc(), M.Post.id)
    elif mode == "topics":
        q = q.where(M.Post.at > M.now_ms() - 30 * 86_400_000).order_by(M.Post.at.desc(), M.Post.id)
    elif mode == "trending":
        q = q.where(M.Post.at > M.now_ms() - 7 * 86_400_000).order_by((M.Post.shares * 20 + M.Post.views).desc(), M.Post.at.desc(), M.Post.id)
        if tag: q = q.where(tagged(tag))      # Explore: a tapped tag shows only posts with it (before, the tag was read and dropped)
    elif mode == "foryou":
        # For You: engagement with time decay (Hacker-News style) + a boost for people you follow / are friends with.
        from .v2common import followed_by, friends_of
        follows = set(followed_by(db, u.id)) | set(friends_of(db, u.id))
        age_h = (M.now_ms() - M.Post.at) / 3_600_000.0
        # Feed Dial (user-owned): friends 0..1 scales the boost for people you know (0 = pure discovery);
        # hype 0..1 raises how much raw engagement counts vs. freshness (0 = calm, recent-first).
        from .realtime import feature
        dial = ((u.social or {}).get("feedDial") or {}) if feature(db, u, "feedDial") else {}
        fr, hype = float(dial.get("friends", 0.5)), float(dial.get("hype", 0.5))
        score = func.power(M.Post.shares * 20 + M.Post.views + 1, 0.5 + hype) / func.power(age_h + 2, 1.5)
        if follows: score = score + case((M.Post.author_id.in_(follows), 6.0 * fr), else_=0.0)
        from . import my_algorithm; score = my_algorithm.sql(db, u, score)      # the person's own topics (features.myAlgorithm, OFF: unchanged)
        if (keyset or cursor == "0") and FS.on(db, u):      # features.feedPrecompute: pool + keyset, no 30-day sort per page
            out, nxt = FS.foryou_page(db, u, q, cursor, follows, fr, hype, lambda p: can_see(db, p, u, circles, hid), PAGE,
                                      prep=lambda rows: hid.load(p.author_id for p in rows), tune=my_algorithm.of_posts(db, u))
            from .adult_posts import hidden_for; hide = hidden_for(db, u, [p.id for p in out])
            out = [p for p in out if p.id not in hide]
            return {"mode": mode, "items": posts_json(db, out, u), "nextCursor": nxt}
        q = q.where(M.Post.at > M.now_ms() - 30 * 86_400_000).order_by(score.desc(), M.Post.at.desc(), M.Post.id)
    else: q = q.order_by(M.Post.at.desc(), M.Post.id)
    cursor = int(cursor)
    if mode == "trending":      # scale: read the page from the cached trending ids; past the end of a full list, the whole window as before
        ids = FS.trending_ids(db)
        out, off, more = _page(db, u, q.where(M.Post.id.in_(ids)), mode, cursor, topics, circles, hid) if ids else ([], cursor, False)
        if not more and len(ids) >= FS.TRENDING_CAP: out, off, more = _page(db, u, q, mode, cursor, topics, circles, hid)
    else: out, off, more = _page(db, u, q, mode, cursor, topics, circles, hid)
    from .adult_posts import hidden_for; hide = hidden_for(db, u, [p.id for p in out])   # R193 18+ block (empty while OFF)
    out = [p for p in out if p.id not in hide]
    return {"mode": mode, "items": posts_json(db, out, u), "nextCursor": off if more else None}


def tagged(tag: str):
    """Posts that carry #tag or have it as their interest, as the Explore grid counts them."""
    from sqlalchemy import String
    k = tag.strip().lstrip("#").lower()
    return or_(func.lower(M.Post.interest) == k, func.lower(func.cast(M.Post.tags, String)).contains(f'"#{k}"', autoescape=True))


def _page(db: Session, u: M.User, q, mode: str, cursor: int, topics: set, circles, hid) -> tuple[list, int, bool]:
    """One page of q from offset cursor: the posts the caller may see, the offset reached, and whether more follow."""
    out, off, more = [], cursor, False
    # topics: the tag match runs here, so one request reads at most SCAN_MAX rows and returns the cursor it reached
    # (vibeloop3 T1: a rare tag must not make a request scan 30 days of posts)
    from .routes_topics import SCAN_MAX
    while True:  # skip posts the caller may not see, keep pages full
        if mode == "topics" and off - cursor >= SCAN_MAX:
            more = db.scalars(q.offset(off).limit(1)).first() is not None; break
        rows = db.scalars(q.offset(off).limit(PAGE * 2)).all(); hid.load(p.author_id for p in rows)
        for p in rows:
            if len(out) == PAGE: more = True; break
            off += 1
            if mode == "topics":
                from .routes_topics import post_has_topic
                if not post_has_topic(p, topics): continue
            if can_see(db, p, u, circles, hid): out.append(p)
        if more or len(rows) < PAGE * 2: break
    if not more and len(out) == PAGE: more = db.scalars(q.offset(off).limit(1)).first() is not None
    return out, off, more

def comment_shown(db: Session, c: M.Comment, me: M.User):
    """404 for a comment hidden from me (a block either way, or under one): it can't be liked or answered by its id."""
    from .serial import comments_visible
    if not db.scalar(select(M.Comment.id).where(M.Comment.id == c.id, comments_visible([c.post_id], me))): raise HTTPException(404, "Comment not found")

def _held_shown(db: Session, c: M.Comment, me: M.User) -> bool:
    """Other people never see a held comment; the writer is told only of a guard-word hold; the post's author sees every hold."""
    if not c.held or c.by != me.id: return bool(c.held)
    from .private_account import writer_told
    p = db.get(M.Post, c.post_id); return bool(p) and writer_told(db, p.author_id, me.id, True, c.text)

def _likes(db: Session, c: M.Comment, me: M.User) -> int:
    """On a post for chosen people only its author sees how many: others get their own like and the author's."""
    by = c.liked_by or []; p = db.get(M.Post, c.post_id)
    return len(by) if not p or p.audience != "chosen" or p.author_id == me.id else len({me.id, p.author_id} & set(by))

def comment_json(db: Session, c: M.Comment, me: M.User) -> dict:
    by = db.get(M.User, c.by)
    return {"id": c.id, "postId": c.post_id, "by": me_id(c.by, me), "user": user_json(by) if by else None, "text": c.text, "at": c.at,
            "replyTo": c.reply_to, "likes": _likes(db, c, me), "liked": me.id in (c.liked_by or []), "mine": c.by == me.id, "held": _held_shown(db, c, me),
            "editedAt": c.edited_at, "pinned": bool(c.pinned), "mediaUrl": c.media_url, "moji": c.moji, "folded": _fold(db, me, c),
            "creatorHeart": _creator_heart(db, c, me)}


def _creator_heart(db: Session, c: M.Comment, me: M.User) -> bool:
    """R72 (vibeloop8): the post's author liked this comment, shown to everybody as a heart. Only the author's own like counts, so only they
    can give it; it goes when they unlike. features.creatorHeart OFF: always False. The post comes from the identity map (one per list)."""
    from .realtime import feature
    if not feature(db, me, "creatorHeart"): return False
    p = db.get(M.Post, c.post_id)
    return bool(p) and p.author_id != c.by and p.author_id in (c.liked_by or [])


def _fold(db: Session, me: M.User, c: M.Comment):
    from .ai_abuse import fold   # R71: hurtful comments folded for the viewer, text kept for "tap to see" (features.ai_abuse OFF → None)
    return fold(db, me, c)

@router.get("/posts/{pid}/comments")
def list_comments(pid: str, cursor: int = Query(0, ge=0), sort: Literal["old", "new", "top"] = "old", first: str | None = Query(None, max_length=40), slide: int | None = Query(None, ge=1, le=50), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """first: the comment a notification is about; it and what it answers lead the list."""
    _post = viewable_post(db, pid, u)  # hidden / visibility / blocks in both directions
    q = select(M.Comment).where(M.Comment.post_id == pid, (M.Comment.held == False) | (M.Comment.by == u.id))  # noqa: E712
    from .leaving import away_sql
    from .serial import comments_visible
    from .comment_review import waiting
    vis = comments_visible([pid], u) & away_sql(M.Comment.by, u.id)
    q = q.where(vis)
    from . import chat_story_extras as CSE
    if slide and CSE.feature(db, u, "photoComment"): q = q.where(CSE.on_slide(slide))      # only what is about that photo
    likes = func.coalesce(func.json_array_length(M.Comment.liked_by), 0)
    order = {"old": (M.Comment.at, M.Comment.id), "new": (M.Comment.at.desc(), M.Comment.id.desc()), "top": (likes.desc(), M.Comment.at)}[sort]
    lead, at = [], first
    while at and len(lead) < 4 and at not in lead and (c := db.get(M.Comment, at)) and c.post_id == pid: lead.append(c.id); at = c.reply_to
    if lead: order = (M.Comment.id.in_(lead).desc(), *order)
    q = q.order_by(M.Comment.pinned.desc(), *order)  # the author's pinned comment always leads
    rows = db.scalars(q.offset(cursor).limit(PAGE + 1)).all()
    _people = db.scalars(select(M.User).where(M.User.id.in_({c.by for c in rows}))).all() if rows else []      # held in a name: SQLAlchemy forgets rows nobody holds, and then asks for each one again
    total = db.scalar(select(func.count()).select_from(M.Comment).where(M.Comment.post_id == pid, M.Comment.held == False, vis))  # noqa: E712
    page = rows[:PAGE]
    from .realtime import feature as _feat
    if sort != "new" and not lead and _feat(db, u, "kindFirst") is True:   # kindFirst (OFF): within this page, kind words first, unkind last; pinned still leads
        from .comment_mood import mood as _mood
        page = sorted(page, key=lambda c: (not c.pinned, {"good": 0, "neutral": 1, "bad": 2}[_mood(c.text)]))
    turn = None
    if not cursor and not lead: from .handy_live import voice; page, turn = voice(db, u, _post.author_id, page, sort)      # somebody who rarely writes gets one turn at the top (OFF)
    parents = {c.reply_to for c in page if c.reply_to}
    shown = set(db.scalars(select(M.Comment.id).where(M.Comment.id.in_(parents), vis))) if parents else set()
    at_slide = CSE.slides(db, u, [c.id for c in page])
    return {"items": [{**comment_json(db, c, u), **({"slide": at_slide[c.id]} if c.id in at_slide else {}), **({"newVoice": True} if c.id == turn else {}), **({"replyTo": None} if c.reply_to and c.reply_to not in shown else {})} for c in page],  # your own reply to a hidden comment stands alone
             "nextCursor": cursor + PAGE if len(rows) > PAGE else None, "total": total, "waiting": waiting(db, u, pid)}

@router.delete("/comments/{cid}")
def delete_comment(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = db.get(M.Comment, cid)
    p = db.get(M.Post, c.post_id) if c else None
    if not c or not p: raise HTTPException(404, "Comment not found")
    if u.id not in (c.by, p.author_id): raise HTTPException(403, "Only the author or the post owner can delete this")
    db.execute(update(M.Comment).where(M.Comment.reply_to == c.id).values(reply_to=None))   # one statement, however many replies
    db.execute(delete(M.KV).where(M.KV.ns == "comment_slide", M.KV.key == c.id)); db.delete(c); db.commit(); return {"ok": True}

@router.post("/comments/{cid}/like")
def like_comment(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db), req: Request = None):
    from .ratelimit import enforce_write, client_ip; enforce_write("react", u.id, client_ip(req) if req else "", db, u)   # counted; guardian consent unchanged
    c = db.get(M.Comment, cid)
    if not c or (c.held and c.by != u.id): raise HTTPException(404, "Comment not found")
    p = viewable_post(db, c.post_id, u); comment_shown(db, c, u)
    from .interactions import need; need(db, u, "glowLikes", p)   # R44 items 6–7
    db.refresh(c, with_for_update=True)          # one like at a time per comment: no lost likes
    lb = list(c.liked_by or [])
    liked = u.id not in lb
    c.liked_by = [x for x in lb if x != u.id] if u.id in lb else lb + [u.id]
    if liked:
        from .social_notify import comment_like; comment_like(db, u, c)
    db.commit(); return comment_json(db, c, u)

# ---------- Glow: profile grids + server search ----------
def _follow_state(db: Session, me: M.User, t: M.User) -> str:
    if db.get(M.Edge, (me.id, "follow", t.id)): return "following"
    pend = db.scalar(select(M.FollowRequest.id).where(M.FollowRequest.from_id == me.id, M.FollowRequest.to_id == t.id, M.FollowRequest.status == "pending").limit(1))
    return "requested" if pend else "none"

def _follow_states(db: Session, me: M.User, ids: list) -> dict[str, str]:
    """_follow_state for many people, in two queries."""
    if not ids: return {}
    out = {i: "requested" for i in db.scalars(select(M.FollowRequest.to_id).where(M.FollowRequest.from_id == me.id, M.FollowRequest.to_id.in_(ids), M.FollowRequest.status == "pending"))}
    out.update({i: "following" for i in db.scalars(select(M.Edge.target).where(M.Edge.user_id == me.id, M.Edge.kind == "follow", M.Edge.target.in_(ids)))})
    return out

def _relation(db: Session, u: M.User, t: M.User) -> dict:
    """V7 profile: mutuals (people you follow who follow them; shared Squad friends) and your restrict state."""
    if t.id == u.id: return {"mutuals": {"count": 0, "sample": []}, "mutualFriends": 0, "restricted": False}
    from .serial import creator_json
    from .v2common import followed_by, friends_of
    mine = followed_by(db, u.id)
    ids = db.scalars(select(M.Edge.user_id).where(M.Edge.kind == "follow", M.Edge.target == t.id, M.Edge.user_id.in_(mine), __import__("app.leaving", fromlist=["blocked_sql"]).blocked_sql(M.Edge.user_id, u.id))).all()
    from .leaving import leaving
    sample = [x for x in db.scalars(select(M.User).where(M.User.id.in_(ids[:20]), M.User.suspended == False)) if not leaving(x)][:3] if ids else []  # noqa: E712
    from .v2common import photo_friends
    pf = photo_friends(db, sample)
    myf = friends_of(db, u.id)
    from .leaving import Away
    fr = list(db.scalars(select(M.Friend.friend_id).where(M.Friend.user_id == t.id, M.Friend.friend_id.in_(myf))))
    away = Away(db, u.id).load(set(ids) | set(fr))              # leaving, blocked either way (blocked_ids ⊆ away_ids)
    sus = set(db.scalars(select(M.User.id).where(M.User.id.in_(set(ids) | set(fr) or {""}), M.User.suspended == True)))  # noqa: E712
    mf = len([i for i in fr if i not in away and i not in sus])    # shared friends follow the same rules as the follow mutuals (vibeloop5 MED)
    return {"mutuals": {"count": len([i for i in ids if i not in away and i not in sus]), "sample": [{"id": x.id, "name": x.name, "hue": x.hue, "avatar": creator_json(x, 0, pf)["avatar"]} for x in sample]},
            "mutualFriends": mf, "restricted": bool(db.get(M.Edge, (u.id, "restrict", t.id)))}

@router.get("/users/{uid}/posts")
def user_posts(uid: str, cursor: int = Query(0, ge=0), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A person's Drops grid (own profile with uid=me, or a creator profile). Private/blocked rules as in /feed."""
    from .serial import creator_json
    t = u if uid == "me" else db.get(M.User, uid[:40])
    if not t or t.suspended or (t.id != u.id and t.id in __import__("app.leaving", fromlist=["Blocked"]).Blocked(db, u.id)): raise HTTPException(404, "User not found")
    from .leaving import hidden_from
    if hidden_from(u, t): raise HTTPException(404, "User not found")
    from .follow_lists import number
    followers, following = number(db, t.id, "followers", u.id), number(db, t.id, "following", u.id)      # the same people as on the two lists
    from .routes_schedule import publish_due
    publish_due(db)
    q = select(M.Post).where(M.Post.author_id == t.id, M.Post.hidden == False, M.Post.publish_at.is_(None), *(() if t.id == u.id else (M.Post.audience != "trial",))).order_by(*__import__("app.social_extras", fromlist=["x"]).order_by(db, t), M.Post.at.desc(), M.Post.id)  # noqa: E712
    rows = db.scalars(q.offset(cursor).limit(PAGE + 1)).all()
    more = len(rows) > PAGE; rows = rows[:PAGE]
    vis = [p for p in rows if can_see(db, p, u)]
    total = db.scalar(select(func.count()).select_from(M.Post).where(M.Post.author_id == t.id, M.Post.hidden == False, M.Post.publish_at.is_(None),  # noqa: E712
                                                                   *(() if t.id == u.id else (M.Post.audience.not_in(("quiet", "chosen", "trial")),)))) or 0      # nobody else counts "Only me" posts
    locked = t.id != u.id and any(p.audience not in ("quiet", "chosen") for p in rows) and not vis      # "Only me" posts are nobody's reason to show a lock
    from .trust import add_seals
    from .multi_identity import overlay   # L1179: the creator presentation while it is active (features.multiIdentity)
    head = add_seals(db, [creator_json(t, followers)], "glow")[0]; seen = overlay(db, u, t, head); face = __import__("app.moving_face", fromlist=["x"]).shown(db, t, u) if seen.get("avatar") == head.get("avatar") else None      # the creator view has a photo of its own
    return {"user": {**seen, **({"movingFace": face} if face else {}), "following": following if t.id == u.id or __import__("app.profile_parts", fromlist=["x"]).parts(t)["numbers"] else None, **__import__("app.profile_parts", fromlist=["x"]).extra(db, u, t), "posts": total, "followState": "self" if t.id == u.id else _follow_state(db, u, t),
                     "profileVideo": (t.profile or {}).get("profile_video"), **_relation(db, u, t), "theme": __import__("app.profile_theme", fromlist=["x"]).shown(db, u, t), "thanksFrame": __import__("app.invite_links", fromlist=["x"]).frame_shown(db, t),
                     "song": __import__("app.profile_song", fromlist=["x"]).shown(db, u, t)},
            "items": posts_json(db, vis, u), "locked": locked, "nextCursor": cursor + PAGE if more else None}

@router.get("/search")
def search(q: str = Query(..., min_length=1, max_length=60), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Glow Seek: people (name/handle/city/bio) and Drops (caption/mood/interest/place/tags) the caller may see."""
    from .serial import creator_json
    from .routes_search2 import has, lk, norm, people, SCAN; nq = norm(q); like = lk(nq); hide = __import__("app.leaving", fromlist=["Blocked"]).Blocked(db, u.id)
    if not nq: return {"q": q, "people": [], "posts": []}
    users = people(db, u, nq, 20)
    from .leaving import leaving
    if len(users) < 20:      # city and bio have no index: only the first SCAN accounts are read, always the same ones; others are found by name only
        some = select(M.User.id).order_by(M.User.id).limit(SCAN)
        more = db.scalars(select(M.User).where(M.User.id.in_(some), M.User.suspended == False, M.User.id != u.id, M.User.id.not_in([x.id for x in users]),  # noqa: E712
            func.lower(func.coalesce(M.User.city, "")).like(like, escape="\\") | func.lower(func.coalesce(M.User.bio, "")).like(like, escape="\\")).limit(20 - len(users))).all()
        users = users + list(more)
    from . import short_id as SID      # R138 A: an exact 5-character ID (case and spaces ignored) comes first, with the same block/leaving rules
    if SID.norm(q) and SID.search_on(db, u):
        from .ratelimit import limiter
        if (ra := limiter.hit(f"short_id_lookup:{u.id}", 30, 60)): raise HTTPException(429, {"message": "Too many ID searches", "retryAfter": ra})
        if (x := SID.find(db, q)) and x.id != u.id and not x.suspended: users = [x] + [y for y in users if y.id != x.id]
    hide.load(x.id for x in users); users = [x for x in users if x.id not in hide and not leaving(x)]   # list first: a result read once by load() would be empty after
    fol = dict(db.execute(select(M.Edge.target, func.count()).where(M.Edge.kind == "follow", M.Edge.target.in_([x.id for x in users])).group_by(M.Edge.target)).all()) if users else {}
    ok = (M.Post.hidden == False, M.Post.publish_at.is_(None), __import__("app.leaving", fromlist=["blocked_sql"]).blocked_sql(M.Post.author_id, u.id))  # noqa: E712
    new = select(M.Post.id).order_by(M.Post.at.desc()).limit(SCAN)      # mood, interest and place have no index: looked for in the newest posts
    either = [select(M.Post).where(*ok, w).order_by(M.Post.at.desc()).limit(40) for w in (has(func.lower(M.Post.text), nq), M.Post.id.in_(new) & (func.lower(M.Post.mood).like(like, escape="\\")
              | func.lower(M.Post.interest).like(like, escape="\\") | func.lower(func.coalesce(M.Post.place, "")).like(like, escape="\\")))]
    from .v2common import glow_off
    if glow_off(db, u): either = []      # people are still found with Glow off; public posts are not
    posts = sorted({p.id: p for x in either for p in db.scalars(x)}.values(), key=lambda p: -p.at)[:40]
    posts = __import__("app.leaving", fromlist=["pre"]).pre(hide, posts, "author_id"); _hid = __import__("app.routes_v6", fromlist=["hidden_private"]).hidden_private(db, u).load(p.author_id for p in posts)   # scale: authors + pending in bounded queries
    posts = [p for p in posts if can_see(db, p, u, None, _hid)][:20]
    from .v2common import photo_friends
    pf = photo_friends(db, users); fs = _follow_states(db, u, [x.id for x in users])
    from .trust import add_seals
    return {"q": q, "people": add_seals(db, [{**creator_json(x, fol.get(x.id, 0), pf), "followState": fs.get(x.id, "none")} for x in users], "glow"), "posts": posts_json(db, posts, u)}
