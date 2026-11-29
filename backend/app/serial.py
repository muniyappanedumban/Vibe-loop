"""Serialize DB rows into the exact shapes the mobile app's stores use (mobile/src/store/types.ts & useSocial.ts)."""
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from . import models as M
from .score import loop_score

def loop_json(db: Session, l: M.Loop, rs: list | None = None) -> dict:
    if rs is None: rs = db.scalars(select(M.Reaction).where(M.Reaction.loop_id == l.id).order_by(M.Reaction.at)).all()
    return {"id": l.id, "title": l.title, "template": l.template, "sizeLimit": l.size_limit, "minScore": l.min_score, "windowHours": l.window_hours,
            "members": l.members, "drafts": l.drafts, "status": l.status, "openedAt": l.opened_at, "invite": l.invite, "notes": l.notes,
            "silent": l.silent, "paidOnly": l.paid_only, "dna": l.dna, "failReason": l.fail_reason, "demo": l.demo, "score": loop_score(l, rs),
            "reactions": [{"id": r.id, "memberId": r.member_id, "version": r.version, "kind": r.kind, "text": r.text, "at": r.at, "anonymous": r.anonymous} for r in rs]}

def me_id(uid: str, me: M.User) -> str: return "me" if uid == me.id else uid

POST_COMMENTS_INLINE = 50  # comments embedded per post; the full list is paged via GET /posts/{id}/comments

def post_json(db: Session, p: M.Post, me: M.User, pre: dict | None = None) -> dict:
    """pre = output of preload_posts() for batch serialization (feed/bootstrap); None → per-post queries."""
    if pre is None: pre = preload_posts(db, [p], me)
    counts = dict(p.seed_reactions or {})
    for k, n in pre["reacts"].get(p.id, {}).items(): counts[k] = counts.get(k, 0) + n
    cms = pre["comments"].get(p.id, [])
    return {"id": p.id, "by": me_id(p.author_id, me), "kind": p.kind, "text": p.text, "hue": p.hue, "mood": p.mood, "interest": p.interest, "place": p.place,
            "bg": p.bg, "slides": p.slides, "at": p.at, "shares": p.shares, "views": p.views, "mine": p.author_id == me.id,
            "reactions": {**{k: counts.get(k, 0) for k in ["heart", "fire", "laugh", "touch", "clap", "boom"]}, **{k: n for k, n in counts.items() if k.startswith("m") and n >= 1}},
            "comments": [{"by": me_id(c.by, me), "text": c.text, **({"mediaUrl": c.media_url} if c.media_url else {}), **({"moji": c.moji} if c.moji is not None else {})} for c in cms],  # Rich Replies show in previews
            "mediaUrl": p.media_url, "lens": p.lens, "lat": p.lat, "lng": p.lng, "tags": p.tags or [], "collab": p.collab, "sound": p.sound, "audience": p.audience,
            "mediaKind": p.media_kind, "edit": p.edit, "canvas": p.canvas, "media": p.media or ([{"url": p.media_url, "kind": p.media_kind or "image"}] if p.media_url else []),
            "publishAt": p.publish_at, "scheduled": p.publish_at is not None, "pinned": bool(p.pinned_at), "commentCount": pre["ccount"].get(p.id, 0),
            "poll": ({"q": p.poll["q"], "options": [{"text": o["text"], "votes": o["votes"]} for o in p.poll["options"]], "myVote": (p.poll.get("voters") or {}).get(me.id)} if p.poll else None)}

# EM-13-111: collab label shows only once the partner accepts (kept outside the dict above so other PRs' edits to it don't collide)
_post_json_base = post_json
def post_json(db: Session, p: M.Post, me: M.User, pre: dict | None = None) -> dict:
    if pre is None: pre = preload_posts(db, [p], me)
    d = _post_json_base(db, p, me, pre)
    st = (pre.get("collab") or {}).get(p.id, "accepted")
    if p.collab and st != "accepted" and p.author_id != me.id: d["collab"] = None
    d["collabStatus"] = st if p.collab else None
    # Who wrote it and the comments shown with it. /bootstrap's "creators" is only the first accounts with role "creator", so a post by
    # anyone else (or by a later account) had no name in the app and showed "Unknown".
    ids = {p.author_id, *(c.by for c in pre["comments"].get(p.id, []))}
    d["authors"] = {i: pre["authors"][i] for i in ids if i != me.id and i in pre["authors"]}
    return d

def author_json(u: M.User) -> dict:
    """The public label next to content: no bio, city, last seen, links or persona faces. Only the Glow photo: avatar_for() falls back
    to the Hush photo, which has its own photoVisibility and must not travel with public content."""
    return {"id": u.id, "name": u.name, "handle": u.handle, "hue": u.hue, "badge": u.badge, "avatar": u.avatar_social}

def block_exists(col, me: M.User):
    """SQL: a block between `me` and the person in `col`, either way."""
    return select(M.Edge.user_id).where(M.Edge.kind == "block", ((M.Edge.user_id == me.id) & (M.Edge.target == col)) | ((M.Edge.user_id == col) & (M.Edge.target == me.id))).exists()

def comments_visible(post_ids: list, me: M.User):
    """SQL condition on M.Comment (owner, 29 Nov 2026): comments by people blocked either way are hidden, with every reply under them,
    so the conversation can't be read through the answers. Your own comments stay yours to see. Nothing is deleted or written:
    unblocking brings everything back. No extra query: it runs inside the SELECT it is added to."""
    from sqlalchemy.orm import aliased
    root = aliased(M.Comment); h = select(root.id).where(root.post_id.in_(post_ids), block_exists(root.by, me)).cte("hidden_comments", recursive=True)
    kid = aliased(M.Comment); h = h.union(select(kid.id).join(h, kid.reply_to == h.c.id))
    return (M.Comment.by == me.id) | M.Comment.id.not_in(select(h.c.id))

def authors_for(db: Session, ids: set, me: M.User) -> dict:
    """Labels for these people as `me` may see them, in ONE query: nobody suspended (that includes self-deactivated), nobody blocked by
    me or blocking me. Their ids already travel with posts and comments; their name and photo don't."""
    if not ids: return {}
    return {u.id: author_json(u) for u in db.scalars(select(M.User).where(M.User.id.in_(ids), M.User.id != me.id, M.User.suspended == False, ~block_exists(M.User.id, me)))}  # noqa: E712

def preload_posts(db: Session, posts: list, me: M.User | None = None) -> dict:
    """3 queries for any number of posts (reaction counts, inline comments via window function, comment totals) — no N+1."""
    ids = [p.id for p in posts]
    out = {"reacts": {}, "comments": {}, "ccount": {}, "authors": {}}
    if not ids: return out
    for pid, k, n in db.execute(select(M.PostReaction.post_id, M.PostReaction.key, func.count()).where(M.PostReaction.post_id.in_(ids)).group_by(M.PostReaction.post_id, M.PostReaction.key)):
        out["reacts"].setdefault(pid, {})[k] = n
    vis = (M.Comment.post_id.in_(ids), M.Comment.held == False)  # noqa: E712
    if me is not None: vis = (*vis, comments_visible(ids, me))  # inline comments and the count agree with the comments screen
    rn = func.row_number().over(partition_by=M.Comment.post_id, order_by=(M.Comment.at, M.Comment.id)).label("rn")
    sub = select(M.Comment.id, rn).where(*vis).subquery()
    for c in db.scalars(select(M.Comment).join(sub, sub.c.id == M.Comment.id).where(sub.c.rn <= POST_COMMENTS_INLINE).order_by(M.Comment.post_id, M.Comment.at, M.Comment.id)):
        out["comments"].setdefault(c.post_id, []).append(c)
    out["ccount"] = dict(db.execute(select(M.Comment.post_id, func.count()).where(*vis).group_by(M.Comment.post_id)).all())
    # EM-13-111: collab tags need the partner's yes (KV "collab"/<post id>); posts from before this have no row = accepted
    cids = [p.id for p in posts if p.collab]
    out["collab"] = {r.key: (r.value or {}).get("status") for r in db.scalars(select(M.KV).where(M.KV.ns == "collab", M.KV.key.in_(cids)))} if cids else {}
    uids = {p.author_id for p in posts} | {c.by for cs in out["comments"].values() for c in cs}
    if me is not None: out["authors"] = authors_for(db, uids, me)
    return out

def posts_json(db: Session, posts: list, me: M.User) -> list[dict]:
    pre = preload_posts(db, posts, me); return [post_json(db, p, me, pre) for p in posts]

def creator_json(u: M.User, followers: int) -> dict:
    from .v2common import avatar_for, last_seen_for, mood_drop
    return {"id": u.id, "name": u.name, "handle": u.handle, "hue": u.hue, "city": u.city, "badge": u.badge, "bio": u.bio, "followers": followers,
            "avatar": avatar_for(u, "social"), "lastSeen": last_seen_for(u), "moodDrop": mood_drop(u), "pronouns": u.pronouns or "", "cover": u.cover,
            "tagline": (u.profile or {}).get("tagline") or "", "links": u.links or []}

def chat_json(db: Session, c: M.Chat, me: M.User, msgs: list | None = None) -> dict:
    st = (c.state or {}).get(me.id, {})
    if msgs is None: msgs = list(reversed(db.scalars(select(M.Message).where(M.Message.chat_id == c.id).order_by(M.Message.at.desc()).limit(100)).all()))  # newest 100
    return {"id": c.id, "title": c.title, "group": c.group, "members": [m for m in c.members if m != me.id], "pinned": st.get("pinned", False), "muted": st.get("muted", False),
            "request": st.get("request", False), "msgs": [{"id": m.id, "from": me_id(m.sender, me), "text": m.text, "at": m.at, "react": m.react} for m in msgs]}

def user_admin_json(u: M.User) -> dict:
    return {"id": u.id, "email": u.email, "handle": u.handle, "name": u.name, "role": u.role, "suspended": u.suspended, "mfaRequired": u.mfa_required, "twoFactor": bool(u.totp_secret), "createdAt": u.created_at,
            "avatar": u.avatar_social or u.avatar_chat, "lastSeenAt": u.last_seen_at}
