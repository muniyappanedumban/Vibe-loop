"""Serialize DB rows into the exact shapes the mobile app's stores use (mobile/src/store/types.ts & useSocial.ts)."""
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from . import models as M
from .post_edit import edit_json, media_json
from .score import loop_score

def reactor(r: M.Reaction) -> str:
    """Who reacted, as far as it may be said: the member, or for an anonymous one a label that is the same for that person within this Loop (so people can be counted),
    differs from Loop to Loop, isn't the label of anything they said with their name, and can't be worked out from the member list without the server's key."""
    if not r.anonymous: return r.member_id
    import hashlib, hmac
    from .config import JWT_SECRET
    return "anon_" + hmac.new(JWT_SECRET.encode(), f"loop-reaction:{r.loop_id}:{r.member_id}".encode(), hashlib.sha256).hexdigest()[:16]

def said_at(l: M.Loop, r: M.Reaction) -> int:
    """An anonymous one has no time of its own: only whether it fell into the counted window (the app's score asks that)."""
    end = l.opened_at + l.window_hours * 3600_000
    return r.at if not r.anonymous else l.opened_at if r.at <= end else end + 1

def reactions_json(l: M.Loop, rs: list, viewer: str | None, away: set = frozenset()) -> list[dict]:
    """Named ones in the order they came, then the anonymous ones in the order of their words: their place would tell when they came. mine: whether it is the viewer's
    own, said to nobody else; without a viewer nothing is anybody's."""
    d = [{"id": r.id, "memberId": reactor(r) if r.member_id not in away else "left", "version": r.version, "kind": r.kind, "text": r.text, "at": said_at(l, r), "anonymous": r.anonymous, "mine": viewer is not None and r.member_id == viewer} for r in rs]
    return [x for x in d if not x["anonymous"]] + sorted((x for x in d if x["anonymous"]), key=lambda x: (x["version"], x["kind"], x["text"], x["id"]))

def loop_json(db: Session, l: M.Loop, rs: list | None = None, away: set | None = None, viewer: str | None = None) -> dict:
    """away: leaving_ids(db), asked once by a caller that shows many loops (PERF-2: /bootstrap stays flat)."""
    from .leaving import leaving_ids
    from .routes_loop_extras import live_members
    away = leaving_ids(db) if away is None else away      # the copied name in Loop.members is filtered where it is shown; the row stays, so cancelling brings it back
    if rs is None: rs = db.scalars(select(M.Reaction).where(M.Reaction.loop_id == l.id).order_by(M.Reaction.at)).all()
    return {"id": l.id, "title": l.title, "template": l.template, "sizeLimit": l.size_limit, "minScore": l.min_score, "windowHours": l.window_hours,
            "members": [m for m in live_members(l) if m["id"] not in away], "drafts": l.drafts, "status": l.status, "openedAt": l.opened_at, "invite": l.invite, "notes": l.notes,
            "silent": l.silent, "paidOnly": l.paid_only, "dna": l.dna, "failReason": l.fail_reason, "demo": l.demo, "score": loop_score(l, rs),
            "reactions": reactions_json(l, rs, viewer, away)}

def me_id(uid: str, me: M.User) -> str: return "me" if uid == me.id else uid

POST_COMMENTS_INLINE = 50  # comments embedded per post; the full list is paged via GET /posts/{id}/comments

import re as _re
COORDS = _re.compile(r"-?\d{1,3}\.\d+\s*,\s*-?\d{1,3}\.\d+")   # vibeloop4 #64: an exact position written as a place name

def safe_place(v: str | None) -> str | None:
    """A place name never carries coordinates out of the server (older rows stored "Near 12.97, 77.59")."""
    return None if not v or COORDS.search(v) else v

def no_coords(v: str | None) -> str | None:
    """On write: a place that is really a position is refused, not stored."""
    if v and COORDS.search(v):
        from fastapi import HTTPException; raise HTTPException(400, "A place is a name, not coordinates")
    return v

def area(p: M.Post) -> tuple[float, float] | None:
    """THE position of a Drop for anybody but its author: the area (two decimals, about 1 km), whatever a client once sent. None without a place (it may have been taken away)."""
    if not (p.place or "").strip() or p.lat is None or p.lng is None: return None
    return round(p.lat, 2), round(p.lng, 2)

def position(p: M.Post, me: M.User) -> dict:
    """In an answer: the author gets what is stored, everybody else area()."""
    la, ln = (p.lat, p.lng) if me is not None and p.author_id == me.id else area(p) or (None, None)
    return {"lat": la, "lng": ln}

def post_json(db: Session, p: M.Post, me: M.User, pre: dict | None = None) -> dict:
    """pre = output of preload_posts() for batch serialization (feed/bootstrap); None → per-post queries."""
    if pre is None: pre = preload_posts(db, [p])
    counts = dict(p.seed_reactions or {})
    for k, n in pre["reacts"].get(p.id, {}).items(): counts[k] = counts.get(k, 0) + n
    cms = [c for c in pre["comments"].get(p.id, []) if c.by == me.id or c.by not in pre["away"]]
    return {"id": p.id, "by": me_id(p.author_id, me), "kind": p.kind, "text": p.text, "hue": p.hue, "mood": p.mood, "interest": p.interest, "place": safe_place(p.place),
            **__import__("app.ai_label", fromlist=["json_of"]).json_of(db, p, me),
            "bg": p.bg, "slides": p.slides, "at": p.at, "shares": p.shares, "views": p.views, "mine": p.author_id == me.id,
            "reactions": {**{k: counts.get(k, 0) for k in ["heart", "fire", "laugh", "touch", "clap", "boom"]}, **{k: n for k, n in counts.items() if k.startswith("m") and n >= 1}},
            "comments": [{"by": me_id(c.by, me), "text": c.text, **({"mediaUrl": c.media_url} if c.media_url else {}), **({"moji": c.moji} if c.moji is not None else {})} for c in cms],  # Rich Replies show in previews
            "mediaUrl": p.media_url, "lens": p.lens, **position(p, me), "tags": p.tags or [], "collab": p.collab, "sound": p.sound, "audience": p.audience,
            "mediaKind": p.media_kind, "edit": edit_json(p.edit, (pre.get("duet") or {}).get((p.edit or {}).get("duetOf")), p.id not in (pre.get("autocap") or ())), "canvas": p.canvas, "media": media_json(p.media) or ([{"url": p.media_url, "kind": p.media_kind or "image"}] if p.media_url else []),
            "publishAt": p.publish_at, "scheduled": p.publish_at is not None, "pinned": bool(p.pinned_at), "commentCount": pre["ccount"].get(p.id, 0),
            "poll": ({"q": p.poll["q"], "options": [{"text": o["text"], "votes": o["votes"]} for o in p.poll["options"]], "myVote": (p.poll.get("voters") or {}).get(me.id)} if p.poll else None)}

# EM-13-111: collab label shows only once the partner accepts (kept outside the dict above so other PRs' edits to it don't collide)
_post_json_base = post_json
def post_json(db: Session, p: M.Post, me: M.User, pre: dict | None = None) -> dict:
    if pre is None: pre = preload_posts(db, [p])
    d = _post_json_base(db, p, me, pre)
    from .media_scope import viewer_links      # piece two: files of a post not for everybody open only by this viewer's link (and the rule again at serve)
    urls = {p.media_url, *((x or {}).get("url") for x in (p.media or []) if isinstance(x, dict))}
    d["view"] = {u: s for u in urls if isinstance(u, str) and (s := viewer_links(db, u, me.id)) != u}
    st = (pre.get("collab") or {}).get(p.id, "accepted")
    if p.collab and st != "accepted" and p.author_id != me.id: d["collab"] = None
    d["collabStatus"] = st if p.collab else None
    if p.author_id != me.id and p.author_id in pre.get("hide", ()):   # F14: no numbers leave the server; the app shows nothing in their place
        d["reactions"] = {k: 0 for k in d["reactions"] if not k.startswith("m")}; d["reactionsHidden"] = True
    return d

def counts_hidden(social) -> bool:
    """"Hide reaction counts" of this author. Not set = shown; something unreadable = hidden."""
    if social is None: return False
    p = social.get("privacy", False) if isinstance(social, dict) else 0
    if p is None or p is False: return False
    v = p.get("hideLikes") if isinstance(p, dict) else 0
    return not (v is None or v is False)

def preload_posts(db: Session, posts: list) -> dict:
    """3 queries for any number of posts (reaction counts, inline comments via window function, comment totals) — no N+1."""
    ids = [p.id for p in posts]
    from .leaving import leaving_ids
    out = {"reacts": {}, "comments": {}, "ccount": {}, "hide": set(), "away": leaving_ids(db) if ids else set()}
    if not ids: return out
    for pid, k, n in db.execute(select(M.PostReaction.post_id, M.PostReaction.key, func.count()).where(M.PostReaction.post_id.in_(ids)).group_by(M.PostReaction.post_id, M.PostReaction.key)):
        out["reacts"].setdefault(pid, {})[k] = n
    out["hide"] = {i for i, s in db.execute(select(M.User.id, M.User.social).where(M.User.id.in_({p.author_id for p in posts}))) if counts_hidden(s)}
    vis = (M.Comment.post_id.in_(ids), M.Comment.held == False)  # noqa: E712
    rn = func.row_number().over(partition_by=M.Comment.post_id, order_by=(M.Comment.at, M.Comment.id)).label("rn")
    sub = select(M.Comment.id, rn).where(*vis).subquery()
    for c in db.scalars(select(M.Comment).join(sub, sub.c.id == M.Comment.id).where(sub.c.rn <= POST_COMMENTS_INLINE).order_by(M.Comment.post_id, M.Comment.at, M.Comment.id)):
        out["comments"].setdefault(c.post_id, []).append(c)
    out["ccount"] = dict(db.execute(select(M.Comment.post_id, func.count()).where(*vis).group_by(M.Comment.post_id)).all())
    # EM-13-111: collab tags need the partner's yes (KV "collab"/<post id>); posts from before this have no row = accepted
    cids = [p.id for p in posts if p.collab]
    out["collab"] = {r.key: (r.value or {}).get("status") for r in db.scalars(select(M.KV).where(M.KV.ns == "collab", M.KV.key.in_(cids)))} if cids else {}
    # a duet without its own file yet plays the other clip as that post shows it now (gone with the post)
    of = {p.edit["duetOf"] for p in posts if isinstance(p.edit, dict) and p.edit.get("duetOf") and not p.edit.get("rendered")}
    out["duet"] = dict(db.execute(select(M.Post.id, M.Post.media_url).where(M.Post.id.in_(of), M.Post.hidden == False, M.Post.publish_at.is_(None),  # noqa: E712
                                                                            M.Post.audience == "public")).all()) if of else {}
    # rendered posts whose automatic captions were made from another file than the one shown
    auto = {p.id: p for p in posts if isinstance(p.edit, dict) and p.edit.get("rendered") and any(isinstance(c, dict) and c.get("auto") for c in p.edit.get("captions") or [])}
    out["autocap"] = set()
    if auto:
        from .caption_range import auto_from_shown
        mid = lambda url: (url or "").split("/")[-1].split(".")[0]  # noqa: E731
        jobs = {r.key: r.value or {} for r in db.scalars(select(M.KV).where(M.KV.ns == "captions", M.KV.key.in_(auto)))}
        src = {i: jobs.get(i, {}).get("src") or p.edit.get("source") for i, p in auto.items()}
        secs = dict(db.execute(select(M.MediaFile.id, M.MediaFile.duration_sec).where(M.MediaFile.id.in_({mid(x) for x in [*src.values(), *(p.media_url for p in auto.values())] if x}))).all())
        out["autocap"] = {i for i, p in auto.items() if not auto_from_shown(jobs.get(i), p.media_url, secs.get(mid(src[i])), secs.get(mid(p.media_url)))}
    return out

def posts_json(db: Session, posts: list, me: M.User) -> list[dict]:
    pre = preload_posts(db, posts); return [post_json(db, p, me, pre) for p in posts]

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

def _refused(u: M.User) -> bool:
    from .routes_deactivate import refused
    return refused(u)

def user_admin_json(u: M.User) -> dict:
    return {"id": u.id, "email": u.email, "handle": u.handle, "name": u.name, "role": u.role, "suspended": _refused(u), "deactivated": u.suspended and not _refused(u), "mfaRequired": u.mfa_required, "twoFactor": bool(u.totp_secret), "createdAt": u.created_at,
            "avatar": u.avatar_social or u.avatar_chat, "lastSeenAt": u.last_seen_at}


def post_label(p, n: int = 80) -> str:
    """A post's words for a title or a list, or what it is when it has none (captions are optional)."""
    t = (p.text or "").strip()
    if t: return t[:n]
    kind = p.media_kind or ("audio" if p.kind == "audio" else None)
    return {"video": "A video Drop", "image": "A photo Drop", "audio": "A sound Drop"}.get(kind, "A Drop")
