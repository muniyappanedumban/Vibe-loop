"""Serialize DB rows into the exact shapes the mobile app's stores use (mobile/src/store/types.ts & useSocial.ts)."""
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from . import models as M
from .post_edit import edit_json, media_json
from .score import loop_score
from .leaving import Leaving

def reactor(r: M.Reaction) -> str:
    """Who reacted, as far as it may be said: the member, or for an anonymous one a label that is the same for that person within this Loop (so people can be counted),
    differs from Loop to Loop, isn't the label of anything they said with their name, and can't be worked out from the member list without the server's key."""
    if not r.anonymous: return r.member_id
    from .hmac_keys import mac
    return "anon_" + mac("serial.anon", f"loop-reaction:{r.loop_id}:{r.member_id}".encode(), 16)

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
    """away: a leaving.Leaving the caller shares across many loops (PERF-2: /bootstrap stays flat), or a set."""
    from .routes_loop_extras import live_members
    if away is None: away = Leaving(db)
    if rs is None: rs = db.scalars(select(M.Reaction).where(M.Reaction.loop_id == l.id).order_by(M.Reaction.at)).all()
    if hasattr(away, "load"): away.load([m["id"] for m in live_members(l)] + [r.member_id for r in rs])   # the copied name in Loop.members is filtered where it is shown; the row stays, so cancelling brings it back
    return {"id": l.id, "ownerId": l.owner_id, "title": l.title, "template": l.template, "sizeLimit": l.size_limit, "minScore": l.min_score, "windowHours": l.window_hours,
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

def _looks_on(db: Session, me: M.User) -> bool:
    from .look_recipe import on
    return on(db, me)   # resolved once per request (realtime.feature)

def _media(db, p, me) -> list:
    """A post's files; the descriptions (M23) only while features.imageAlt is ON for the reader."""
    out = media_json(p.media)
    if any(isinstance(m, dict) and "alt" in m for m in out):
        from .routes_schedule import alts_on
        if not alts_on(db, me): out = [{k: v for k, v in m.items() if k != "alt"} if isinstance(m, dict) else m for m in out]
    return out

def post_json(db: Session, p: M.Post, me: M.User, pre: dict | None = None) -> dict:
    """pre = output of preload_posts() for batch serialization (feed/bootstrap); None → per-post queries."""
    if pre is None: pre = preload_posts(db, [p], me)
    counts = dict(p.seed_reactions or {})
    for k, n in pre["reacts"].get(p.id, {}).items(): counts[k] = counts.get(k, 0) + n
    cms = [c for c in pre["comments"].get(p.id, []) if c.by == me.id or c.by not in pre["away"]]
    return {"id": p.id, "by": me_id(p.author_id, me), "kind": p.kind, "text": p.text, "hue": p.hue, "mood": p.mood, "interest": p.interest, "place": safe_place(p.place),
            **__import__("app.ai_label", fromlist=["json_of"]).json_of(db, p, me),
            "bg": p.bg, "slides": p.slides, "at": p.at, "shares": p.shares, "views": p.views, "mine": p.author_id == me.id,
            "reactions": {**{k: counts.get(k, 0) for k in ["heart", "fire", "laugh", "touch", "clap", "boom"]}, **{k: n for k, n in counts.items() if k.startswith(("m", "f_")) and n >= 1}},
            "comments": [{"by": me_id(c.by, me), "text": c.text, **({"mediaUrl": c.media_url} if c.media_url else {}), **({"moji": c.moji} if c.moji is not None else {})} for c in cms],  # Rich Replies show in previews
            "mediaUrl": p.media_url, "lens": p.lens, **position(p, me), "tags": p.tags or [], "collab": p.collab, "sound": p.sound, "audience": "public" if p.audience == "trial" and p.author_id != me.id else p.audience,      # nobody is told they are the trial
            "mediaKind": p.media_kind, "edit": edit_json(p.edit, (pre.get("duet") or {}).get((p.edit or {}).get("duetOf")), p.id not in (pre.get("autocap") or ()), p.lens, isinstance(p.edit, dict) and "recipe" in p.edit and _looks_on(db, me)), "canvas": p.canvas, "media": _media(db, p, me) or ([{"url": p.media_url, "kind": p.media_kind or "image"}] if p.media_url else []),
            "publishAt": p.publish_at, "scheduled": p.publish_at is not None, "pinned": bool(p.pinned_at), "commentCount": pre["ccount"].get(p.id, 0),
            "poll": ({"q": p.poll["q"], "options": [{"text": o["text"], "votes": o["votes"]} for o in p.poll["options"]], "myVote": (p.poll.get("voters") or {}).get(me.id)} if p.poll else None)}

# EM-13-111: collab label shows only once the partner accepts (kept outside the dict above so other PRs' edits to it don't collide)
_post_json_base = post_json
def post_json(db: Session, p: M.Post, me: M.User, pre: dict | None = None) -> dict:
    if pre is None: pre = preload_posts(db, [p], me)
    d = _post_json_base(db, p, me, pre)
    if p.poll and p.poll.get("right") is not None:
        from .more_chat import quiz_out
        d["poll"] = quiz_out(p.poll, d["poll"], p.author_id == me.id)
    if a := (pre.get("answers") or {}).get(p.id): d["answering"] = a      # the comment this video answers (commentVideoAnswer, OFF)
    if p.id in (pre.get("sponsored") or {}): d["sponsored"], d["sponsoredBy"] = True, pre["sponsored"][p.id]      # handed in for a brand: always said, whatever the post's own words say
    if a := (pre.get("paths") or {}).get(p.id): d["paths"] = a      # what the viewer can choose next (loopPaths, OFF)
    if a := (pre.get("draws") or {}).get(p.id): d["draw"] = a      # something given away under the post (fairDraw, OFF)
    if a := (pre.get("pictures") or {}).get(p.id): d["pictures"] = a      # by media id: what is measured in a photo, what its file says
    if x := (pre.get("extras") or {}).get(p.id):
        from .post_extras import shown as _pxs; d.update(_pxs(db, me, p, x))
    from .media_scope import post_urls, views      # piece two: files of a post not for everybody open only by this viewer's link (and the rule again at serve)
    d["view"] = views(db, post_urls(p), me.id)
    st = (pre.get("collab") or {}).get(p.id, "accepted")
    if p.collab and st != "accepted" and p.author_id != me.id: d["collab"] = None
    d["collabStatus"] = st if p.collab else None
    if p.author_id != me.id and p.author_id in pre.get("hide", ()):   # F14: no numbers leave the server; the app shows nothing in their place
        d["reactions"] = {k: 0 for k in d["reactions"] if not k.startswith(("m", "f_"))}; d["reactionsHidden"] = True
    if p.author_id != me.id and (hm := pre.get("hidem", {}).get(p.author_id)):     # L1676: the author hid these numbers from everybody else
        for k in hm: d[k] = None
        if "commentCount" in hm: d["comments"] = []      # the inline preview would count them too
        d["metricsHidden"] = sorted(hm)
    if p.audience == "chosen" and p.author_id != me.id:      # numbers would tell that others were chosen too; commentCount counts only the comments this person sees
        d["reactions"] = {k: 0 for k in d["reactions"] if not k.startswith(("m", "f_"))}; d["reactionsHidden"] = True; d["views"] = d["shares"] = None
        d["metricsHidden"] = sorted({*d.get("metricsHidden", ()), "views", "shares"})
        if d["poll"]: d["poll"]["options"] = [{**o, "votes": int(i == d["poll"]["myVote"])} for i, o in enumerate(d["poll"]["options"])]
    # Who wrote it and the comments shown with it. /bootstrap's "creators" is only the first accounts with role "creator", so a post by
    # anyone else (or by a later account) had no name in the app and showed "Unknown".
    ids = {p.author_id, *(c.by for c in pre["comments"].get(p.id, []))}
    d["authors"] = {i: pre["authors"][i] for i in ids if i != me.id and i in pre["authors"]}
    from .interactions import allowed      # R44 items 6–7: one rule for the app; the server refuses the same
    d["likesOff"], d["commentsOff"] = not allowed(db, me, "glowLikes", p), not allowed(db, me, "glowComments", p)
    from .version_pairs import shown; d = shown(db, d, p, me)      # versionPairs (OFF): side B's title or cover while a pair runs
    from .early_access import lock      # L1415: a Drop in early access is a locked card for those who haven't paid (earlyAccess, OFF)
    return lock(db, d, p, me)

def counts_hidden(social) -> bool:
    """"Hide reaction counts" of this author. Not set = shown; something unreadable = hidden."""
    if social is None: return False
    p = social.get("privacy", False) if isinstance(social, dict) else 0
    if p is None or p is False: return False
    v = p.get("hideLikes") if isinstance(p, dict) else 0
    return not (v is None or v is False)

METRICS = {"hideViews": "views", "hideShares": "shares", "hideCommentCount": "commentCount"}     # L1676 (tab vibeloop7): reaction counts stay with hideLikes (F14)
def metrics_hidden(social) -> set[str]:
    """The numbers of an author's Drops that only the author sees. Unreadable = hidden."""
    p = social.get("privacy") if isinstance(social, dict) else None
    if not isinstance(p, dict): return set()
    return {f for k, f in METRICS.items() if not (p.get(k) is None or p.get(k) is False)}

def hide_metrics_on(db: Session, author: M.User | None) -> bool:
    """Asked once per author per request (db.info), so a page of one hiding author's Drops resolves their config once."""
    if author is None: return False
    memo = db.info.setdefault("vl_hidem_on", {})
    if author.id not in memo:
        from .realtime import feature
        memo[author.id] = feature(db, author, "hideMetrics") is True
    return memo[author.id]

def author_json(u: M.User) -> dict:
    """The public label next to content: no bio, city, last seen, links or persona faces. Only the Glow photo: avatar_for() falls back
    to the Hush photo, which has its own photoVisibility and must not travel with public content."""
    return {"id": u.id, "name": u.name, "handle": u.handle, "hue": u.hue, "badge": u.badge, "avatar": u.avatar_social}

def block_exists(col, me: M.User):
    """SQL: a block between `me` and the person in `col`, either way."""
    return select(M.Edge.user_id).where(M.Edge.kind == "block", ((M.Edge.user_id == me.id) & (M.Edge.target == col)) | ((M.Edge.user_id == col) & (M.Edge.target == me.id))).exists()

def _others_on_chosen(c, me: M.User):
    """SQL: a comment on a post for chosen people, by somebody who is neither me nor its author. Hidden with every reply under it: nobody but the author learns who else was chosen."""
    return select(M.Post.id).where(M.Post.id == c.post_id, M.Post.audience == "chosen", M.Post.author_id != me.id, M.Post.author_id != c.by, c.by != me.id).exists()

def comments_visible(post_ids: list, me: M.User):
    """SQL condition on M.Comment (owner, 29 Nov 2026): comments by people blocked either way are hidden, with every reply under them,
    so the conversation can't be read through the answers. Your own comments stay yours to see. Nothing is deleted or written:
    unblocking brings everything back. No extra query: it runs inside the SELECT it is added to."""
    from sqlalchemy.orm import aliased
    root = aliased(M.Comment); h = select(root.id).where(root.post_id.in_(post_ids), block_exists(root.by, me) | _others_on_chosen(root, me)).cte("hidden_comments", recursive=True)
    kid = aliased(M.Comment); h = h.union(select(kid.id).join(h, kid.reply_to == h.c.id))
    return (M.Comment.by == me.id) | M.Comment.id.not_in(select(h.c.id))

def authors_for(db: Session, ids: set, me: M.User, away: set | None = None) -> dict:
    """Labels for these people as `me` may see them, in ONE query: nobody suspended (that includes self-deactivated), nobody blocked by
    me or blocking me. Their ids already travel with posts and comments; their name and photo don't."""
    if away is None: away = Leaving(db)
    if hasattr(away, "load"): away.load(ids)
    ids = {i for i in ids if i not in away}   # away: a Leaving (or set) from the caller; somebody leaving is gone for everyone else (integ: leaving/gone_for)
    if not ids: return {}
    out = {u.id: author_json(u) for u in db.scalars(select(M.User).where(M.User.id.in_(ids), M.User.id != me.id, M.User.suspended == False, ~block_exists(M.User.id, me)))}  # noqa: E712
    from .trust import add_seals; add_seals(db, list(out.values()), "glow")      # R123
    return out

def _reacts(db: Session, ids: list) -> dict:
    out: dict = {}
    for pid, k, n in db.execute(select(M.PostReaction.post_id, M.PostReaction.key, func.count()).where(M.PostReaction.post_id.in_(ids)).group_by(M.PostReaction.post_id, M.PostReaction.key)):
        out.setdefault(pid, {})[k] = n
    return out


def _author_flags(db: Session, posts: list) -> tuple[set, dict]:
    socials = list(db.execute(select(M.User.id, M.User.social).where(M.User.id.in_({p.author_id for p in posts}))))
    hide = {i for i, s in socials if counts_hidden(s)}
    hidem = {i: m for i, s in socials if (m := metrics_hidden(s)) and hide_metrics_on(db, db.get(M.User, i))}   # L1676: the AUTHOR's choice under the author's switch (features.hideMetrics OFF), whoever looks
    return hide, hidem


def _inline_comments(db: Session, ids: list, me: M.User | None) -> tuple[dict, dict]:
    vis = (M.Comment.post_id.in_(ids), M.Comment.held == False)  # noqa: E712
    if me is not None: vis = (*vis, comments_visible(ids, me))  # inline comments and the count agree with the comments screen
    rn = func.row_number().over(partition_by=M.Comment.post_id, order_by=(M.Comment.at, M.Comment.id)).label("rn")
    sub = select(M.Comment.id, rn).where(*vis).subquery()
    comments: dict = {}
    for c in db.scalars(select(M.Comment).join(sub, sub.c.id == M.Comment.id).where(sub.c.rn <= POST_COMMENTS_INLINE).order_by(M.Comment.post_id, M.Comment.at, M.Comment.id)):
        comments.setdefault(c.post_id, []).append(c)
    return comments, dict(db.execute(select(M.Comment.post_id, func.count()).where(*vis).group_by(M.Comment.post_id)).all())


def _collab(db: Session, posts: list) -> dict:
    # EM-13-111: collab tags need the partner's yes (KV "collab"/<post id>); posts from before this have no row = accepted
    cids = [p.id for p in posts if p.collab]
    return {r.key: (r.value or {}).get("status") for r in db.scalars(select(M.KV).where(M.KV.ns == "collab", M.KV.key.in_(cids)))} if cids else {}


def _duets(db: Session, posts: list) -> dict:
    # a duet without its own file yet plays the other clip as that post shows it now (gone with the post)
    of = {p.edit["duetOf"] for p in posts if isinstance(p.edit, dict) and p.edit.get("duetOf") and not p.edit.get("rendered")}
    return dict(db.execute(select(M.Post.id, M.Post.media_url).where(M.Post.id.in_(of), M.Post.hidden == False, M.Post.publish_at.is_(None),  # noqa: E712
                                                                     M.Post.audience == "public")).all()) if of else {}


def _autocaps(db: Session, posts: list) -> set:
    # rendered posts whose automatic captions were made from another file than the one shown
    auto = {p.id: p for p in posts if isinstance(p.edit, dict) and p.edit.get("rendered") and any(isinstance(c, dict) and c.get("auto") for c in p.edit.get("captions") or [])}
    if not auto: return set()
    from .caption_range import auto_from_shown
    mid = lambda url: (url or "").split("/")[-1].split(".")[0]  # noqa: E731
    jobs = {r.key: r.value or {} for r in db.scalars(select(M.KV).where(M.KV.ns == "captions", M.KV.key.in_(auto)))}
    src = {i: jobs.get(i, {}).get("src") or p.edit.get("source") for i, p in auto.items()}
    secs = dict(db.execute(select(M.MediaFile.id, M.MediaFile.duration_sec).where(M.MediaFile.id.in_({mid(x) for x in [*src.values(), *(p.media_url for p in auto.values())] if x}))).all())
    return {i for i, p in auto.items() if not auto_from_shown(jobs.get(i), p.media_url, secs.get(mid(src[i])), secs.get(mid(p.media_url)))}


def preload_posts(db: Session, posts: list, me: M.User | None = None, known: tuple | None = None) -> dict:
    """3 queries for any number of posts (reaction counts, inline comments via window function, comment totals) — no N+1.
    Split into one helper per part (complexity backlog, no change in behaviour); the order stays: the comments are read before
    the people who wrote them are loaded."""
    ids = [p.id for p in posts]
    out = {"reacts": {}, "comments": {}, "ccount": {}, "hide": set(), "authors": {}, "away": __import__("app.leaving", fromlist=["Away"]).Away(db, me) if me is not None else Leaving(db)}   # owner's rule: inline comments of anyone away (blocked, leaving, deactivated, pending deletion) are not shown
    if not ids: return out
    from .social_extras import answers; out["answers"] = answers(db, ids, out["away"])
    from .brand_campaigns import sponsored; out["sponsored"] = sponsored(db, ids)
    from .loop_paths import choices; out["paths"] = choices(db, ids, me)
    from .fair_draw import cards; out["draws"] = cards(db, ids, me)
    from .picture_words import cards as _pics; out["pictures"] = _pics(db, posts, me)      # words for photos without a description, and "may be edited" (pictureWords, editedSigns, OFF)
    from .post_extras import extras as _px; out["extras"] = _px(db, ids)      # captions in more languages, before/after, festival frame (all OFF)
    out["reacts"] = _reacts(db, ids)
    out["hide"], out["hidem"] = _author_flags(db, posts)
    out["comments"], out["ccount"] = _inline_comments(db, ids, me)
    out["collab"] = _collab(db, posts)
    out["duet"] = _duets(db, posts)
    out["autocap"] = _autocaps(db, posts)
    if me is not None:
        from .media_scope import held, post_urls
        out["held"] = held(db, [x for p in posts for x in post_urls(p)])
    uids = {p.author_id for p in posts} | {c.by for cs in out["comments"].values() for c in cs}
    out["away"].load(uids)
    if me is not None:
        if known:      # (labels, ids already asked) from the caller: only the people not asked yet cost a query (boot: Blink and post authors in one)
            got, asked = known; out["authors"] = {**{i: got[i] for i in uids if i in got}, **authors_for(db, set(uids) - set(asked), me, out["away"])}
        else: out["authors"] = authors_for(db, uids, me, out["away"])
    return out

def posts_json(db: Session, posts: list, me: M.User, known: tuple | None = None) -> list[dict]:
    pre = preload_posts(db, posts, me, known); return [post_json(db, p, me, pre) for p in posts]

def creator_json(u: M.User, followers: int, friends: set | None = None) -> dict:
    from .v2common import glow_photo, last_seen_for, mood_drop
    from .profile_parts import public
    return public(u, {"id": u.id, "name": u.name, "handle": u.handle, "hue": u.hue, "city": u.city, "badge": u.badge, "bio": u.bio, "followers": followers,
            "avatar": glow_photo(u, friends), "lastSeen": last_seen_for(u), "moodDrop": mood_drop(u), "pronouns": u.pronouns or "", "cover": u.cover,
            "tagline": (u.profile or {}).get("tagline") or "", "links": u.links or []})

def chat_json(db: Session, c: M.Chat, me: M.User, msgs: list | None = None) -> dict:
    st = (c.state or {}).get(me.id, {})
    if msgs is None: msgs = list(reversed(db.scalars(select(M.Message).where(M.Message.chat_id == c.id).order_by(M.Message.at.desc()).limit(100)).all()))  # newest 100
    return {"id": c.id, "title": c.title, "group": c.group, "members": [m for m in c.members if m != me.id], "pinned": st.get("pinned", False), "muted": st.get("muted", False),
            "request": st.get("request", False), "msgs": [{"id": m.id, "from": me_id(m.sender, me), "text": m.text, "at": m.at, "react": m.react} for m in msgs]}

def _refused(u: M.User) -> bool:
    from .routes_deactivate import refused
    return refused(u)

def user_admin_json(u: M.User) -> dict:
    return {"shortId": __import__("app.v2common", fromlist=["x"]).short_shown(u), "id": u.id, "email": __import__("app.v2common", fromlist=["x"]).real_email(u.email), "handle": u.handle, "name": u.name, "role": u.role, "suspended": _refused(u), "deactivated": u.suspended and not _refused(u), "mfaRequired": u.mfa_required, "twoFactor": bool(u.totp_secret), "createdAt": u.created_at,
            "avatar": u.avatar_social or u.avatar_chat, "lastSeenAt": u.last_seen_at, "tag": person_tag(u)}


def person_tag(u: M.User) -> str:
    """UX 56: what a staff page may change on a person (role, suspension, required second step); a change made from an older copy is refused."""
    from .edit_tag import tag
    return tag([u.role, bool(u.suspended), bool(u.mfa_required)])


def post_label(p, n: int = 80) -> str:
    """A post's words for a title or a list, or what it is when it has none (captions are optional)."""
    t = (p.text or "").strip()
    if t: return t[:n]
    kind = p.media_kind or ("audio" if p.kind == "audio" else None)
    return {"video": "A video Drop", "image": "A photo Drop", "audio": "A sound Drop"}.get(kind, "A Drop")
