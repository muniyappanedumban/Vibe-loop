"""Glow feed ranking (For You / Circle / Trending) with admin-configurable signals.

Never engagement-only: the score blends recency, relationship, your past interactions with the author, engagement
*quality* (comments/saves/shares weigh more than taps, normalised by views), video completion (when watch signals
exist), category match with your interests, and your Feed Dial. Then a re-rank pass enforces diversity (max posts per
author per page, no long runs of one category). Negative feedback ("Not interested") removes posts/authors/topics.
Posts with open reports at or above the safety threshold are held back from ranked feeds.

Config lives in KV ns=ranking key=config, versioned (last 20 kept) so admins can roll back."""
import math
from sqlalchemy import select, func, Integer
from sqlalchemy.orm import Session
from . import models as M

DEFAULTS = {
    "version": 1,
    "weights": {"recency": 1.0, "relationship": 0.8, "interaction": 0.6, "engagement": 0.7, "completion": 0.5, "category": 0.4},
    "halfLifeHours": 18, "windowDays": 14, "candidateLimit": 600,
    "maxPerAuthorPerPage": 2, "maxSameCategoryRun": 3,
    "safetyReportThreshold": 3, "trendingWindowHours": 48, "pageSize": 20,
}
LIMITS = {"halfLifeHours": (1, 720), "windowDays": (1, 90), "candidateLimit": (50, 3000), "maxPerAuthorPerPage": (1, 20),
          "maxSameCategoryRun": (1, 20), "safetyReportThreshold": (1, 100), "trendingWindowHours": (1, 720), "pageSize": (5, 50)}
NI_KINDS = {"post": "ni_post", "author": "ni_author", "topic": "ni_topic"}
# FSI-1: Hush and Glow keep separate ranking configs (and separate search histories, interests, signals). Glow keeps the
# original KV key so existing configs and history carry over; Hush gets its own.
MODULES = ("glow", "hush")
def _key(module: str) -> str:
    if module not in MODULES: raise ValueError("module is glow or hush")
    return "config" if module == "glow" else f"config:{module}"

def get_config(db: Session, module: str = "glow") -> dict:
    row = db.get(M.KV, ("ranking", _key(module)))
    cur = (row.value or {}).get("current") if row else None
    return {**DEFAULTS, **(cur or {}), "weights": {**DEFAULTS["weights"], **((cur or {}).get("weights") or {})}}

def history(db: Session, module: str = "glow") -> list[dict]:
    row = db.get(M.KV, ("ranking", _key(module)))
    return list((row.value or {}).get("history") or []) if row else []

def personalization(u) -> dict:
    """User switches (FSI-1, spec §1 §5): activity-based personalization on by default; using one module's activity in the
    other is off by default and only on with the user's consent."""
    p = ((u.settings or {}).get("personalization") or {})
    return {"activity": bool(p.get("activity", True)), "crossModule": bool(p.get("crossModule", False)), "at": p.get("at")}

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
def completion_rates(db: Session, post_ids: list[str]) -> dict[str, float]:
    """Share of views that watched to the end, per post, from post_views (Pulse Signals, task #38). Empty when that
    module isn't deployed or a post has no watch data yet, so the completion weight simply contributes 0."""
    try:
        from . import models_signals as S
    except ImportError:
        return {}
    if fn := getattr(S, "completion_rates", None): return fn(db, post_ids)
    PV = getattr(S, "PostView", None)
    if PV is None or not post_ids or not hasattr(PV, "completed"): return {}
    rows = db.execute(select(PV.post_id, func.count(), func.sum(func.cast(PV.completed, Integer))).where(PV.post_id.in_(post_ids)).group_by(PV.post_id)).all()
    return {pid: (done or 0) / n for pid, n, done in rows if n}

def user_context(db: Session, u: M.User) -> dict:
    follows = set(db.scalars(select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == "follow")))
    friends = dict(db.execute(select(M.Friend.friend_id, M.Friend.close).where(M.Friend.user_id == u.id)).all())
    since = M.now_ms() - 30 * 86_400_000
    inter_authors = dict(db.execute(select(M.Post.author_id, func.count()).join(M.PostReaction, M.PostReaction.post_id == M.Post.id)
                                    .where(M.PostReaction.user_id == u.id, M.PostReaction.at >= since).group_by(M.Post.author_id)).all())
    for a, n in db.execute(select(M.Post.author_id, func.count()).join(M.Comment, M.Comment.post_id == M.Post.id)
                           .where(M.Comment.by == u.id, M.Comment.at >= since).group_by(M.Post.author_id)).all():
        inter_authors[a] = inter_authors.get(a, 0) + 2 * n
    liked_interests = dict(db.execute(select(M.Post.interest, func.count()).join(M.PostReaction, M.PostReaction.post_id == M.Post.id)
                                      .where(M.PostReaction.user_id == u.id).group_by(M.Post.interest)).all())
    chosen = {str(x).lower() for x in ((u.social or {}).get("interests") or [])}
    ni = {k: set() for k in NI_KINDS.values()}
    for kind, target in db.execute(select(M.Edge.kind, M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind.in_(list(NI_KINDS.values())))).all():
        ni[kind].add(target.lower() if kind == "ni_topic" else target)
    dial = (u.social or {}).get("feedDial") or {}
    if not personalization(u)["activity"]:  # activity-based personalization off: only explicit choices count
        inter_authors, liked_interests = {}, {}
    from .content_prefs import active
    prefs = active(db, u, "glow")
    chosen |= prefs["interested"].get("topic", set())                       # "Interested" in a topic counts like a chosen interest
    for a in prefs["interested"].get("author", set()): inter_authors[a] = inter_authors.get(a, 0) + 6
    return {"follows": follows, "friends": friends, "interactions": inter_authors, "likedInterests": liked_interests, "chosen": chosen, "ni": ni, "prefs": prefs,
            "friendsDial": float(dial.get("friends", 0.5)), "hypeDial": float(dial.get("hype", 0.5))}

def engagement_counts(db: Session, ids: list[str]) -> dict[str, dict]:
    ids = ids or [""]
    r = dict(db.execute(select(M.PostReaction.post_id, func.count()).where(M.PostReaction.post_id.in_(ids)).group_by(M.PostReaction.post_id)).all())
    c = dict(db.execute(select(M.Comment.post_id, func.count()).where(M.Comment.post_id.in_(ids), M.Comment.held == False).group_by(M.Comment.post_id)).all())  # noqa: E712
    s = dict(db.execute(select(M.Edge.target, func.count()).where(M.Edge.kind == "save", M.Edge.target.in_(ids)).group_by(M.Edge.target)).all())
    rep = dict(db.execute(select(M.Report.target, func.count()).where(M.Report.target.in_(ids), M.Report.status == "open").group_by(M.Report.target)).all())
    return {i: {"reactions": r.get(i, 0), "comments": c.get(i, 0), "saves": s.get(i, 0), "reports": rep.get(i, 0)} for i in ids}

def features(p: M.Post, ctx: dict, eng: dict, comp: dict, now: int, cfg: dict) -> dict:
    age_h = max(0.0, (now - p.at) / 3_600_000)
    rel = 0.0
    if p.author_id in ctx["friends"]: rel = 1.5 if ctx["friends"][p.author_id] else 1.0
    elif p.author_id in ctx["follows"]: rel = 1.0
    e = eng.get(p.id, {})
    quality = e.get("reactions", 0) + 3 * e.get("comments", 0) + 4 * e.get("saves", 0) + 4 * (p.shares or 0)
    eng_score = min(1.0, math.log1p(quality) / math.log1p(max(10, (p.views or 0) / 4 + 10)))
    cat = 1.0 if (p.interest or "").lower() in ctx["chosen"] else min(1.0, ctx["likedInterests"].get(p.interest, 0) / 5)
    return {"recency": 0.5 ** (age_h / cfg["halfLifeHours"]), "relationship": rel, "interaction": min(1.0, ctx["interactions"].get(p.author_id, 0) / 6),
            "engagement": eng_score, "completion": comp.get(p.id, 0.0), "category": cat}

def score(f: dict, cfg: dict, ctx: dict) -> float:
    w = dict(cfg["weights"])
    w["relationship"] *= 2 * ctx["friendsDial"]          # Feed Dial: 0 = pure discovery, 1 = mostly people you know
    w["engagement"] *= 0.5 + ctx["hypeDial"]             # Feed Dial: calm ↔ hype
    return sum(w[k] * f[k] for k in w)

def diversify(ranked: list[M.Post], cfg: dict) -> list[M.Post]:
    """Greedy re-rank: at most N posts per author per page, no run longer than K of one category."""
    size = int(cfg["pageSize"]); out: list[M.Post] = []; rest = list(ranked)
    while rest:
        page_start = len(out) - len(out) % size
        page = out[page_start:]
        per_author: dict[str, int] = {}
        for p in page: per_author[p.author_id] = per_author.get(p.author_id, 0) + 1
        run_cat = page[-1].interest if page else None
        run = 0
        for p in reversed(page):
            if p.interest == run_cat: run += 1
            else: break
        pick = None
        for i, p in enumerate(rest):
            if per_author.get(p.author_id, 0) >= cfg["maxPerAuthorPerPage"]: continue
            if run_cat and p.interest == run_cat and run >= cfg["maxSameCategoryRun"]: continue
            pick = i; break
        if pick is None: pick = 0  # nothing satisfies the caps: keep going rather than drop content
        out.append(rest.pop(pick))
    return out
