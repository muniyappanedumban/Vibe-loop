"""Glow feed ranking (For You / Circle / Trending) with admin-configurable signals.

Never engagement-only: the score blends recency, relationship, your past interactions with the author, engagement
*quality* (comments/saves/shares weigh more than taps, normalised by views), video completion (when watch signals
exist), category match with your interests, and your Feed Dial. Then a re-rank pass enforces diversity (max posts per
author per page, no long runs of one category). Negative feedback ("Not interested") removes posts/authors/topics.
Posts with open reports at or above the safety threshold are held back from ranked feeds.

Config lives in KV ns=ranking key=config, versioned (last 20 kept) so admins can roll back."""
import math, os, time
from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session
from . import models as M

from .config_resolver import BASE as _BASE
_BASE["features"].setdefault("feedLanguages", False)   # R71: the languages a person reads, chosen by them (OFF)
_BASE["features"].setdefault("locationDiscovery", False)   # R53: admin switch for location as a ranking signal (OFF)
DEFAULTS = {
    "version": 1,
    "weights": {"recency": 1.0, "relationship": 0.8, "interaction": 0.6, "engagement": 0.7, "completion": 0.5, "category": 0.4,
                "search": 0.3, "skip": 0.6, "language": 0.6, "location": 0.0, "satisfaction": 0.0,
                "keyword": 0.0, "originality": 0.0, "reliability": 0.0,
                "organicReach": 0.0, "newCreator": 0.0, "followConversion": 0.0, "quality": 0.0, "spamBurst": 0.0,
                "hook": 0.0, "taste": 0.0},   # owner 26 Dec: a strong start and the words of what somebody watches and likes; 0 until staff set them, read only when weighted   # owner 21 Dec algorithm directive: 0 until staff set them; read only when weighted   # owner 21 Dec (keyword/SEO ranking): 0 until staff set them; signals read from canvas.signals (vibeloop10)   # L1542: viewers' "worth your time?" answers, 0 until staff set a weight   # R53: location is one signal, weight 0 until the admin sets one (never "nearby first")
    "halfLifeHours": 18, "windowDays": 14, "candidateLimit": 600,
    "maxPerAuthorPerPage": 2, "maxSameCategoryRun": 3,
    "safetyReportThreshold": 3, "trendingWindowHours": 48, "pageSize": 20,
    # FSI-4 (spec §4): activity window for learned signals, how strongly already-seen posts sink, new-user threshold,
    # and the share of each page kept for discovery (people you don't follow) — all admin-tunable, versioned.
    "profiles": {},   # owner 21 Dec: per-surface weight overrides {feed|flicks|search|business|jobs: {weight: 0-5}}, used only with features.rankingProfiles
    "activityDays": 30, "seenPenalty": 0.5, "seenDays": 3, "coldStartViews": 20, "discoveryShare": 0.0,  # off by default: the Feed Dial already balances friends vs discovery; admins can reserve a share
}
LIMITS = {"halfLifeHours": (1, 720), "windowDays": (1, 90), "candidateLimit": (50, 3000), "maxPerAuthorPerPage": (1, 20),
          "maxSameCategoryRun": (1, 20), "safetyReportThreshold": (1, 100), "trendingWindowHours": (1, 720), "pageSize": (5, 50),
          "activityDays": (1, 365), "seenPenalty": (0, 1), "seenDays": (0, 30), "coldStartViews": (0, 500), "discoveryShare": (0, 0.8)}
# One tap for staff (Feed & Search): fills the numbers, nothing is saved until they press Save. The owner's words, 26 Dec: quality, strong starts and keywords first.
PRESETS = {"content": {"hook": 1.0, "completion": 1.0, "taste": 0.8, "quality": 0.6, "keyword": 0.6, "originality": 0.6, "satisfaction": 0.4, "organicReach": 0.4, "newCreator": 0.2,
                       "engagement": 0.6, "category": 0.6, "search": 0.4, "language": 0.6, "recency": 0.8, "relationship": 0.6, "interaction": 0.5,
                       "reliability": 0.4, "skip": 0.8, "spamBurst": 0.6, "followConversion": 0.2}}
ACTIVITY_WINDOWS = {"session": 0, "24h": 1, "3d": 3, "7d": 7, "15d": 15, "30d": 30, "long": 365}  # admin picks activityDays from these
NI_KINDS = {"post": "ni_post", "author": "ni_author", "topic": "ni_topic"}
# FSI-1: Hush and Glow keep separate ranking configs (and separate search histories, interests, signals). Glow keeps the
# original KV key so existing configs and history carry over; Hush gets its own.
MODULES = ("glow", "hush")
SURFACES = ("feed", "flicks", "search", "business", "jobs")      # what a stored config may name
RANKED = ("feed", "flicks")      # where these weights order anything: Home and Videos. Search goes by the words (keywordSignal); a business or a job isn't a post, so staff are not shown numbers that do nothing
def _key(module: str) -> str:
    if module not in MODULES: raise ValueError("module is glow or hush")
    return "config" if module == "glow" else f"config:{module}"

def get_config(db: Session, module: str = "glow") -> dict:
    row = db.get(M.KV, ("ranking", _key(module)))
    cur = (row.value or {}).get("current") if row else None
    return {**DEFAULTS, **(cur or {}), "weights": {**DEFAULTS["weights"], **((cur or {}).get("weights") or {})}}

from .config_resolver import BASE as _BASE
from .feature_registry import META as _META
_BASE["features"].setdefault("rankingProfiles", False); _META["rankingProfiles"] = ("glow", "vibeloop3", "normal", [])

def read_weights(cfg: dict) -> dict:
    """The highest weight each signal has anywhere (the main numbers or a surface's own): above 0 = the signal is read. Asked only of the main ones, a surface's own weight had no signal behind it."""
    w = dict(cfg["weights"])
    for p in (cfg.get("profiles") or {}).values():
        for k, v in (p or {}).items(): w[k] = max(float(w.get(k, 0) or 0), float(v or 0))
    return w

def history(db: Session, module: str = "glow") -> list[dict]:
    row = db.get(M.KV, ("ranking", _key(module)))
    return list((row.value or {}).get("history") or []) if row else []

def personalization(u) -> dict:
    """User switches (FSI-1, spec §1 §5): activity-based personalization on by default; using one module's activity in the
    other is off by default and only on with the user's consent."""
    p = ((u.settings or {}).get("personalization") or {})
    from .adult import is_minor
    if is_minor(u): return {"activity": False, "crossModule": False, "at": p.get("at"), "resetAt": p.get("resetAt"), "locked": True}   # under 18: nothing is ranked by what they watched or liked
    return {"activity": bool(p.get("activity", True)), "crossModule": bool(p.get("crossModule", False)), "at": p.get("at"), "resetAt": p.get("resetAt")}

def validate(patch: dict) -> dict:
    out: dict = {}
    for k, v in patch.items():
        if k == "weights":
            if not isinstance(v, dict): raise ValueError("weights must be an object")
            w = {}
            for wk, wv in v.items():
                if wk not in DEFAULTS["weights"]: raise ValueError(f"Unknown weight: {wk}")
                if not isinstance(wv, (int, float)) or not 0 <= wv <= 5: raise ValueError(f"weights.{wk} must be 0–5")
                w[wk] = float(wv)
            out["weights"] = w
        elif k == "profiles":
            if not isinstance(v, dict) or set(v) - set(SURFACES): raise ValueError(f"profiles: surfaces are {', '.join(SURFACES)}")
            out["profiles"] = {sf: validate({"weights": pw})["weights"] for sf, pw in v.items()}
        elif k in LIMITS:
            lo, hi = LIMITS[k]
            if not isinstance(v, (int, float)) or not lo <= v <= hi: raise ValueError(f"{k} must be {lo}–{hi}")
            out[k] = v
        else: raise ValueError(f"Unknown setting: {k}")
    return out

def save_config(db: Session, new: dict, by: str, note: str = "", module: str = "glow") -> dict:
    row = db.get(M.KV, ("ranking", _key(module)))
    val = dict(row.value or {}) if row else {}
    hist = list(val.get("history") or [])
    prev = get_config(db, module)
    new = {**prev, **new, "weights": {**prev["weights"], **(new.get("weights") or {})}}
    new["version"] = max([prev.get("version", 1)] + [h["config"].get("version", 1) for h in hist]) + 1
    hist.append({"config": new, "by": by, "at": M.now_ms(), "note": note[:200]})
    db.merge(M.KV(ns="ranking", key=_key(module), value={"current": new, "history": hist[-20:]}))
    return new


# ---------------- signals ----------------
STAY_MS, FEW = 3000, 20      # "stayed": 3 seconds or more, or to the end. FEW: with fewer views than this a post stands near the middle
NEWEST = 5000      # of one post at most its newest views are looked at: 5,000 people tell the share as well as a million, and a famous post costs every feed no more than any other
_SHARES: dict[str, tuple] = {}

def view_shares(db: Session, post_ids) -> dict[str, tuple[int, int, int]]:
    """{post: (views, seen to the end, stayed past 3 seconds)} from post_views (Pulse Signals), for the ORDER of a feed only. The same numbers for everybody, so one worker
    keeps them: half a minute for a new post, five minutes from 200 views, half an hour from NEWEST (a share hardly moves then). A post nobody has seen is left out."""
    from sqlalchemy import String, literal, true
    from sqlalchemy.dialects.postgresql import ARRAY
    from .models_signals import PostView as V
    ids = [i for i in post_ids if i]; now = time.monotonic(); got = {i: h for i in ids if (h := _SHARES.get(i)) and h[0] > now} if COUNTS_SEC > 0 else {}
    if ask := [i for i in ids if i not in got]:
        i = func.unnest(literal(ask, ARRAY(String))).table_valued("id", name="i").render_derived()
        v = select(V.completed, V.watch_ms).where(V.post_id == i.c.id).order_by(V.day.desc()).limit(NEWEST).lateral("v")
        q = select(i.c.id, func.count(), func.count().filter(v.c.completed), func.count().filter(or_(v.c.completed, v.c.watch_ms >= STAY_MS))).select_from(i).join(v, true()).group_by(i.c.id)
        new = {p: (now + 30, 0, 0, 0) for p in ask} | {p: (now + (30 if n < 200 else 300 if n < NEWEST else 1800), n, done, stay) for p, n, done, stay in db.execute(q)}; got.update(new)
        if COUNTS_SEC > 0:
            if len(_SHARES) > 20_000: _SHARES.clear()
            _SHARES.update(new)
    return {p: h[1:] for p, h in got.items() if h[1]}

def completion_rates(db: Session, post_ids) -> dict[str, float]:
    """Share of views that watched to the end, per post. A post without watch data is left out, so the completion weight contributes 0."""
    return {p: done / n for p, (n, done, _) in view_shares(db, post_ids).items()}

def strong_start(db: Session, posts) -> dict[str, float]:
    """0-1, 0.5 = like other posts of its kind: how many people stayed past the first 3 seconds (post_views, the app's own reports), against the usual share of videos,
    of pictures or of words among these posts, so a slow picture never beats a video just by being a picture. Three viewers neither push nor sink a new post."""
    got = {i: (n, s) for i, (n, _, s) in view_shares(db, [p.id for p in posts]).items()}
    kind = {p.id: "video" if is_video(p) else "picture" if p.media_url else "words" for p in posts}; tot: dict[str, list] = {}
    for i, (n, s) in got.items(): a = tot.setdefault(kind[i], [0, 0]); a[0] += n; a[1] += s
    usual = {k: (s + FEW / 2) / (n + FEW) for k, (n, s) in tot.items()}
    return {i: round(min(1.0, max(0.0, 0.5 + (s - n * usual[kind[i]]) / (n + FEW))), 4) for i, (n, s) in got.items()}

def stayed_share(db: Session, pid: str) -> float:
    """The share of people who stayed past 3 seconds on one post; 0 with fewer than FEW views, too few to say."""
    from .models_signals import PostView as V
    n, s = db.execute(select(func.count(), func.count().filter(or_(V.watch_ms >= STAY_MS, V.completed.is_(True)))).where(V.post_id == pid)).one()
    return s / n if n >= FEW else 0.0

def is_video(p) -> bool: return p.kind == "motion" or p.media_kind == "video"

def finished(p) -> float:
    """0-1: the care in the post itself, never who posted it: a picture or video (words alone are their own kind), a real caption, up to ten tags, a place, words for people
    who can't hear or see it (captions on a video, a description of a picture), and a chosen cover, a second picture or a poll."""
    m = p.media if isinstance(p.media, list) else []; e = p.edit if isinstance(p.edit, dict) else {}
    if is_video(p): for_all, more = any(isinstance(c, dict) and c.get("text") for c in e.get("captions") or []), e.get("coverAt") is not None or bool(e.get("poster"))
    else: for_all, more = any(isinstance(x, dict) and x.get("alt") for x in m), len(m) > 1 or bool(p.poll)
    return round(0.3 * (bool(p.media_url) or p.kind == "thought") + 0.3 * (len((p.text or "").strip()) >= 20) + 0.1 * (1 <= len(p.tags or []) <= 10) + 0.05 * bool(p.place) + 0.15 * for_all + 0.1 * more, 2)

TASTE_POSTS, TASTE_WORDS, LONG_LOOK_MS = 80, 60, 15_000

def taste_words(db: Session, u: M.User, since: int) -> dict[str, float]:
    """{word: 0-1} from the posts this person watched to the end or for 15 seconds, reacted to or saved lately (the newest TASTE_POSTS of each). A word counts only when two
    different posts have it: one post never becomes an interest, as with searches. Kept nowhere, never read for ads; user_context asks for it only when activity may shape the feed."""
    from collections import Counter
    from .content_keywords import post_words
    from .models_signals import PostView as V
    P, R, E = M.Post, M.PostReaction, M.Edge; cols = (P.id, P.text, P.tags); rows: dict[str, set] = {}
    for q in (select(*cols).join(V, V.post_id == P.id).where(V.viewer_id == u.id, V.last_at >= since, or_(V.completed.is_(True), V.watch_ms >= LONG_LOOK_MS)).order_by(V.last_at.desc()),
              select(*cols).join(R, R.post_id == P.id).where(R.user_id == u.id, R.at >= since).order_by(R.at.desc()),
              select(*cols).join(E, E.target == P.id).where(E.user_id == u.id, E.kind == "save", E.at >= since).order_by(E.at.desc())):
        for i, words, tags in db.execute(q.limit(TASTE_POSTS)): rows.setdefault(i, post_words(words, tags))
    top = [(x, n) for x, n in Counter(x for s in rows.values() for x in s).most_common(TASTE_WORDS) if n >= 2]
    return {x: round(n / top[0][1], 3) for x, n in top}

def taste_of(p, taste: dict[str, float]) -> tuple[float, str | None]:
    """(0-1, the word that counted most) for one post."""
    from .content_keywords import post_words
    hit = {x: taste[x] for x in post_words(p.text, p.tags) if x in taste}
    return (min(1.0, sum(hit.values()) / 1.5), max(hit, key=lambda x: (hit[x], len(x)))) if hit else (0.0, None)

SEEN_MAX, NI_MAX = 5000, 5000   # per feed request: a heavy scroller's whole month is never loaded


def user_context(db: Session, u: M.User, cfg: dict | None = None) -> dict:
    cfg = cfg or get_config(db)
    from .v2common import followed_by, friends_of
    follows, known = set(followed_by(db, u.id)), friends_of(db, u.id)
    friends = dict(db.execute(select(M.Friend.friend_id, M.Friend.close).where(M.Friend.user_id == u.id, M.Friend.friend_id.in_(known))).all())
    now = M.now_ms(); pers = personalization(u)
    since = max(now - int(cfg["activityDays"]) * 86_400_000, int(pers.get("resetAt") or 0))  # "Reset recommendation history" starts afresh
    inter_authors = dict(db.execute(select(M.Post.author_id, func.count()).join(M.PostReaction, M.PostReaction.post_id == M.Post.id)
                                    .where(M.PostReaction.user_id == u.id, M.PostReaction.at >= since).group_by(M.Post.author_id)).all())
    for a, n in db.execute(select(M.Post.author_id, func.count()).join(M.Comment, M.Comment.post_id == M.Post.id)
                           .where(M.Comment.by == u.id, M.Comment.at >= since).group_by(M.Post.author_id)).all():
        inter_authors[a] = inter_authors.get(a, 0) + 2 * n
    liked_interests = dict(db.execute(select(M.Post.interest, func.count()).join(M.PostReaction, M.PostReaction.post_id == M.Post.id)
                                      .where(M.PostReaction.user_id == u.id, M.PostReaction.at >= since).group_by(M.Post.interest)).all())
    # Blinks watched count as interactions with their author (story interactions, spec §4)
    for a, n in db.execute(select(M.Spark.author_id, func.count()).join(M.SparkView, M.SparkView.spark_id == M.Spark.id)
                           .where(M.SparkView.viewer_id == u.id, M.SparkView.at >= since).group_by(M.Spark.author_id)).all():
        inter_authors[a] = inter_authors.get(a, 0) + 0.5 * n
    from .models_signals import PostView
    seen_since = max(now - int(cfg["seenDays"]) * 86_400_000, since)
    seen = set(db.scalars(select(PostView.post_id).where(PostView.viewer_id == u.id, PostView.last_at >= seen_since)
                          .order_by(PostView.last_at.desc()).limit(SEEN_MAX))) if cfg["seenDays"] else set()   # scale: the newest SEEN_MAX only
    # skips: opened but left within 2 s, more than once for that author → that author sinks (one accidental skip doesn't)
    skips = dict(db.execute(select(M.Post.author_id, func.count()).join(PostView, PostView.post_id == M.Post.id)
                            .where(PostView.viewer_id == u.id, PostView.last_at >= since, PostView.watch_ms < 2000, PostView.completed == False)  # noqa: E712
                            .group_by(M.Post.author_id)).all())
    n_views = db.scalar(select(func.count()).select_from(PostView).where(PostView.viewer_id == u.id, PostView.last_at >= since)) or 0
    # searches (Glow history, last 7 days, within the window) — a term must be searched twice to count, so one search
    # never becomes an interest (spec §4: "a single search ≠ permanent interest")
    from .routes_search2 import SearchHistory
    terms = {q for q in db.scalars(select(SearchHistory.q).where(SearchHistory.user_id == u.id, SearchHistory.module == "glow",
                                                                  SearchHistory.at >= max(since, now - 7 * 86_400_000)))}
    chosen = {str(x).lower() for x in ((u.social or {}).get("interests") or [])}
    ni = {k: set() for k in NI_KINDS.values()}
    for kind, target in db.execute(select(M.Edge.kind, M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind.in_(list(NI_KINDS.values()))).order_by(M.Edge.at.desc()).limit(NI_MAX)).all():   # scale: bounded
        ni[kind].add(target.lower() if kind == "ni_topic" else target)
    from .realtime import feature
    dial = ((u.social or {}).get("feedDial") or {}) if feature(db, u, "feedDial") else {}      # switched off: what was saved shapes nothing, as in /feed
    if not pers["activity"]:  # activity-based personalization off: only explicit choices count
        inter_authors, liked_interests, seen, skips, terms, n_views = {}, {}, set(), {}, set(), 0
    from .content_prefs import active
    prefs = active(db, u, "glow")
    chosen |= prefs["interested"].get("topic", set())                       # "Interested" in a topic counts like a chosen interest
    for a in prefs["interested"].get("author", set()): inter_authors[a] = inter_authors.get(a, 0) + 6
    from .realtime import feature as _f
    disc = ((u.settings or {}).get("discovery") or {})
    # R53 location discovery: coarse (a state, never a point), only with the admin switch AND the person's own yes; a place they
    # chose by hand wins over their profile's state. Nothing about anybody's exact place is read.
    state = (disc.get("state") or u.state or "").upper()[:4] if _f(db, u, "locationDiscovery") and disc.get("useLocation") is True else ""
    langs = {x for x in disc.get("langs") or [] if isinstance(x, str)} if _f(db, u, "feedLanguages") else set()
    taste = taste_words(db, u, since) if pers["activity"] and float(read_weights(cfg).get("taste", 0) or 0) > 0 else {}
    return {"taste": taste, "langs": langs, "state": state, "authorStates": {}, "follows": follows, "friends": friends, "interactions": inter_authors, "likedInterests": liked_interests, "chosen": chosen, "ni": ni, "prefs": prefs,
            "seen": seen, "skips": {a: n for a, n in skips.items() if n >= 2}, "searchTerms": terms, "views": n_views,
            "coldStart": n_views < int(cfg["coldStartViews"]),
            "profilesOn": _f(db, u, "rankingProfiles"), "surface": "feed",
            "friendsDial": float(dial.get("friends", 0.5)), "hypeDial": float(dial.get("hype", 0.5))}

COUNTS_SEC = float(os.environ.get("RANK_COUNTS_SEC", "2"))      # 0 = asked each time
_COUNTS: dict[str, tuple] = {}


def _public_counts(db: Session, ids: list[str]) -> tuple[dict, dict, dict]:
    """Reactions, comments and saves of these posts: the same number for everybody, so one worker keeps them COUNTS_SEC seconds, for the ORDER of a
    feed only (the numbers shown under a post are counted each time). Never kept: reports, who may see what, anything about a person."""
    from .db import among
    now = time.monotonic(); got = {i: h for i in ids if (h := _COUNTS.get(i)) and h[0] > now} if COUNTS_SEC > 0 else {}
    if ask := [i for i in ids if i not in got]:
        r = dict(db.execute(select(M.PostReaction.post_id, func.count()).where(among(M.PostReaction.post_id, ask)).group_by(M.PostReaction.post_id)).all())
        c = dict(db.execute(select(M.Comment.post_id, func.count()).where(among(M.Comment.post_id, ask), M.Comment.held == False).group_by(M.Comment.post_id)).all())  # noqa: E712
        s = dict(db.execute(select(M.Edge.target, func.count()).where(M.Edge.kind == "save", among(M.Edge.target, ask)).group_by(M.Edge.target)).all())
        new = {i: (now + COUNTS_SEC, r.get(i, 0), c.get(i, 0), s.get(i, 0)) for i in ask}; got.update(new)
        if COUNTS_SEC > 0:
            if len(_COUNTS) > 20_000: _COUNTS.clear()
            _COUNTS.update(new)
    return tuple({i: h[k] for i, h in got.items() if h[k]} for k in (1, 2, 3))


def engagement_counts(db: Session, ids: list[str], cfg: dict | None = None, posts: list | None = None) -> dict[str, dict]:
    """cfg: the config being ranked with (a simulation passes its own); None = the stored one. posts: the same posts when the caller has them already, so they aren't read twice."""
    from .db import among
    ids = ids or [""]
    r, c, s = _public_counts(db, ids)
    rep = dict(db.execute(select(M.Report.target, func.count()).where(among(M.Report.target, ids), M.Report.status == "open").group_by(M.Report.target)).all())
    sat = {}
    w = read_weights(cfg or get_config(db))
    if float(w.get("satisfaction", 0) or 0) > 0:      # L1542: read only when staff gave it a weight
        from .glow_creator import satisfaction; sat = satisfaction(db, [i for i in ids if i])
    out = {i: {"reactions": r.get(i, 0), "comments": c.get(i, 0), "saves": s.get(i, 0), "reports": rep.get(i, 0), **({"satisfaction": sat[i]} if i in sat else {})} for i in ids}
    if any(float(w.get(k, 0) or 0) > 0 for k in GROWTH):
        for i, v in growth_signals(db, [i for i in ids if i], w, rep, posts).items(): out[i].update(v)
    return out

GROWTH = ("reliability", "organicReach", "newCreator", "followConversion", "quality", "spamBurst", "hook")


def growth_signals(db: Session, ids: list[str], w: dict, rep: dict, posts: list | None = None) -> dict[str, dict]:
    """Owner 21 Dec, each 0-1 and read only when staff weighted it. Public Glow posts only reach here (Hush is never ranked or indexed).
    reliability: 1, lowered by open reports on the post and the author's rights strikes. organicReach: shares per view (people passing it on).
    newCreator: the author joined in the last 30 days or has under 10 posts. followConversion: new followers of the author in the 48 h after
    the post, per 100 views (follows that came after it, not proof that it caused them). quality: finished(). hook: strong_start().
    spamBurst (pushes DOWN): the author posted more than 5 times within an hour of this post."""
    from .db import among
    if not ids: return {}
    P = M.Post; know = {p.id for p in posts or ()}
    if posts is None or not know >= set(ids):
        posts = db.execute(select(P.id, P.author_id, P.at, P.views, P.shares, P.media_url, P.text, P.tags, P.place, P.kind, P.media_kind, P.media, P.edit, P.poll).where(among(P.id, ids))).all()
    authors = {p.author_id for p in posts}; now = M.now_ms(); out: dict[str, dict] = {}
    strikes = {}
    if float(w.get("reliability", 0) or 0) > 0:
        from .rights_uploads import strikes as _st
        strikes = {a: _st(db, a) for a in authors}
    new = {}
    if float(w.get("newCreator", 0) or 0) > 0:
        joined = dict(db.execute(select(M.User.id, M.User.created_at).where(among(M.User.id, list(authors)))).all())
        many = dict(db.execute(select(M.Post.author_id, func.count()).where(among(M.Post.author_id, list(authors))).group_by(M.Post.author_id)).all())
        new = {a: 1.0 if (now - (joined.get(a) or 0) < 30 * 86_400_000 or many.get(a, 0) < 10) else 0.0 for a in authors}
    fol = None
    if float(w.get("followConversion", 0) or 0) > 0 and posts:   # one query: the authors' new follows since the oldest post here
        fol = {}
        for a, t in db.execute(select(M.Edge.target, M.Edge.at).where(M.Edge.kind == "follow", among(M.Edge.target, list(authors)), M.Edge.at >= min(p.at for p in posts)).limit(200_000)).all():
            fol.setdefault(a, []).append(t)
    burst = None
    if float(w.get("spamBurst", 0) or 0) > 0 and posts:   # one query: when each author posted around these posts
        burst = {}
        for a, t in db.execute(select(M.Post.author_id, M.Post.at).where(among(M.Post.author_id, list(authors)), M.Post.at >= min(p.at for p in posts) - 3_600_000).limit(100_000)).all():
            burst.setdefault(a, []).append(t)
    start = strong_start(db, posts) if float(w.get("hook", 0) or 0) > 0 else None
    for p in posts:
        v = {}
        if float(w.get("quality", 0) or 0) > 0: v["quality"] = finished(p)
        if start is not None: v["hook"] = start.get(p.id, 0.5)      # nobody has seen it yet: the middle
        if burst is not None:                     # more than 5 posts by the same person within an hour of this one
            v["spamBurst"] = 1.0 if sum(1 for t in burst.get(p.author_id, ()) if abs(t - p.at) <= 3_600_000) > 5 else 0.0
        if strikes or float(w.get("reliability", 0) or 0) > 0: v["reliability"] = max(0.0, 1.0 - 0.25 * rep.get(p.id, 0) - 0.34 * strikes.get(p.author_id, 0))
        if float(w.get("organicReach", 0) or 0) > 0: v["organicReach"] = min(1.0, 10 * (p.shares or 0) / ((p.views or 0) + 10))
        if new: v["newCreator"] = new.get(p.author_id, 0.0)
        if fol is not None:
            f = sum(1 for t in fol.get(p.author_id, ()) if p.at <= t <= p.at + 172_800_000)
            v["followConversion"] = min(1.0, 100 * f / ((p.views or 0) + 100))
        out[p.id] = v
    return out

def features(p: M.Post, ctx: dict, eng: dict, comp: dict, now: int, cfg: dict) -> dict:
    age_h = max(0.0, (now - p.at) / 3_600_000)
    rel = 0.0
    if p.author_id in ctx["friends"]: rel = 1.5 if ctx["friends"][p.author_id] else 1.0
    elif p.author_id in ctx["follows"]: rel = 1.0
    e = eng.get(p.id, {})
    quality = e.get("reactions", 0) + 3 * e.get("comments", 0) + 4 * e.get("saves", 0) + 4 * (p.shares or 0)
    eng_score = min(1.0, math.log1p(quality) / math.log1p(max(10, (p.views or 0) / 4 + 10)))
    cat = 1.0 if (p.interest or "").lower() in ctx["chosen"] else min(1.0, ctx["likedInterests"].get(p.interest, 0) / 5)
    terms = ctx.get("searchTerms") or set()
    words = {(p.interest or "").lower(), *[str(t).lower().lstrip("#") for t in (p.tags or [])]} - {""}
    search = 1.0 if terms and (words & terms or any(t in (p.text or "").lower() for t in terms if len(t) >= 4)) else 0.0
    skip = min(1.0, ctx.get("skips", {}).get(p.author_id, 0) / 4)
    loc = 0.0
    if ctx.get("state"):
        from .india_states import codes
        loc = 1.0 if (ctx.get("authorStates") or {}).get(p.author_id, "").upper() in codes(ctx["state"]) else 0.0
    lang = 0.0
    if ctx.get("langs"):
        from .text_lang import language
        lang = 1.0 if (language(p.text) or next(iter(ctx["langs"]))) in ctx["langs"] else 0.0      # a post without words is for everybody
    return {"language": lang, "location": loc, "recency": 0.5 ** (age_h / cfg["halfLifeHours"]), "relationship": rel, "interaction": min(1.0, ctx["interactions"].get(p.author_id, 0) / 6),
            "engagement": eng_score, "completion": comp.get(p.id, 0.0), "satisfaction": e.get("satisfaction", 0.0), "category": cat, "search": search, "skip": skip,
            "seen": p.id in ctx.get("seen", set()), "taste": taste_of(p, ctx["taste"])[0] if ctx.get("taste") else 0.0, **signals(p), **{k: e[k] for k in GROWTH if k in e}}


def signals(p) -> dict:
    """keyword / originality, each 0-1, as vibeloop10's per-post scorer leaves them in canvas.signals; missing = 0. reliability is ours (growth_signals)."""
    got = ((p.canvas or {}).get("signals") or {}) if isinstance(p.canvas, dict) else {}
    out = {}
    for k in ("keyword", "originality"):
        try: out[k] = min(1.0, max(0.0, float(got.get(k, 0) or 0)))
        except (TypeError, ValueError): out[k] = 0.0
    return out


def for_surface(ctx: dict, surface: str) -> dict:
    """the same context, ranked with that surface's profile (feed, flicks, search, business, jobs)"""
    return {**ctx, "surface": surface if surface in SURFACES else "feed"}

DOWN = ("skip", "spamBurst")

def score(f: dict, cfg: dict, ctx: dict) -> float:
    w = dict(cfg["weights"])
    if ctx.get("profilesOn"): w.update((cfg.get("profiles") or {}).get(ctx.get("surface") or "feed") or {})
    w["relationship"] *= 2 * ctx["friendsDial"]          # Feed Dial: 0 = pure discovery, 1 = mostly people you know
    w["engagement"] *= 0.5 + ctx["hypeDial"]             # Feed Dial: calm ↔ hype
    if ctx.get("coldStart"):                             # new person (day 1): chosen interests + quality + freshness lead
        w["category"] *= 2; w["interaction"] = 0; w["search"] *= 0.5
    # a weight without its signal counts nothing. DOWN pulls down: people keep skipping this author, or many posts within an hour. (The skip part stood behind a # from 4 to 26 Dec: no effect.)
    total = sum(w[k] * f.get(k, 0.0) * (-1 if k in DOWN else 1) for k in w)
    if f.get("seen"): total *= 1 - float(cfg.get("seenPenalty", 0.5))  # already seen recently: sinks, so the feed moves on
    return total

def with_discovery(ranked: list[M.Post], ctx: dict, cfg: dict) -> list[M.Post]:
    """Keep a share of each page for people you don't follow (new creators, topics), interleaved by rank (spec §4)."""
    share = float(cfg.get("discoveryShare", 0)); size = int(cfg["pageSize"])
    if share <= 0: return ranked
    known = set(ctx["follows"]) | set(ctx["friends"])
    disc = [p for p in ranked if p.author_id not in known]; mine = [p for p in ranked if p.author_id in known]
    out: list[M.Post] = []; every = max(1, round(1 / share))
    while disc or mine:
        if (len(out) % size) % every == every - 1 and disc: out.append(disc.pop(0))
        elif mine: out.append(mine.pop(0))
        else: out.append(disc.pop(0))
    return out

def diversify(ranked: list[M.Post], cfg: dict, upto: int | None = None) -> list[M.Post]:
    """Greedy re-rank: at most N posts per author per page, no run longer than K of one category. upto: the caller shows only the first
    so many; the rest follows as ranked (each pick looks at every post left, so doing all 600 for a page of 20 was half of the request)."""
    size = int(cfg["pageSize"]); out: list[M.Post] = []; rest = [(p, p.author_id, p.interest) for p in ranked]      # read once: the loop asks for them thousands of times
    while rest:
        if upto is not None and len(out) >= upto: return out + [p for p, _, _ in rest]
        page_start = len(out) - len(out) % size
        page = out[page_start:]
        per_author: dict[str, int] = {}
        for p in page: per_author[p.author_id] = per_author.get(p.author_id, 0) + 1
        tail = out if cfg.get("runOverPages") else page      # "Topic mixer" (OFF): the last post of a page and the first of the next are neighbours too
        run_cat = tail[-1].interest if tail else None
        run = 0
        for p in reversed(tail):
            if p.interest == run_cat: run += 1
            else: break
        pick = None
        full, closed = {a for a, n in per_author.items() if n >= cfg["maxPerAuthorPerPage"]}, bool(run_cat) and run >= cfg["maxSameCategoryRun"]
        for i, (_, author, interest) in enumerate(rest):
            if author in full or (closed and interest == run_cat): continue
            pick = i; break
        if pick is None: pick = 0  # nothing satisfies the caps: keep going rather than drop content
        out.append(rest.pop(pick)[0])
    return out



OWN_FIRST_MS = 3_600_000

def own_first(ranked: list[M.Post], uid: str, now: int) -> list[M.Post]:
    """A person who has just posted sees that post at the top of their own Home for an hour. `now` is the feed's own start time, so later pages keep their order."""
    mine = max((p for p in ranked if p.author_id == uid and now - p.at < OWN_FIRST_MS), key=lambda p: p.at, default=None)
    return [mine, *(p for p in ranked if p.id != mine.id)] if mine else ranked

def attach_states(db: Session, posts, ctx: dict) -> None:
    """One query for the candidates' authors' states, only when the person uses location discovery."""
    if not ctx.get("state"): return
    ids = {p.author_id for p in posts}
    ctx["authorStates"] = {i: (st or "") for i, st in db.execute(select(M.User.id, M.User.state).where(M.User.id.in_(ids or {""}))).all()}
