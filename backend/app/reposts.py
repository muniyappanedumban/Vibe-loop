"""R72 slice 3 (vibeloop7): repost a Drop, ONLY WHEN ITS AUTHOR ALLOWS IT (owner decision via the coordinator). features.reposts, OFF.

  PUT  /posts/{pid}/reposts {allow}      the author allows or stops reposts of one Drop (canvas.allowReposts)
  GET/PUT /me/reposts-default {allow}    the author's default for Drops without their own choice (settings.repostsDefault); OFF by default
  POST /posts/{pid}/repost {text?}       a new Drop of the reposter's: canvas.repostOf = the original's id
  GET  /posts/{pid}/repost-of            the original Drop's card for a repost, credited to its author; 404 once it can't be shown
The original is checked every time it is shown, not copied: deleting it, hiding it, making it or the account private, the author
switching reposts off, or a block either way takes it out of every repost at once. A repost of a repost points at the original.
No new storage: the Drop's own canvas JSON and the author's settings (both go with their account already)."""
from fastapi import APIRouter, Depends, HTTPException, Body
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user
from .ratelimit import write_limit

router = APIRouter()


def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "reposts"): raise HTTPException(403, "Reposts are turned off")


def account_default(a: M.User | None) -> bool:
    return isinstance(a and a.settings, dict) and a.settings.get("repostsDefault") is True


def allowed(db: Session, p: M.Post) -> bool:
    c = p.canvas if isinstance(p.canvas, dict) else {}
    if "allowReposts" in c: return c["allowReposts"] is True
    return account_default(db.get(M.User, p.author_id))


def showable(db: Session, p: M.Post | None, viewer: M.User, by: str | None = None) -> bool:
    """The original may be shown inside a repost to this viewer right now. by: whose repost; our official account shows it on the author's own yes to it (credit_repost)."""
    from .credit_repost import said_yes
    from .private_account import is_private
    from .leaving import blocked_between, gone_for
    from .routes_feed import can_see
    if not p or p.hidden or p.publish_at or p.audience != "public" or not (allowed(db, p) or (by is not None and said_yes(db, p, by))): return False
    a = db.get(M.User, p.author_id)
    if not a or gone_for(viewer, a) or is_private(a): return False      # a minor's public Drop may be reposted, always credited (owner, 5 Dec)
    if a.id != viewer.id and blocked_between(db, viewer.id, a.id): return False
    return can_see(db, p, viewer)


@router.put("/posts/{pid}/reposts")
def set_allow(pid: str, allow: bool = Body(..., embed=True), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    p = db.get(M.Post, pid[:40])
    if not p or p.hidden or p.author_id != u.id: raise HTTPException(404, "Post not found")
    p.canvas = {**(p.canvas or {}), "allowReposts": bool(allow)}; db.commit(); return {"allow": allow}


@router.get("/me/reposts-default")
def get_default(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); return {"allow": account_default(u)}


@router.put("/me/reposts-default")
def put_default(allow: bool = Body(..., embed=True), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .private_account import fresh_settings
    u = fresh_settings(db, u); u.settings = {**(u.settings or {}), "repostsDefault": bool(allow)}; db.commit(); return {"allow": bool(allow)}


class RepostIn(BaseModel): text: str = Field(default="", max_length=2200)


@router.post("/posts/{pid}/repost")
def repost(pid: str, b: RepostIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .v2common import publishing_open; publishing_open(db)
    _on(db, u)
    from .routes_feed import viewable_post
    o = through = viewable_post(db, pid[:40], u)
    root = (o.canvas or {}).get("repostOf") if isinstance(o.canvas, dict) else None
    if root: o = viewable_post(db, str(root), u)
    if o.author_id == u.id: raise HTTPException(400, "That's your own Drop")
    if not showable(db, o, u): raise HTTPException(403, "Its author doesn't allow reposts")
    from .main import PostIn, create_post
    from .serial import post_json
    pin = PostIn(kind="thought", text=b.text.strip(), interest=o.interest or "Life", audience="public"); pin._content = True
    out = create_post(pin, u, db)
    p = db.get(M.Post, out["id"]); p.canvas = {**(p.canvas or {}), "repostOf": o.id, **__import__("app.handy_live", fromlist=["via"]).via(db, u, through, o)}
    db.commit(); return post_json(db, p, u)


@router.get("/posts/{pid}/repost-of")
def repost_of(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .routes_feed import viewable_post
    from .serial import post_json
    r = viewable_post(db, pid[:40], u); oid = (r.canvas or {}).get("repostOf") if isinstance(r.canvas, dict) else None
    o = db.get(M.Post, str(oid)) if oid else None
    if not showable(db, o, u, r.author_id): raise HTTPException(404, "The original Drop isn't available")
    a = db.get(M.User, o.author_id)
    return {"post": post_json(db, o, u), "author": {"id": a.id, "handle": a.handle, "name": a.name}}


@router.get("/posts/{pid}/repost-info")
def repost_info(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What the app may offer this viewer for a Drop: canRepost is false for their own Drop, reposts off, a private account or a block."""
    _on(db, u)
    from .routes_feed import viewable_post
    p = viewable_post(db, pid[:40], u)
    root = (p.canvas or {}).get("repostOf") if isinstance(p.canvas, dict) else None
    o = db.get(M.Post, str(root)) if root else p
    return {"canRepost": bool(o) and o.author_id != u.id and showable(db, o, u), "allow": allowed(db, p) if p.author_id == u.id else None}


# ---------- R187 section 21: repost a Blink (features.blinkReposts, OFF) ----------
# Rule (owner, via the coordinator, 11 Dec): only a PUBLIC Blink can be reposted: never one for close friends or chosen people,
# never one from a private account, never an expired one. The original is always credited (shown with its author). The author
# can turn reposts of their Blinks off (settings.blinkRepostsOff). Minors' posts are not blocked (owner, 5 Dec: allowed, credited).
# A repost is the reposter's own public Blink with the original's id kept in KV "blinkrepost" (key "<reposter>:<repost>", erased
# with the reposter's account). The original is checked every time it is shown, not copied.
BR_NS = "blinkrepost"


def _blink_on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "blinkReposts"): raise HTTPException(403, "Blink reposts are turned off")


def blink_reposts_allowed(a: M.User | None) -> bool:
    return bool(a) and not (isinstance(a.settings, dict) and a.settings.get("blinkRepostsOff") is True)


def blink_showable(db: Session, s: M.Spark | None, viewer: M.User) -> bool:
    """The original Blink may be shown inside a repost to this viewer right now (and so may be reposted by them)."""
    from .private_account import is_private
    from .leaving import blocked_between, gone_for
    if not s or s.close or s.include_ids is not None: return False                       # public only: never close friends or chosen people
    if s.expires_at is not None and s.expires_at <= M.now_ms(): return False               # never an expired one
    if viewer.id in (s.hide_from or []): return False                                      # the author hid their Blinks from this person
    a = db.get(M.User, s.author_id)
    if not a or gone_for(viewer, a) or is_private(a) or not blink_reposts_allowed(a): return False
    if a.id != viewer.id and blocked_between(db, viewer.id, a.id): return False
    return True


def _root(db: Session, s: M.Spark) -> M.Spark | None:
    """A repost of a repost points at the original."""
    kv = db.get(M.KV, (BR_NS, f"{s.author_id}:{s.id}"))
    return db.get(M.Spark, str(kv.value.get("of"))) if kv and isinstance(kv.value, dict) else s      # a post card over somebody's post (kind "post") has no Blink behind it: it isn't reposted


@router.get("/me/blink-reposts")
def get_blink_reposts(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _blink_on(db, u); return {"allow": blink_reposts_allowed(u)}


@router.put("/me/blink-reposts")
def put_blink_reposts(allow: bool = Body(..., embed=True), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _blink_on(db, u)
    from .private_account import fresh_settings
    u = fresh_settings(db, u); u.settings = {**(u.settings or {}), "blinkRepostsOff": not allow}; db.commit(); return {"allow": bool(allow)}


class BlinkRepostIn(BaseModel): text: str = Field(default="", max_length=200)


@router.post("/sparks/{sid}/repost")
def repost_blink(sid: str, b: BlinkRepostIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .v2common import publishing_open; publishing_open(db)
    from .routes_trust import assert_not_restricted; assert_not_restricted(u)
    _blink_on(db, u)
    s = db.get(M.Spark, sid[:40]); o = _root(db, s) if s else None
    if not o or (not blink_showable(db, o, u) and o.author_id != u.id): raise HTTPException(404, "Blink not found")
    if o.author_id == u.id: raise HTTPException(400, "That's your own Blink")
    r = M.Spark(id=M.nid("s"), author_id=u.id, hue=o.hue, text=b.text.strip(), close=False, expires_at=M.now_ms() + 24 * 3_600_000)
    db.add(r); db.flush()
    db.merge(M.KV(ns=BR_NS, key=f"{u.id}:{r.id}", value={"of": o.id, "at": M.now_ms()}))
    from .security import audit
    audit(db, u.handle, "spark.repost", o.id); db.commit()
    from .routes_media import spark_out
    return {**spark_out(r), "repostOf": o.id}


@router.get("/sparks/{sid}/repost-of")
def blink_repost_of(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The original Blink of a repost, credited to its author; 404 once it can't be shown."""
    _blink_on(db, u)
    r = db.get(M.Spark, sid[:40])
    kv = db.get(M.KV, (BR_NS, f"{r.author_id}:{r.id}")) if r else None
    o = db.get(M.Spark, str(kv.value.get("of"))) if kv and isinstance(kv.value, dict) else None
    if not blink_showable(db, o, u): raise HTTPException(404, "The original Blink isn't available")
    from .routes_media import spark_out
    from .leaving import gone_for
    a = db.get(M.User, o.author_id)
    if not a or gone_for(u, a): raise HTTPException(404, "The original Blink isn't available")   # asked here too, where the author is named
    return {"blink": {**spark_out(o), "by": a.id}, "author": {"id": a.id, "handle": a.handle, "name": a.name}}


@router.get("/sparks/{sid}/repost-info")
def blink_repost_info(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What the app may offer this viewer for a Blink: canRepost is false for their own, a private one, an expired one, or reposts off."""
    _blink_on(db, u)
    s = db.get(M.Spark, sid[:40]); o = _root(db, s) if s else None
    return {"canRepost": bool(o) and o.author_id != u.id and blink_showable(db, o, u), "mentioned": bool(s) and _mentions(db, s, u)}


def _mentions(db: Session, s: M.Spark, u: M.User) -> bool:
    """This Blink mentions me (storyMentionShare): the app then offers to share it."""
    from sqlalchemy import select
    from .realtime import feature
    from .routes_blink_stickers import BlinkSticker
    if s.author_id == u.id or not feature(db, u, "storyMentionShare"): return False
    return any((c or {}).get("userId") == u.id for c in db.scalars(select(BlinkSticker.config).where(BlinkSticker.spark_id == s.id, BlinkSticker.kind == "mention")))


def drop_orphans(db: Session, u: M.User, sparks: list) -> list:
    """Leave out repost Blinks whose original can't be shown to this viewer (deleted, expired, made private or close, the author
    stopped reposts, a block, a leaving account) and every repost while blinkReposts is off: a repost is never left without its
    original. One read of the KV rows for the whole list."""
    if not sparks: return sparks
    keys = {f"{s.author_id}:{s.id}": s.id for s in sparks}
    from sqlalchemy import select
    rows = db.scalars(select(M.KV).where(M.KV.ns == BR_NS, M.KV.key.in_(list(keys)))).all()
    if not rows: return sparks
    from .realtime import feature
    on = feature(db, u, "blinkReposts")
    bad = set()
    for kv in rows:
        if isinstance(kv.value, dict) and kv.value.get("kind") == "post":      # a post card: it goes when its post can't be shown, whatever the switches say
            if not card_ok(db, db.get(M.Post, str(kv.value.get("of"))), kv.key.split(":", 1)[0], u): bad.add(keys[kv.key])
            continue
        o = db.get(M.Spark, str((kv.value or {}).get("of"))) if on and isinstance(kv.value, dict) else None
        if not on or not blink_showable(db, o, u): bad.add(keys[kv.key])
    return [s for s in sparks if s.id not in bad]


def repost_cards(db: Session, u: M.User, sparks: list) -> dict:
    """{repost id: the ORIGINAL's card} for the Blink viewer to draw the original's photo or video inline (agreed with vibeloop6,
    11 Dec): its media, hue, lens, place, layers and author. Only for an original this viewer may see now (the same rule as the
    credit), and nothing while blinkReposts is off: the viewer then draws today's hue and text."""
    from .realtime import feature
    if not sparks or not feature(db, u, "blinkReposts"): return {}
    from sqlalchemy import select
    from .leaving import gone_for
    from .routes_media import blink_url, spark_out
    from . import look_recipe
    keys = {f"{s.author_id}:{s.id}": s.id for s in sparks}
    shown = []
    for kv in db.scalars(select(M.KV).where(M.KV.ns == BR_NS, M.KV.key.in_(list(keys)))):
        o = db.get(M.Spark, str((kv.value or {}).get("of"))) if isinstance(kv.value, dict) else None
        if not blink_showable(db, o, u): continue
        a = db.get(M.User, o.author_id)
        if not a or gone_for(u, a): continue
        shown.append((keys[kv.key], o, a))
    looks = look_recipe.blinks(db, u, [o for _, o, _ in shown])   # one read for the whole tray
    out = {}
    for rid, o, a in shown:
        look = looks.get(o.id, {})
        out[rid] = {"id": o.id, "mediaUrl": blink_url(o), "hue": o.hue, "lens": o.lens, "place": spark_out(o)["place"],
                             "layers": look.get("layers") or [], "author": {"id": a.id, "handle": a.handle, "name": a.name}}
    return out


# ---------- Post cards (owner, 17 Dec 2026; features.postCards, OFF): a post as a picture for a story ----------
# The picture is drawn in the app from what is said here: the name, handle and mark come from the account, never from typing. A card that carries
# a post keeps that post's id beside the story (the same KV "blinkrepost", kind "post"), so the story leaves with the post.
from .config_resolver import BASE as _B  # noqa: E402
from .feature_center import META as _META, USER_OFF as _USER_OFF  # noqa: E402
_B["features"].setdefault("postCards", False); _META.setdefault("postCards", ("glow", "vibeloop2", "normal", ["storyMaker"])); _USER_OFF.add("postCards")


def card_ok(db: Session, p: M.Post | None, maker_id: str, viewer: M.User) -> bool:
    """This post may stand on a card made by maker_id, for this viewer, right now. One's own: public and not removed. Somebody else's: also only
    when its author lets others pass it on (showable). Never one marked for adults, never one in early access."""
    from .adult_posts import is_adult
    from .early_access import windows
    from .leaving import blocked_between
    from .routes_feed import can_see
    if not p or p.hidden or p.publish_at or p.audience != "public" or is_adult(db, p.id) or p.id in windows(db): return False
    if p.author_id != maker_id: return showable(db, p, viewer)
    return can_see(db, p, viewer) and (p.author_id == viewer.id or not blocked_between(db, viewer.id, p.author_id))


def card_post(db: Session, pid: str, u: M.User) -> M.Post:
    """The post a card may carry; a repost stands for its original."""
    from .realtime import feature
    if not feature(db, u, "postCards"): raise HTTPException(403, "Post cards are turned off")
    p = db.get(M.Post, pid[:40]); root = (p.canvas or {}).get("repostOf") if p and isinstance(p.canvas, dict) else None
    if root: p = db.get(M.Post, str(root))
    if not card_ok(db, p, u.id, u): raise HTTPException(404, "This post can't be put on a card")
    return p


def keep_card(db: Session, s: M.Spark, p: M.Post) -> None:
    db.merge(M.KV(ns=BR_NS, key=f"{s.author_id}:{s.id}", value={"of": p.id, "kind": "post", "at": M.now_ms()}))


def card_links(db: Session, sparks: list) -> dict:
    """{story id: {"of": post id}}: what a tap on a card opens. Asked after drop_orphans, so the post can be shown."""
    if not sparks: return {}
    from sqlalchemy import select
    keys = {f"{s.author_id}:{s.id}": s.id for s in sparks}
    return {keys[k.key]: {"of": k.value["of"]} for k in db.scalars(select(M.KV).where(M.KV.ns == BR_NS, M.KV.key.in_(list(keys)))) if isinstance(k.value, dict) and k.value.get("kind") == "post"}


def _who(a: M.User) -> dict:
    return {"name": a.name, "handle": a.handle, "mark": bool(a.badge), "photo": a.avatar_social}


def _pictures(p: M.Post) -> list[str]:
    """Photos as they were posted. One that was cropped or turned afterwards is left out: the file still holds what its author cut off."""
    turned = (p.canvas or {}).get("photos") if isinstance(p.canvas, dict) else None
    items = [x for x in (p.media or []) if isinstance(x, dict)] or ([{"url": p.media_url, "kind": p.media_kind or "image"}] if p.media_url else [])
    out = []
    for i, x in enumerate(items):
        if x.get("edit") or (isinstance(turned, list) and i < len(turned) and turned[i]): continue
        url = x.get("poster") if x.get("kind") == "video" else x.get("url")
        if url: out.append(url)
    return out[:4]


@router.get("/sparks/cards/{pid}")
def card_data(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What a card shows. "me": who is making it. Else a post with who wrote it."""
    from .realtime import feature
    if not feature(db, u, "postCards"): raise HTTPException(403, "Post cards are turned off")
    if pid == "me": return _who(u)
    p = card_post(db, pid, u)
    return {"id": p.id, "mine": p.author_id == u.id, **_who(db.get(M.User, p.author_id)), "text": p.text or "", "at": p.at, "pictures": _pictures(p)}
