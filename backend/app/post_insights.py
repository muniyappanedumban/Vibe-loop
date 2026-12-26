"""R53 time-based reach + R53/R54 creator growth and audience quality (spec: VIBELOOP-DOCUMENTATION/22-ALGORITHM-AND-GROWTH-R53-R54).

Privacy (vibeloop5 review): every count of people is COARSE — under 5 is "fewer than 5", otherwise rounded down to a multiple of 5 — so
no two numbers (two windows, a total minus the listed states, 7 vs 28 days, a score) can be subtracted to find one person. Nobody's
moderation state is reflected: audience quality is a band, never a count under 5, and suspensions aren't part of it.
Counted people: never the author, never someone blocked either way, leaving or erased; an ad event without a person isn't one.
Cost: everything is counted in SQL (fixed number of queries), cached per post / per person (10 min; audience once a day).
Switches (OFF): features.creatorAnalytics (insights, growth), features.audienceGrowth (quality, review request). No new table."""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import and_, false, func, or_, select, union
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .config_resolver import BASE
from .feature_registry import META
from .security import current_user

router = APIRouter()
BASE["features"].setdefault("creatorAnalytics", False)
BASE["features"].setdefault("comparePosts", False)      # two of your own posts side by side (owner 16 Dec): the app puts two /insights answers next to each other, nothing new is counted
BASE["features"].setdefault("audienceGrowth", False)
BASE["features"].setdefault("openingResults", False); META["openingResults"] = ("glow", "vibeloop1", "normal", ["creatorAnalytics"])      # how the first 3 seconds of one's own post did, with one next step (owner 26 Dec)
WINDOWS = [("15m", 15), ("30m", 30), ("1h", 60), ("3h", 180), ("6h", 360), ("12h", 720), ("24h", 1440), ("48h", 2880), ("7d", 10080), ("30d", 43200)]
K = 5
FEW = "fewer than 5"
DAY = 86_400_000


def k(n: int):
    """Coarse: 0, 'fewer than 5', or the multiple of 5 at or below it."""
    n = int(n or 0)
    return 0 if n == 0 else FEW if n < K else n - n % K


def _need(db: Session, u: M.User, flag: str):
    from .realtime import feature
    on = feature(db, u, "creatorAnalytics") if flag == "creatorAnalytics" else feature(db, u, "audienceGrowth")   # literal names (switch registry)
    if not on: raise HTTPException(403, "Not available right now")


def _limit(req: Request, u: M.User):
    from .ratelimit import enforce_write, client_ip
    enforce_write("insights", u.id, client_ip(req))


def _people_ok(db: Session, author: M.User, col):
    """SQL: a counted person — not the author, not blocked either way, not leaving, not erased, not suspended."""
    from .leaving import LIST
    gone = select(M.User.id).where(or_(M.User.suspended.is_(True), M.User.settings["deletedAt"].as_string().is_not(None)))
    return and_(col.is_not(None), col != author.id, __import__("app.leaving", fromlist=["blocked_sql"]).blocked_sql(col, author.id), col.notin_(gone),
                col.notin_(select(M.KV.key).where(M.KV.ns == LIST)))


def _states(rows, people: int) -> dict:
    """{state: coarse count}: none at all under small_groups.FLOOR different people, else a few accounts of one's own in a state would show where one real viewer lives (vibeloop5)."""
    from . import small_groups as SG
    return {s: k(n) for s, n in rows if s and n >= K} if people >= SG.FLOOR else {}


def _viewers(db: Session, author: M.User, pids, since: int | None = None, until: int | None = None):
    """(organic, paid, few) : subqueries of (viewer, at) for these posts. few: an ad campaign reached fewer people than its advertiser may read (ad_numbers), and they're in neither."""
    from .models_signals import PostView
    from . import models_ads as A
    o = select(PostView.viewer_id.label("v"), PostView.first_at.label("at"), PostView.source.label("src")).where(PostView.post_id.in_(pids), _people_ok(db, author, PostView.viewer_id))
    parts = [select(A.AdEvent.user_id.label("v"), A.AdEvent.at.label("at")).where(A.AdEvent.kind == "impression", A.AdEvent.campaign_id.in_(select(A.Campaign.id).where(A.Campaign.post_id.in_(pids))), _people_ok(db, author, A.AdEvent.user_id))]
    try:
        from .spark_boost import SparkBoost, BoostImpression
        parts.append(select(BoostImpression.viewer_id.label("v"), BoostImpression.at.label("at")).where(
            BoostImpression.boost_id.in_(select(SparkBoost.id).where(SparkBoost.target_kind == "post", SparkBoost.target_id.in_(pids))), _people_ok(db, author, BoostImpression.viewer_id)))
    except ImportError: pass
    if since is not None: o = o.where(PostView.first_at >= since); parts = [p.where(p.selected_columns.at >= since) for p in parts]
    if until is not None: o = o.where(PostView.first_at <= until); parts = [p.where(p.selected_columns.at <= until) for p in parts]
    from . import ad_numbers as NUM
    few = NUM.on(db) and 0 < _count(db, parts[0].subquery()) < NUM.SG.FLOOR
    if few: parts[0] = parts[0].where(false())      # left out everywhere: a total that held them, minus the organic ones, would be them
    return o.subquery(), union(*parts).subquery(), few

def _paid(n: int, few: bool):
    from .ad_numbers import FEW as HIDDEN
    return HIDDEN if few else k(n)


def _count(db: Session, sq, where=None) -> int:
    q = select(func.count(func.distinct(sq.c.v)))
    return db.scalar(q.where(where) if where is not None else q) or 0


@router.get("/posts/{pid}/insights")
def insights(pid: str, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "creatorAnalytics"); _limit(req, u)
    p = db.get(M.Post, pid[:40])
    from .creator_team import may          # L1557: the creator, or someone on their team whose role reads insights
    if not p or p.hidden or not may(db, p.author_id, u, "insights.read"): raise HTTPException(404, "Post not found")
    a = u if p.author_id == u.id else db.get(M.User, p.author_id)
    if not a: raise HTTPException(404, "Post not found")
    from .cache import cache
    from .realtime import feature
    got = cache.get_or_set(f"insights:{p.id}", 600, lambda: _insights(db, a, p))    # always the creator's own view, whoever reads it
    return {**got, "opening": cache.get_or_set(f"opening:{p.id}", 600, lambda: _opening(db, a, p))} if feature(db, a, "openingResults") else got


ENOUGH = 50      # a share is said from this many people on, in steps of 5

def _five(n: int, of: int) -> int: return int(round(100 * n / of / 5)) * 5

def _watched(db: Session, u: M.User, pids) -> dict[str, tuple[int, int, int]]:
    """{post: (people, stayed past 3 seconds, saw the end)}; each person once, however many days they came back."""
    from .models_signals import PostView as V
    from .ranking import STAY_MS
    per = select(V.post_id.label("p"), V.viewer_id.label("v"), func.max(V.watch_ms).label("ms"), func.bool_or(V.completed).label("end")).where(V.post_id.in_(pids), _people_ok(db, u, V.viewer_id)).group_by(V.post_id, V.viewer_id).subquery()
    return {p: (n, s, e) for p, n, s, e in db.execute(select(per.c.p, func.count(), func.count().filter(or_(per.c.ms >= STAY_MS, per.c.end)), func.count().filter(per.c.end)).group_by(per.c.p)).all()}

def _opening(db: Session, u: M.User, p: M.Post) -> dict:
    """How the start of this post did, against the creator's own last posts of the same kind, and ONE thing to try next. `next` is a word the app turns into a sentence:
    first_picture  most leave in the first 3 seconds          after_start  they stay at first and leave before the end
    words          who sees it stays, but few people see it   ask          many watch, few do anything                          good  none of these"""
    from .ranking import is_video
    video = is_video(p); own = [x for x in db.scalars(select(M.Post).where(M.Post.author_id == u.id, M.Post.id != p.id, M.Post.hidden.is_(False), M.Post.publish_at.is_(None)).order_by(M.Post.at.desc()).limit(40)) if is_video(x) == video and bool(x.media_url) == bool(p.media_url)][:10]
    got = _watched(db, u, [p.id, *[x.id for x in own]]); n, stay, end = got.pop(p.id, (0, 0, 0))
    if n < ENOUGH: return {"people": k(n), "need": ENOUGH}
    out = {"people": k(n), "stayed": _five(stay, n), **({"finished": _five(end, n)} if video else {})}
    rest = sum(x[0] for x in got.values())
    if rest >= ENOUGH: out["usual"] = {"stayed": _five(sum(x[1] for x in got.values()), rest), **({"finished": _five(sum(x[2] for x in got.values()), rest)} if video else {})}
    each = sorted(x[0] for x in got.values()); usual_people = each[len(each) // 2] if len(each) >= 3 else None
    did = (db.scalar(select(func.count(func.distinct(M.PostReaction.user_id))).where(M.PostReaction.post_id == p.id, _people_ok(db, u, M.PostReaction.user_id))) or 0) + (db.scalar(select(func.count(func.distinct(M.Comment.by))).where(M.Comment.post_id == p.id, M.Comment.held == False, _people_ok(db, u, M.Comment.by))) or 0)  # noqa: E712
    out["next"] = ("first_picture" if out["stayed"] < 50 or ("usual" in out and out["stayed"] <= out["usual"]["stayed"] - 15) else "after_start" if video and out["finished"] < 25
                   else "words" if usual_people and n * 2 < usual_people else "ask" if did * 50 < n else "good")
    return out


def _quality(people: int, eng: int, saves: int, fav: int) -> str | None:
    """L1673: quality of engagement for one post, as a band. Deep actions (comments and reactions, saves, follows after a view)
    per person reached; no band under 50 people, so a small audience is never ranked."""
    if people < 50: return None
    r = (eng + 2 * saves + 3 * fav) / people
    return "high" if r >= 0.25 else "medium" if r >= 0.08 else "low"


def _insights(db: Session, u: M.User, p: M.Post) -> dict:
    from .models_signals import PostView
    t0 = p.publish_at or p.at; now = M.now_ms(); out = []; prev = None
    for label, mins in WINDOWS:
        end = t0 + mins * 60_000
        if now < end: out.append({"label": label, "reached": False}); continue
        o, pd, few = _viewers(db, u, [p.id], until=end)
        both = union(select(o.c.v), select(pd.c.v)).subquery()
        tot = _count(db, both)
        if prev is not None and 0 < tot - prev < K:      # differencing guard: a window that adds fewer than 5 people repeats the previous one
            out.append({**out[-1], "label": label, "sameAsEarlier": True}); continue
        prev = tot
        eng = (db.scalar(select(func.count()).select_from(M.PostReaction).where(M.PostReaction.post_id == p.id, M.PostReaction.at.between(t0, end), _people_ok(db, u, M.PostReaction.user_id))) or 0) + \
              (db.scalar(select(func.count()).select_from(M.Comment).where(M.Comment.post_id == p.id, M.Comment.held == False, M.Comment.at.between(t0, end), _people_ok(db, u, M.Comment.by))) or 0)  # noqa: E712
        saves = db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.kind == "save", M.Edge.target == p.id, M.Edge.at.between(t0, end), _people_ok(db, u, M.Edge.user_id))) or 0
        seen = union(select(o.c.v, o.c.at), select(pd.c.v, pd.c.at)).subquery()       # first sight, organic or paid
        firsts = select(seen.c.v, func.min(seen.c.at).label("f")).group_by(seen.c.v).subquery()
        fav = db.scalar(select(func.count()).select_from(M.Edge).join(firsts, firsts.c.v == M.Edge.user_id).where(
            M.Edge.kind == "follow", M.Edge.target == u.id, M.Edge.at >= firsts.c.f, M.Edge.at <= firsts.c.f + DAY)) or 0
        src = dict(db.execute(select(o.c.src, func.count(func.distinct(o.c.v))).group_by(o.c.src)).all())
        shown = _states(db.execute(select(M.User.state, func.count()).where(M.User.id.in_(select(both.c.v))).group_by(M.User.state)).all(), tot)
        out.append({"label": label, "reached": True,
                    "organic": {"reach": k(_count(db, o))}, "paid": {"reach": _paid(_count(db, pd), few)},
                    "total": {"reach": k(tot), "engagement": k(eng), "saves": k(saves)},
                    "followsAfterView": k(fav), "sources": {s or "other": k(n) for s, n in src.items()},
                    "states": shown, "quality": _quality(tot, eng, saves, fav)})          # 50+ viewers, states with 5+ of them, each coarse; no "other" remainder (it would be exact)
    return {"postId": p.id, "publishedAt": t0, "windows": out, "asOf": now,      # L1674: when these were counted (kept up to 10 min)
            "method": "Reporting windows after publish, not promised delivery. People counts are coarse (multiples of 5; under 5 = 'fewer than 5'); "
                      "a window that adds fewer than 5 people shows the earlier numbers. Reach counts each person once. Follows within 24 h after a view. Quality (50+ people): reactions and comments, saves x2 and follows x3 per person reached, as low/medium/high. IST clock."}


@router.get("/me/growth")
def growth(req: Request, days: int = 7, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Next to /me/creator/analytics: new followers per IST day, 7-day reach, top Drops, organic vs paid. Unfollows aren't recorded: net = new."""
    _need(db, u, "creatorAnalytics"); _limit(req, u)
    if days not in (7, 28, 90): raise HTTPException(422, "days must be 7, 28 or 90")
    from .cache import cache
    return cache.get_or_set(f"growth:{u.id}:{days}", 600, lambda: _growth(db, u, days))


def _growth(db: Session, u: M.User, days: int) -> dict:
    from .activity import today as _day
    now = M.now_ms(); since = now - days * DAY; mine = select(M.Post.id).where(M.Post.author_id == u.id)
    per: dict[str, int] = {}
    for at in db.scalars(select(M.Edge.at).where(M.Edge.kind == "follow", M.Edge.target == u.id, M.Edge.at >= since, _people_ok(db, u, M.Edge.user_id)).limit(50_000)):
        per[_day(at)] = per.get(_day(at), 0) + 1
    o7, p7, _ = _viewers(db, u, mine, since=now - 7 * DAY)
    o, pd, few = _viewers(db, u, mine, since=since)
    both = union(select(o.c.v), select(pd.c.v)).subquery(); only_paid = select(pd.c.v).except_(select(o.c.v)).subquery()
    top = [pid for pid, _ in db.execute(select(M.PostReaction.post_id, func.count()).where(M.PostReaction.post_id.in_(mine), M.PostReaction.at >= since)
                                        .group_by(M.PostReaction.post_id).order_by(func.count().desc()).limit(5)).all()]
    return {"asOf": M.now_ms(), "days": days, "followers": [{"day": d, "net": k(n)} for d, n in sorted(per.items())], "reach7d": k(_count(db, union(select(o7.c.v), select(p7.c.v)).subquery())),
            "topPosts": top, "organicVsPaid": {"organic": k(_count(db, o)), "paid": _paid(_count(db, only_paid), few), "total": k(_count(db, both))},
            "method": "New followers per India day (unfollows aren't recorded, so 'net' = new). Coarse counts (multiples of 5; under 5 = 'fewer than 5'). "
                      "Paid = people reached only by boosts or sponsored posts."}


@router.get("/me/audience/places")
def places(req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Audience map (ONE LIST 1056): the states of the people who saw this person's Drops without an ad in 28 days. One fixed window, counted once a day, so two answers can't be subtracted."""
    _need(db, u, "creatorAnalytics"); _limit(req, u)
    from .cache import cache
    return cache.get_or_set(f"places:{u.id}", 86_400, lambda: _places(db, u))


def _places(db: Session, u: M.User) -> dict:
    o, _, _ = _viewers(db, u, select(M.Post.id).where(M.Post.author_id == u.id), since=M.now_ms() - 28 * DAY)
    st = db.execute(select(M.User.state, func.count()).where(M.User.id.in_(select(o.c.v))).group_by(M.User.state)).all()
    return {"days": 28, "states": sorted(({"state": s, "people": n} for s, n in _states(st, _count(db, o)).items()), key=lambda x: (-x["people"], x["state"]))}


def _signal(db: Session, u: M.User) -> dict:
    """Followers that look unusual: new (< 7 days), no Drop, no photo, and following 500+. Never suspension (that's moderation data).
    Counted in SQL over the newest 20 000 followers; cached once a day."""
    week = M.now_ms() - 7 * DAY
    f = select(M.Edge.user_id.label("id")).where(M.Edge.kind == "follow", M.Edge.target == u.id).order_by(M.Edge.at.desc()).limit(20_000).subquery()
    many = select(M.Edge.user_id).where(M.Edge.kind == "follow", M.Edge.user_id.in_(select(f.c.id))).group_by(M.Edge.user_id).having(func.count() >= 500)
    n = db.scalar(select(func.count()).select_from(f)) or 0
    sus = db.scalar(select(func.count()).select_from(M.User).where(M.User.id.in_(select(f.c.id)), M.User.created_at >= week, M.User.id.in_(many),
                                                                   M.User.id.notin_(select(M.Post.author_id).where(M.Post.author_id.in_(select(f.c.id)))),
                                                                   M.User.profile["avatar"].as_string().is_(None))) or 0
    return {"n": n, "sus": sus}


@router.get("/me/audience/quality")
def quality(req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "audienceGrowth"); _limit(req, u)
    from .cache import cache
    s = cache.get_or_set(f"audience:{u.id}", 86_400, lambda: _signal(db, u)); r = db.get(M.KV, ("audienceReview", u.id))
    band = "not enough followers yet" if s["n"] < 20 else "most look real" if s["sus"] < K or s["sus"] * 10 < s["n"] else "some look unusual"
    return {"band": band, "unusual": None if s["sus"] < K else k(s["sus"]), "reviewState": (r.value or {}).get("status") if r else "none",
            "method": "A daily signal, as a band. Accounts are never removed automatically; a person from our team reviews when you ask (once in 30 days)."}


@router.post("/me/audience/review-request")
def review_request(req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "audienceGrowth"); _limit(req, u)
    r = db.get(M.KV, ("audienceReview", u.id)); v = (r.value or {}) if r else {}
    if v.get("status") == "requested": return {"reviewState": "requested"}
    if v.get("at") and M.now_ms() - v["at"] < 30 * DAY: raise HTTPException(429, "You can ask for a review once in 30 days")
    s = _signal(db, u)
    db.merge(M.KV(ns="audienceReview", key=u.id, value={"status": "requested", "at": M.now_ms(), "unusual": s["sus"], "followers": s["n"]}))
    from .security import audit; audit(db, u.handle, "audience.review_request", ""); db.commit()
    return {"reviewState": "requested"}


# ---------------- R54: fake-follower review requests reach moderation (staff, audited; vibeloop5 builds the screen) ----------------
from .perms import perm   # the name the static guard check (test_staff_access) recognises
MOD = perm("moderation")


@router.get("/admin/audience/reviews")
def review_queue(state: str = "requested", a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    """Creators who asked for a human review of unusual followers. Staff see the counts the creator never sees exactly; nothing is removed
    from here — removing an account goes through the normal moderation actions, one account at a time, with a reason."""
    if state not in ("requested", "done"): raise HTTPException(422, "state: requested | done")
    rows = db.scalars(select(M.KV).where(M.KV.ns == "audienceReview", M.KV.value["status"].as_string() == state).limit(500)).all()   # filtered first, then limited
    out = [{"userId": r.key, **{k: (r.value or {}).get(k) for k in ("status", "at", "unusual", "followers", "outcome", "by", "doneAt")}} for r in rows]
    return sorted(out, key=lambda x: x["at"] or 0)


@router.post("/admin/audience/reviews/{uid}")
def review_done(uid: str, b: dict, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    outcome = b.get("outcome"); note = str(b.get("note") or "").strip()[:300]
    if outcome not in ("looks_fine", "accounts_actioned", "needs_more"): raise HTTPException(422, "outcome: looks_fine | accounts_actioned | needs_more")
    if len(note) < 5: raise HTTPException(422, "Say what you found (at least 5 characters)")
    r = db.get(M.KV, ("audienceReview", uid), with_for_update=True)
    if not r or (r.value or {}).get("status") != "requested": raise HTTPException(404, "No open request")
    r.value = {**r.value, "status": "done", "outcome": outcome, "by": a.handle, "doneAt": M.now_ms()}
    from .security import audit; audit(db, a.handle, "audience.review_done", f"{uid} {outcome}: {note}"[:300])
    from .v2common import chat_notice
    chat_notice(db, uid, "account", "Your follower review is done",
                {"looks_fine": "Your followers look fine.", "accounts_actioned": "We looked into some accounts that follow you.", "needs_more": "We need a little more time."}[outcome],
                "AudienceGrowth", {})
    db.commit(); return {"userId": uid, "status": "done", "outcome": outcome}
