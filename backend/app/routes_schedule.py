"""Glow multi-photo posts + scheduled posts.

Multi-photo: POST /posts takes `media: [{url}]` — the author's own uploads (image/video), order preserved, capped by
limits.maxPhotosPerPost. Scheduling: POST /posts takes `publishAt` (ms) — future, ≤ limits.scheduleMaxDays, switch
defaults.glow.schedulePosts. A scheduled post (publish_at set) is visible only to its author until it goes live; the
background loop (every 30 s) and feed/profile reads publish due posts and notify the author.
"""
import logging, threading
from fastapi import APIRouter, Depends, HTTPException
from .routes_archive import ARCHIVED  # archived posts are not scheduled posts
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from .db import get_db, SessionLocal
from . import models as M
from .security import current_user, require, audit
from .serial import post_json, posts_json

log = logging.getLogger("vibeloop.schedule")
router = APIRouter()
from .perms import perm
STAFF = perm("moderation")
DAY = 86_400_000
RETRY_MS = 5 * 60_000
FAILED_NS = "post_failed"      # KV post_failed/<post id> = {at, n}: a planned post that couldn't go out at its time (still tried every RETRY_MS)
MIN_LEAD_MS = 60_000  # a scheduled time must be at least a minute ahead


def check_media_list(db: Session, u: M.User, urls: list[str] | None, max_items: int, video_max_sec: int, publish: bool = True, had: list[str] | None = None) -> list[dict] | None:
    """publish=False: a scheduled post. Its files are only checked now and published when the post goes live (publish_files). Validate an ordered media list: own uploads only, image/video, no duplicates, no snap media, ≤ admin limit."""
    if not urls: return None
    if len(urls) > max_items: raise HTTPException(400, f"Posts can have at most {max_items} photos")
    if len(set(urls)) != len(urls): raise HTTPException(400, "The same photo is in the post twice")
    from .routes_media import mark_public
    from .routes_uploads import check_video_length
    from .realtime import feature
    out = []; audio_on = feature(db, u, "audioSlides") and feature(db, u, "audioPosts")
    for url in urls:
        mf = db.get(M.MediaFile, url.split("/")[-1].split(".")[0])
        if not mf or mf.owner_id != u.id: raise HTTPException(400, "Upload the media first")
        if mf.kind == "audio" and (audio_on or url in (had or [])):      # M3: a sound between the photos (one that was in the post already may stay); the first item is the cover, so it can be seen
            from .routes_sounds import _audio_file, _max_sec
            if not out: raise HTTPException(400, "The first item must be a photo or a video")
            _audio_file(db, u, url, _max_sec(db, u))
        elif mf.kind not in ("image", "video"): raise HTTPException(400, "Posts can only hold photos and videos")
        if mf.scan_status == "blocked": raise HTTPException(400, "This file can't be posted")
        from .transfer_limits import fits_section; fits_section(db, u, mf, "glow")   # R96: a post is Glow, whatever the upload claimed
        check_video_length(mf, video_max_sec)
        if publish: mark_public(db, url, u)
        else: may(db, url, u)
        out.append({"url": url, "kind": mf.kind})
    return out


def alts_on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, "imageAlt")


def alt_words(db: Session, u: M.User, items, old=None) -> str:
    """The descriptions in a request that aren't already on that picture, for the text checks the caption gets."""
    had = {m["url"]: m.get("alt") for m in old or [] if isinstance(m, dict) and m.get("url")}
    return " ".join(a for m in items or [] if m.alt and (a := " ".join(m.alt.split())) and a != had.get(m.url)) if alts_on(db, u) else ""


def with_alts(db: Session, u: M.User, media: list[dict] | None, items, old=None) -> list[dict] | None:
    """M23: the person's own description of each picture. Not sent (an older app) = the stored one stays, "" takes it away. Nothing new is taken while features.imageAlt is OFF."""
    had = {m["url"]: m["alt"] for m in old or [] if isinstance(m, dict) and m.get("alt")}; on = alts_on(db, u); sent = {m.url: m.alt for m in items or []}
    for m in media or []:
        new = sent.get(m["url"]) if on else None
        alt = had.get(m["url"]) if new is None else " ".join(new.split())
        if alt: m["alt"] = alt
    return media


def check_publish_at(db: Session, u: M.User, at: int, *, require_switch: bool = True) -> int:
    from .user_app import setting
    if require_switch and not setting(db, "defaults.glow.schedulePosts", u): raise HTTPException(403, "Scheduled posts are turned off")
    now = M.now_ms(); days = setting(db, "limits.scheduleMaxDays", u)
    if at < now + MIN_LEAD_MS: raise HTTPException(400, "Pick a time at least a minute from now")
    if at > now + days * DAY: raise HTTPException(400, f"Posts can be scheduled at most {days} days ahead")
    return int(at)


def _notify(db: Session, p: M.Post):
    n = M.Notice(user_id=p.author_id, kind="post", title="Your scheduled post is live", body=__import__("app.serial", fromlist=["post_label"]).post_label(p, 120), route="PostDetail", params={"id": p.id})
    db.add(n); db.flush()
    try:
        from .push import queue
        queue(p.author_id, "post", n.title, n.body, {"route": "PostDetail", "params": {"id": p.id}})
    except Exception: pass


def may(db: Session, url: str | None, u: M.User):
    """The same answer mark_public would give, without publishing yet."""
    if not url or not url.startswith("/media/"): return
    from .media_publish import may_publish
    mf = db.get(M.MediaFile, url.split("/")[-1].split(".")[0].split("?")[0])
    if mf and (why := may_publish(db, mf, u.id)): raise HTTPException(400, why)

def publish_files(db: Session, p: M.Post):
    """When a scheduled post goes live: its own files become public now. One that can't be published any more (it was sent in private meanwhile) stays closed: the post shows without it."""
    from .media_publish import publish
    closed = 0
    for url in {p.media_url, *((m or {}).get("url") for m in (p.media or []))}:
        mf = db.get(M.MediaFile, url.split("/")[-1].split(".")[0]) if isinstance(url, str) and url.startswith("/media/") else None
        if mf and not mf.public:
            try: publish(db, mf, p.author_id)      # the one door that makes a file public (test_publish_check)
            except HTTPException: closed += 1
    if closed:      # the author is told, never anybody else; nothing names where the file went
        db.add(M.Notice(user_id=p.author_id, kind="post", title="A photo or video of your scheduled post stayed private",
                        body="It was shared privately before the post went live, so it won't show to others in this post. Edit the post to add a fresh upload.", route="PostDetail", params={"id": p.id}))

def _words(db: Session, p: M.Post):
    from . import safety_words; safety_words.post(db, db.get(M.User, p.author_id), p)      # R127: public from now on


def _opened(db: Session, p: M.Post):
    """Everything a new post gets at once; the notice last, so one that failed isn't announced again and again."""
    publish_files(db, p); _words(db, p)
    if (f := db.get(M.KV, (FAILED_NS, p.id))): db.delete(f)      # it went out after all: no longer in Didn't go out
    if by := db.get(M.User, p.author_id):
        from .social_notify import mentions; mentions(db, p.text, by, p, "in a post"); from .chosen_posts import tell; tell(db, p, by)      # the people it names hear of it now, not when it was planned
        from .hype_circle import after_post as _hype; _hype(db, by, p)      # L731: a scheduled Drop goes to the creator's Hype Circle when it goes live
    _notify(db, p)


def _go_live(db: Session, p: M.Post):
    p.at = M.now_ms(); p.publish_at = None; _opened(db, p)


def publish_due(db: Session) -> int:
    """Publish every scheduled post whose time has come. UPDATE … RETURNING makes it safe when the loop and a request race."""
    from .v2common import kill_on
    if kill_on(db, "publishing"): return 0   # they go out when the stop is over
    now = M.now_ms()
    ids = db.scalars(update(M.Post).where(M.Post.publish_at.is_not(None), M.Post.publish_at != ARCHIVED, M.Post.publish_at <= now, M.Post.hidden == False)  # noqa: E712
                     .values(publish_at=None).returning(M.Post.id)).all()
    if not ids: return 0
    bad = 0
    for p in db.scalars(select(M.Post).where(M.Post.id.in_(ids))):
        pid = p.id
        try:
            with db.begin_nested(): _opened(db, p); db.flush()
        except Exception:      # one broken post doesn't hold up everybody else's (or the feed that asked): it stays planned and is tried again
            log.exception("scheduled post %s failed", pid); bad += 1
            db.execute(update(M.Post).where(M.Post.id == pid).values(publish_at=now + RETRY_MS).execution_options(synchronize_session=False))
            was = db.get(M.KV, (FAILED_NS, pid)); db.merge(M.KV(ns=FAILED_NS, key=pid, value={"at": now, "n": int(((was.value if was else None) or {}).get("n", 0)) + 1}))      # the author sees it (Didn't go out)
    db.commit(); return len(ids) - bad


def schedule_loop(stop: threading.Event, every_sec: int = 30):
    while not stop.wait(every_sec):
        db = SessionLocal()
        try: from .routes_pages import publish_later; publish_later(db)      # website pages and blog posts with a chosen time
        except Exception: log.exception("planned pages failed"); db.rollback()
        try: publish_due(db)
        except Exception: log.exception("scheduled-post publish failed"); db.rollback()
        try: from .routes_live import sweep; sweep(db)
        except Exception: log.exception("lives without a host failed"); db.rollback()
        try:
            from . import jobs, planner, notes, notif_rules, notif_reset, flashcards; jobs.each(db, planner.remind_due, notes.remind_due, notif_rules.digest_due, notif_rules.quiet_due, __import__('app.handy_live', fromlist=['evening_due']).evening_due, __import__('app.business_notify', fromlist=['send_due']).send_due, __import__('app.biz_plan', fromlist=['send_due']).send_due); notif_reset.remind_due(db); flashcards.remind_due(db); __import__('app.pet_care', fromlist=['remind_due']).remind_due(db)  # CAT10K M035/M036 task reminders + event alerts
        except Exception: log.exception("planner reminders failed"); db.rollback()
        try:
            from . import routes_live_schedule; routes_live_schedule.tell_due(db)
        except Exception: log.exception("live reminders failed"); db.rollback()
        try:
            from . import more_glow; more_glow.run_alerts(db)      # tell me when a person posts (postAlerts OFF: returns at once)
        except Exception: log.exception("post alerts failed"); db.rollback()
        try:
            from . import biz_webhooks; biz_webhooks.send_due(db)      # L277 (bizWebhooks OFF: returns at once)
        except Exception: log.exception("business webhooks failed"); db.rollback()
        try:
            from . import lead_list; lead_list.send_due(db)      # new leads to the business's own list (leadListLink OFF: none wait)
        except Exception: log.exception("customer list links failed"); db.rollback()
        finally: db.close()


def _mine(db: Session, pid: str, u: M.User) -> M.Post:
    p = db.get(M.Post, pid[:40], with_for_update={"key_share": True}, populate_existing=True)      # it may be going live at this moment
    if not p or p.author_id != u.id or p.hidden or p.publish_at is None or p.publish_at == ARCHIVED: raise HTTPException(404, "Scheduled post not found")
    return p


@router.get("/posts/scheduled")
def list_scheduled(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .user_app import setting
    publish_due(db)
    rows = db.scalars(select(M.Post).where(M.Post.author_id == u.id, M.Post.hidden == False, M.Post.publish_at.is_not(None), M.Post.publish_at != ARCHIVED)  # noqa: E712
                      .order_by(M.Post.publish_at, M.Post.id).limit(100)).all()
    return {"items": posts_json(db, rows, u), "enabled": bool(setting(db, "defaults.glow.schedulePosts", u)),
            "maxDays": setting(db, "limits.scheduleMaxDays", u)}


class ReschedIn(BaseModel): publishAt: int = Field(ge=0)


@router.patch("/posts/{pid}/schedule")
def reschedule(pid: str, b: ReschedIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = _mine(db, pid, u); from .voice_effects import not_waiting; not_waiting(p)
    p.publish_at = p.at = check_publish_at(db, u, b.publishAt)
    if (f := db.get(M.KV, (FAILED_NS, p.id))): db.delete(f)      # a new time of their own: it no longer "didn't go out"
    audit(db, u.handle, "post.reschedule", p.id); db.commit(); return post_json(db, p, u)


@router.post("/posts/{pid}/publish-now")
def publish_now(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = _mine(db, pid, u); from .voice_effects import not_waiting; not_waiting(p)
    _go_live(db, p); audit(db, u.handle, "post.publish_now", p.id); db.commit(); return post_json(db, p, u)


@router.delete("/posts/{pid}/schedule")
def cancel_scheduled(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Cancel = discard the scheduled post (it was never seen by anyone)."""
    p = _mine(db, pid, u)
    from .voice_effects import waiting
    wait = waiting(p)      # one that waits for its voice effect keeps waiting, also if staff show it again
    from .routes_archive import taken_away; taken_away(db, p)
    if not wait: p.publish_at = None
    audit(db, u.handle, "post.schedule_cancel", p.id); db.commit(); return {"ok": True}


@router.get("/admin/scheduled-posts")
def admin_scheduled(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .user_app import setting
    rows = db.scalars(select(M.Post).where(M.Post.hidden == False, M.Post.publish_at.is_not(None), M.Post.publish_at != ARCHIVED).order_by(M.Post.publish_at).limit(100)).all()  # noqa: E712
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({p.author_id for p in rows}))).all()} if rows else {}
    return {"enabled": bool(setting(db, "defaults.glow.schedulePosts")), "maxDays": setting(db, "limits.scheduleMaxDays"),
            "maxPhotos": setting(db, "limits.maxPhotosPerPost"),
            "items": [{"id": p.id, "author": users[p.author_id].handle if p.author_id in users else p.author_id, "text": (p.text or "")[:120] if p.audience == "public" else "",      # staff see the words of public ones only: "Only me" and Circle stay theirs (a report or case shows them)
                       "audience": p.audience,
                       "publishAt": p.publish_at, "photos": len(p.media or []) or (1 if p.media_url else 0)} for p in rows]}


@router.get("/posts/{pid}")
def get_post(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Post detail (carousel view / notification target). Same IDOR + privacy + scheduling guard as every post action."""
    from .routes_feed import viewable_post
    publish_due(db)
    return post_json(db, viewable_post(db, pid[:40], u), u)

from .config_resolver import BASE as _BASE  # noqa: E402
from .feature_registry import META as _META  # noqa: E402
_BASE["features"].setdefault("creatorCalendar", False); _META["creatorCalendar"] = ("glow", "vibeloop4", "normal", [])   # L988: a month view of my scheduled Drops (app only), OFF
_BASE["features"].setdefault("creatorHubCards", False); _META["creatorHubCards"] = ("glow", "vibeloop8", "normal", [])   # UX gap 24: week, failed posts, brand work due, money on the creator hub (app only; reads routes that check their own rules), OFF

# 26 Dec UX gap 18 (features.postDidntGo, OFF): a post that failed on the server says "Didn't go out", with Try again and Open.
# From what the server already records: a planned post whose going live failed (post_failed above, tried again by itself every RETRY_MS), and a video
# waiting for its voice effect whose render failed (render job, voice_effects.HOLD). Only the author's own; nothing new is stored for it.
_BASE["features"].setdefault("postDidntGo", False); _META["postDidntGo"] = ("glow", "vibeloop8", "normal", [])

def _didnt_on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "postDidntGo"): raise HTTPException(404, "Not available")

def _why(db: Session, p: M.Post) -> dict | None:
    from . import render as R
    from .voice_effects import waiting
    if waiting(p):
        j = db.get(M.KV, (R.NS, p.id)); job = (j.value if j else None) or {}
        return {"why": "effect", "at": job.get("at") or p.at, "error": None} if job.get("status") in ("failed", "skipped") else None
    f = db.get(M.KV, (FAILED_NS, p.id))
    if f and p.publish_at is not None and p.publish_at != ARCHIVED: return {"why": "publish", "at": (f.value or {}).get("at") or p.at, "tries": (f.value or {}).get("n", 1)}
    return None

def _didnt_json(db: Session, p: M.Post, w: dict) -> dict:
    from .serial import post_label
    return {"id": p.id, "label": post_label(p, 80), "kind": p.kind, "mediaUrl": p.media_url, "mediaKind": p.media_kind, **w}

@router.get("/me/posts/didnt-go")
def didnt_go(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _didnt_on(db, u)
    from .voice_effects import HOLD
    failed = select(M.KV.key).where(M.KV.ns == FAILED_NS)
    rows = db.scalars(select(M.Post).where(M.Post.author_id == u.id, M.Post.hidden == False, (M.Post.publish_at == HOLD) | (M.Post.id.in_(failed)))  # noqa: E712
                      .order_by(M.Post.at.desc()).limit(50)).all()
    out = [_didnt_json(db, p, w) for p in rows if (w := _why(db, p))]
    return {"items": out}

@router.post("/me/posts/{pid}/try-again")
def try_again(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _didnt_on(db, u)
    from .v2common import publishing_open
    from .routes_trust import assert_not_restricted
    publishing_open(db); assert_not_restricted(u)
    p = db.get(M.Post, pid[:40], with_for_update={"key_share": True}, populate_existing=True)
    if not p or p.author_id != u.id or p.hidden or not (w := _why(db, p)): raise HTTPException(404, "Nothing to try again")
    if w["why"] == "effect":
        from . import render as R
        from .voice_effects import on as effects_on
        if not effects_on(db, u) or not R.FFMPEG or not R.enqueue(db, p, u): raise HTTPException(409, "The voice effect can't be made right now. Post it without the effect, or delete it")
        audit(db, u.handle, "post.try_again", f"{p.id} effect"); db.commit()
        return {"ok": True, "state": "working", "item": None}
    try:
        with db.begin_nested(): _go_live(db, p); db.flush()
    except HTTPException: raise
    except Exception:
        log.exception("try again of %s failed", p.id); db.rollback()
        raise HTTPException(409, "It still didn't go out. We keep trying by ourselves every few minutes")
    audit(db, u.handle, "post.try_again", f"{p.id} publish"); db.commit()
    return {"ok": True, "state": "live", "item": post_json(db, p, u)}
