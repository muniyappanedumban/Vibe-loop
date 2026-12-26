"""Creator analytics + privacy dashboard. Read-only aggregates over existing tables — no new tables, no migration.

/me/creator/analytics  your Glow posts over a window: views, reactions, comments, shares, saves, engagement rate,
                       top posts, follower growth, real earnings (verified-paid orders only).
/me/privacy/dashboard  what LoopVib holds about you and who could see it: data counts per category, privacy settings
                       in plain words, active sessions, recent security events, who viewed your recent Blinks.
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user
from .private_account import is_private
from .routes_security import plain_device

router = APIRouter()
DAY = 86_400_000


def _count(db: Session, q) -> int: return db.scalar(q) or 0


@router.get("/me/creator/analytics")
def creator_analytics(days: int = Query(30, ge=1, le=365), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    since = M.now_ms() - days * DAY
    posts = db.scalars(select(M.Post).where(M.Post.author_id == u.id, M.Post.at >= since, M.Post.publish_at.is_(None))).all()
    ids = [p.id for p in posts] or [""]
    reacts = dict(db.execute(select(M.PostReaction.post_id, func.count()).where(M.PostReaction.post_id.in_(ids)).group_by(M.PostReaction.post_id)).all())
    comments = dict(db.execute(select(M.Comment.post_id, func.count()).where(M.Comment.post_id.in_(ids), M.Comment.held == False).group_by(M.Comment.post_id)).all())  # noqa: E712
    saves = dict(db.execute(select(M.Edge.target, func.count()).where(M.Edge.kind == "save", M.Edge.target.in_(ids)).group_by(M.Edge.target)).all())
    # EM-13-105 reach: distinct accounts that viewed (post_views is one row per post, viewer and day); "views" stay as before
    from .models_signals import PostView
    reach = dict(db.execute(select(PostView.post_id, func.count(func.distinct(PostView.viewer_id))).where(PostView.post_id.in_(ids)).group_by(PostView.post_id)).all())
    total_reach = db.scalar(select(func.count(func.distinct(PostView.viewer_id))).where(PostView.post_id.in_(ids))) or 0
    rows = []
    for p in posts:
        eng = reacts.get(p.id, 0) + comments.get(p.id, 0) + (p.shares or 0) + saves.get(p.id, 0)
        rows.append({"id": p.id, "kind": p.kind, "text": __import__("app.serial", fromlist=["post_label"]).post_label(p), "at": p.at, "views": p.views or 0, "reach": reach.get(p.id, 0), "reactions": reacts.get(p.id, 0),
                     "comments": comments.get(p.id, 0), "shares": p.shares or 0, "saves": saves.get(p.id, 0), "engagement": eng,
                     "engagementRate": round(eng / p.views, 4) if p.views else None})
    tot = {k: sum(r[k] for r in rows) for k in ("views", "reactions", "comments", "shares", "saves", "engagement")}
    tot["reach"] = total_reach  # distinct accounts across all your posts in the period (not the sum per post)
    tot["posts"] = len(rows); tot["engagementRate"] = round(tot["engagement"] / tot["views"], 4) if tot["views"] else None
    from .follow_lists import number
    followers = number(db, u.id, "followers", u.id)
    import datetime as dt
    new_f: dict[str, int] = {}
    for at in db.scalars(select(M.Edge.at).where(M.Edge.kind == "follow", M.Edge.target == u.id, M.Edge.at >= since)):
        from .activity import today as _day
        d = _day(at); new_f[d] = new_f.get(d, 0) + 1      # India days, as the rest of the app (DUP-backend-2)
    growth = [{"day": d, "newFollowers": n} for d, n in sorted(new_f.items())]
    paid = db.scalars(select(M.Order).where(M.Order.creator_id == u.id, M.Order.status == "paid", M.Order.paid_at >= since, M.Order.test_mode == False,  # noqa: E712
                                            ~M.Order.note.startswith("demo"))).all()
    earn = {"gross": sum(o.amount for o in paid), "fees": sum(o.fee for o in paid), "orders": len(paid), "currency": "INR"}
    earn["net"] = earn["gross"] - earn["fees"]
    return {"days": days, "totals": tot, "followers": {"total": followers, "new": sum(new_f.values()), "byDay": growth},
            "topPosts": sorted(rows, key=lambda r: (-r["engagement"], -r["views"]))[:5], "earnings": earn,
            "note": "Views are counted when someone opens a post. Earnings count only payments that have been confirmed."}


def _yesno(v) -> str: return "on" if v else "off"

@router.get("/me/privacy/dashboard")
def privacy_dashboard(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = u.profile or {}; now = M.now_ms()
    data = {
        "posts": _count(db, select(func.count()).select_from(M.Post).where(M.Post.author_id == u.id)),
        "comments": _count(db, select(func.count()).select_from(M.Comment).where(M.Comment.by == u.id)),
        "blinks": _count(db, select(func.count()).select_from(M.Spark).where(M.Spark.author_id == u.id)),
        "chatMessages": _count(db, select(func.count()).select_from(M.ChatMsg).where(M.ChatMsg.sender == u.id, M.ChatMsg.kind != "system", M.ChatMsg.deleted.is_(False)))      # Hush
        + _count(db, select(func.count()).select_from(M.Message).where(M.Message.sender == u.id)),      # the small chat of before
        "uploads": _count(db, select(func.count()).select_from(M.MediaFile).where(M.MediaFile.owner_id == u.id)),
        "following": _count(db, select(func.count()).select_from(M.Edge).where(M.Edge.user_id == u.id, M.Edge.kind == "follow")),
        "followers": _count(db, select(func.count()).select_from(M.Edge).where(M.Edge.target == u.id, M.Edge.kind == "follow")),
        "blocked": _count(db, select(func.count()).select_from(M.Edge).where(M.Edge.user_id == u.id, M.Edge.kind == "block")),
        "notifications": _count(db, select(func.count()).select_from(M.Notice).where(M.Notice.user_id == u.id)),
        "payments": _count(db, select(func.count()).select_from(M.Order).where(M.Order.user_id == u.id)),
    }
    settings = [
        {"key": "privateProfile", "label": "Private profile (only approved followers see your posts)", "value": _yesno(is_private(u))},
        {"key": "whoCanMessage", "label": "Who can message you", "value": p.get("who_can_message", "everyone")},
        {"key": "lastSeen", "label": "Show last seen", "value": _yesno(u.last_seen_visible)},
        {"key": "readReceipts", "label": "Read receipts in chat", "value": _yesno(p.get("chat_read_receipts", True))},
        {"key": "twoFactor", "label": "Two-factor sign-in", "value": _yesno(u.totp_secret)},
    ]
    sessions = db.scalars(select(M.AuthSession).where(M.AuthSession.user_id == u.id, M.AuthSession.revoked_at.is_(None)).order_by(M.AuthSession.last_seen.desc()).limit(20)).all()
    events = db.scalars(select(M.SecurityEvent).where(M.SecurityEvent.user_id == u.id).order_by(M.SecurityEvent.at.desc()).limit(10)).all()
    recent = db.scalars(select(M.Spark).where(M.Spark.author_id == u.id, M.Spark.at >= now - 7 * DAY).order_by(M.Spark.at.desc()).limit(20)).all()
    views = dict(db.execute(select(M.SparkView.spark_id, func.count()).where(M.SparkView.spark_id.in_([s.id for s in recent] or [""])).group_by(M.SparkView.spark_id)).all())
    return {
        "data": data, "settings": settings,
        "sessions": [{"id": s.id, "device": plain_device(s.device_name) or "Unknown device", "lastSeen": s.last_seen} for s in sessions],
        "securityEvents": [{"kind": e.kind, "detail": plain_device(e.detail), "at": e.at} for e in events],
        "blinkViews": [{"id": s.id, "text": s.text[:60], "at": s.at, "viewers": views.get(s.id, 0)} for s in recent],
        "actions": {"download": "GET /me/export", "deleteAccount": "POST /me/delete", "sessions": "Settings → Security → Sessions"},
        "notes": ["Private (end-to-end encrypted) chat content is not readable by LoopVib and is not listed here, only counted.",
                  "Who-viewed counts are shown only for your stories, which already tell you who viewed them."],
    }


@router.get("/me/moods/timeline")
def mood_timeline(weeks: int = Query(12, ge=1, le=52), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """L1648 (features.moodTimeline, OFF): how the moods I tag my own Drops with change over time, week by week (India time).
    Only my own Drops; counts only; nothing about anybody else."""
    from datetime import datetime, timedelta, timezone
    from fastapi import HTTPException
    from .realtime import feature
    if not feature(db, u, "moodTimeline"): raise HTTPException(403, "The mood timeline is turned off")
    ist = timedelta(minutes=330); now = datetime.now(timezone.utc) + ist
    monday = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    first = monday - timedelta(weeks=weeks - 1)
    since = int((first - ist).timestamp() * 1000)
    rows = db.execute(select(M.Post.mood, M.Post.at).where(M.Post.author_id == u.id, M.Post.at >= since)).all()
    weeks_out = [{"week": (first + timedelta(weeks=i)).date().isoformat(), "moods": {}} for i in range(weeks)]
    for mood, at in rows:
        i = int(((datetime.fromtimestamp(at / 1000, timezone.utc) + ist) - first).days // 7)
        if 0 <= i < weeks and mood: weeks_out[i]["moods"][mood] = weeks_out[i]["moods"].get(mood, 0) + 1
    totals: dict = {}
    for w in weeks_out:
        for k, n in w["moods"].items(): totals[k] = totals.get(k, 0) + n
    return {"weeks": weeks_out, "totals": totals}
