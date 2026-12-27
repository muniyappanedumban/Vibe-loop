"""Feed v2 (ranked, keyset/snapshot paging), Not interested, "Why am I seeing this?", admin ranking config + rollback.

GET /feed/v2?mode=foryou|circle|trending|fresh|mood|interests[&tag=][&cursor=]
  fresh / mood / interests: keyset paging on (at, id) — stable under inserts.
  ranked modes: the first page fixes a snapshot time t0 carried in the cursor, so scores are reproducible across pages
  and no post repeats or disappears while you scroll. The original /feed stays for older app builds."""
import base64, json
from . import plain_json
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, and_, or_
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import ranking as RK
from .security import current_user, audit
from .perms import perm
from .serial import posts_json
from .routes_feed import can_see, my_circles, viewable_post

router = APIRouter()
from . import content_prefs as _CP  # noqa: E402  FSI-3 content preferences
router.include_router(_CP.router)
from . import stories_recs as _SR  # noqa: E402  FSI-7 story tray + suggestions
router.include_router(_SR.router)
from . import fsi_analytics as _FA  # noqa: E402  FSI-9 feed / interest / preference analytics
router.include_router(_FA.router)
from . import regional_trends as _RTR  # noqa: E402  ADMIN-6 regional trends
router.include_router(_RTR.router)
from . import spark_boost as SB  # noqa: E402  Spark Boost (mounted here; ranking hook below)
router.include_router(SB.router)


def enc(d: dict) -> str: return base64.urlsafe_b64encode(json.dumps(d, separators=(",", ":")).encode()).decode().rstrip("=")
def dec(s: str) -> dict:
    try: return json.loads(base64.urlsafe_b64decode(s + "=" * (-len(s) % 4)))
    except Exception: raise HTTPException(400, "Bad cursor")  # noqa: B904


def _base(db: Session, u: M.User):
    from .feed_scale import publish_due_now_and_then
    publish_due_now_and_then(db)      # scale: the worker's schedule loop publishes; a request only now and then
    from .leaving import blocked_sql
    q = select(M.Post).where(M.Post.hidden == False, M.Post.publish_at.is_(None), blocked_sql(M.Post.author_id, u.id))  # noqa: E712
    return q

def _visible(db: Session, u: M.User, posts: list[M.Post], ctx: dict | None = None) -> list[M.Post]:
    from .routes_v6 import hidden_private
    circles, hid = my_circles(db, u), hidden_private(db, u).load(p.author_id for p in posts)
    ni = ctx["ni"] if ctx else {k: set() for k in RK.NI_KINDS.values()}
    from .content_prefs import active, post_blocked
    prefs = ctx["prefs"] if ctx and "prefs" in ctx else active(db, u, "glow")
    return [p for p in posts if can_see(db, p, u, circles, hid) and p.id not in ni["ni_post"] and p.author_id not in ni["ni_author"]
            and (p.interest or "").lower() not in ni["ni_topic"] and (p.mood or "").lower() not in ni["ni_topic"] and not post_blocked(prefs, p)]

def keyset_page(db: Session, u: M.User, q, c: dict, size: int, ctx: dict) -> tuple[list[M.Post], str | None]:
    """Newest first, only what this person may see; stable while posts are added."""
    if c: q = q.where(or_(M.Post.at < c["at"], and_(M.Post.at == c["at"], M.Post.id > c["id"])))
    out: list[M.Post] = []
    while len(out) < size:
        rows = db.scalars(q.order_by(M.Post.at.desc(), M.Post.id).limit(size * 2)).all()
        if not rows: break
        out += _visible(db, u, rows, ctx)
        last = rows[-1]; q = q.where(or_(M.Post.at < last.at, and_(M.Post.at == last.at, M.Post.id > last.id)))
        if len(rows) < size * 2: break
    page = out[:size]
    nxt = enc({"at": page[-1].at, "id": page[-1].id}) if len(out) > size or (page and len(page) == size) else None
    return page, nxt

def tab_allowed(db: Session, u: M.User, mode: str):
    from .user_app import setting, LEGACY_TABS
    tabs = {LEGACY_TABS.get(t, t).lower() for t in (setting(db, "defaults.glow.feedTabs", u) or [])}
    if tabs and mode not in tabs: raise HTTPException(403, "This feed is turned off")


@plain_json.get(router, "/feed/v2")
def feed_v2(mode: Literal["foryou", "circle", "trending", "fresh", "mood", "interests"] = "foryou", tag: str | None = Query(None, max_length=30),
            cursor: str | None = Query(None, max_length=400), kind: Literal["video", "photo", "text"] | None = None, plain: bool = False,
            u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """plain = for a page that hangs up only a few of what it gets (the photo wall): no boosts in it, so none is charged, and nothing counts as shown.
    kind narrows the feed before ranking/paging (e.g. Flicks = kind=video): video = motion posts or video uploads,
    photo = photo/carousel posts, text = thoughts."""
    tab_allowed(db, u, mode)
    if plain:
        from .realtime import feature
        plain = feature(db, u, "photoWall") is True      # only for whoever has the wall: nobody reads the feed without its marks any other way
    cfg = RK.get_config(db); size = int(cfg["pageSize"]); ctx = RK.for_surface(RK.user_context(db, u, cfg), "flicks" if kind == "video" else "feed")      # Videos: its own weights (rankingProfiles)
    c = dec(cursor) if cursor else {}
    q = _base(db, u)
    if kind == "video": q = q.where(or_(M.Post.kind == "motion", M.Post.media_kind == "video"))
    elif kind == "photo": q = q.where(M.Post.kind.in_(("photo", "carousel")), or_(M.Post.media_kind.is_(None), M.Post.media_kind != "video"))
    elif kind == "text": q = q.where(M.Post.kind == "thought")
    if mode in ("fresh", "mood", "interests"):
        if mode != "fresh":
            if not tag: raise HTTPException(400, "Pick a mood or interest")
            from sqlalchemy import func
            q = q.where(func.lower(M.Post.mood if mode == "mood" else M.Post.interest) == tag.lower())
        page, nxt = keyset_page(db, u, q, c, size, ctx)
        items = posts_json(db, page, u)
        if not plain: from .fsi_analytics import count_impressions; count_impressions(db, "glow", len(items), mode); db.commit()
        from .adult_posts import hidden_for; hide = hidden_for(db, u, [i.get("id") for i in items])   # R193 18+ block
        items = [i for i in items if i.get("id") not in hide]
        return {"mode": mode, "items": items, "next": nxt, "rankVersion": None}

    t0 = int(c.get("t0") or M.now_ms()); off = int(c.get("off") or 0)
    window = cfg["trendingWindowHours"] * 3_600_000 if mode == "trending" else cfg["windowDays"] * 86_400_000
    q = q.where(M.Post.at > t0 - window, M.Post.at <= t0)
    if mode == "trending" and tag: from .routes_feed import tagged; q = q.where(tagged(tag))      # Explore's tapped tag
    if mode == "circle":
        q = q.where(M.Post.author_id.in_(ctx["follows"] | set(ctx["friends"]) | {u.id}))
    cands = db.scalars(q.order_by(M.Post.at.desc(), M.Post.id).limit(int(cfg["candidateLimit"]))).all()
    cands = _visible(db, u, cands, ctx)
    ids = [p.id for p in cands]
    eng = RK.engagement_counts(db, ids, cfg, cands); comp = RK.completion_rates(db, ids)
    cands = [p for p in cands if p.author_id == u.id or eng[p.id]["reports"] < cfg["safetyReportThreshold"]]
    RK.attach_states(db, cands, ctx)
    scored = []; feats = {}
    if mode == "foryou":
        from . import ai_feed; cfg = ai_feed.weights(db, u, cfg)       # R71: learned weights for the same signals (features.ai_feed OFF)
    for p in cands:
        f = RK.features(p, ctx, eng, comp, t0, cfg)
        if mode == "trending": f["relationship"] = f["interaction"] = f["category"] = 0.0
        feats[p.id] = f
        scored.append((RK.score(f, cfg, ctx), p))
    if mode in ("foryou", "trending"):
        from . import pulse_score; scored = pulse_score.apply(db, u, scored, eng, comp, t0)      # 41 decisions #36: staged reach by Pulse Score (features.pulseScore, OFF: unchanged)
    if mode == "foryou":
        from . import my_algorithm; scored = my_algorithm.apply(db, u, scored)      # the person's own topics, after the ranking (features.myAlgorithm, OFF: unchanged)
    boosts = {}
    if mode in ("foryou", "trending") and not plain: scored, boosts = SB.apply(db, u, scored, ctx)  # capped; never in Circle/Fresh/Mood/Interests
    scored.sort(key=lambda x: (-x[0], -x[1].at, x[1].id))
    ranked = [p for _, p in scored]
    if mode == "foryou": ranked = RK.with_discovery(ranked, ctx, cfg)  # discovery share first, then the per-author / category caps
    from .handy_live import feed as _mix
    ranked = RK.diversify(ranked, _mix(db, u, cfg), off + 2 * size)      # later pages ask for more and get the same beginning
    ranked = list({p.id: p for p in ranked}.values())  # never the same post twice in one feed (spec §16)
    if mode in ("foryou", "circle"): ranked = RK.own_first(ranked, u.id, t0)
    page = ranked[off:off + size]
    nxt = enc({"t0": t0, "off": off + size}) if off + size < len(ranked) else None
    items = posts_json(db, page, u)
    if mode == "foryou" and not plain:
        from . import ai_feed; ai_feed.log(db, u, page, feats)          # a small sample of what was shown (only while ON)
    if boosts:
        used = SB.limit_page(page, boosts, SB.settings(db))
        for it, p in zip(items, page):
            if p.id not in used: continue
            if not (seen := SB.by_seen(db, u)): SB.charge(db, boosts[p.id], u)
            it.update(SB.label(boosts[p.id], u, SB.kind_of(p), seen))
        db.commit()
    if not plain: from .fsi_analytics import count_impressions; count_impressions(db, "glow", len(items), mode); db.commit()
    from .adult_posts import hidden_for; hide = hidden_for(db, u, [i.get("id") for i in items])   # R193 18+ block
    items = [i for i in items if i.get("id") not in hide]
    return {"mode": mode, "items": items, "next": nxt, "rankVersion": cfg["version"]}


# ---------- negative feedback ----------
class NotInterestedIn(BaseModel):
    reason: Literal["post", "author", "topic"] = "post"
    why: Literal["not_relevant", "fewer_like_this", "topic", "creator", "repetitive", "inappropriate", "seen", "language", "other"] | None = None

@router.post("/posts/{pid}/not-interested")
def not_interested(pid: str, b: NotInterestedIn | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = viewable_post(db, pid, u); reason = (b.reason if b else "post")
    if reason == "author" and p.author_id == u.id: raise HTTPException(400, "That's you")
    target = {"post": p.id, "author": p.author_id, "topic": (p.interest or "").lower()}[reason]
    if not target: raise HTTPException(400, "This post has no topic")
    kind = RK.NI_KINDS[reason]
    if not db.get(M.Edge, (u.id, kind, target)): db.add(M.Edge(user_id=u.id, kind=kind, target=target))
    from .content_prefs import save, PrefIn  # FSI-3: also kept with its reason in Content preferences (undo there or here)
    row = save(db, u, PrefIn(module="glow", kind="ni", targetType=reason, target=target, reason=b.why if b else None))
    db.commit()
    return {"ok": True, "reason": reason, "target": target, "prefId": row.id}

@router.delete("/me/not-interested/{reason}/{target}")
def undo_not_interested(reason: Literal["post", "author", "topic"], target: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .content_prefs import ContentPref, norm_target
    e = db.get(M.Edge, (u.id, RK.NI_KINDS[reason], target[:40]))
    n = db.query(ContentPref).filter(ContentPref.user_id == u.id, ContentPref.module == "glow", ContentPref.kind == "ni", ContentPref.target_type == reason,
                                     ContentPref.target == norm_target(reason, target)).delete(synchronize_session=False)
    if not e and not n: raise HTTPException(404, "Not found")
    if e: db.delete(e)
    db.commit(); return {"ok": True}

@router.get("/me/not-interested")
def list_not_interested(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    inv = {v: k for k, v in RK.NI_KINDS.items()}
    rows = db.scalars(select(M.Edge).where(M.Edge.user_id == u.id, M.Edge.kind.in_(list(inv))).order_by(M.Edge.at.desc()).limit(500))
    return [{"reason": inv[e.kind], "target": e.target, "at": e.at} for e in rows]

OTHERS = ("engagement", "completion", "hook", "satisfaction", "organicReach", "followConversion")

@router.get("/posts/{pid}/why")
def why(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """v7 §8 "Why this post?": plain-language reasons from the same features and weights the ranker uses, strongest
    first, plus how your Feed Dial shaped it and whether it's boosted. Never exposes integrity / abuse / report
    signals, other people's identities, or raw weights."""
    p = viewable_post(db, pid, u); cfg = RK.get_config(db); ctx = RK.user_context(db, u); RK.attach_states(db, [p], ctx)
    f = RK.features(p, ctx, RK.engagement_counts(db, [p.id]), RK.completion_rates(db, [p.id]), M.now_ms(), cfg)
    w = dict(cfg["weights"]); w["relationship"] *= 2 * ctx["friendsDial"]; w["engagement"] *= 0.5 + ctx["hypeDial"]  # same as RK.score
    contrib = {k: w[k] * f.get(k, 0.0) for k in w if k not in RK.DOWN and not (p.audience == "chosen" and k in OTHERS)}      # chosen people: nothing about what others did
    age_h = max(0.0, (M.now_ms() - p.at) / 3_600_000)
    text = {
        "relationship": "You're close friends" if f["relationship"] >= 1.5 else ("You're friends" if p.author_id in ctx["friends"] else "You follow this person"),
        "interaction": "You often react to or comment on their posts",
        "category": f"You picked {p.interest} as an interest" if (p.interest or "").lower() in ctx["chosen"] else f"You often like {p.interest} posts",
        "engagement": "People are having good conversations on it",
        "recency": "It was posted in the last hour" if age_h < 1 else (f"It's fresh — posted {int(age_h)}h ago" if age_h < 24 else "It's still getting attention"),
        "completion": "Most people watch it to the end",
        "search": "It matches something you searched for recently",
        "location": "It's from your state (you turned on location discovery)",
        "language": "It's in a language you chose for your feed",
        "taste": f"You often watch or like posts about “{RK.taste_of(p, ctx.get('taste') or {})[1]}”",
        "hook": "Most people who see it stay to watch", "quality": "It's a well-finished post", "keyword": "It says clearly what it is about",
        "satisfaction": "People said it was worth their time", "organicReach": "People are passing it on", "newCreator": "This creator is new here", "followConversion": "People follow this creator after seeing it",
    }
    if w["hook"] > 0: f["hook"] = RK.stayed_share(db, p.id)      # one post has no others to stand against: here its own share
    floor = {"hook": 0.6, "taste": 0.3, "quality": 0.75, "keyword": 0.7, "satisfaction": 0.6, "organicReach": 0.3, "newCreator": 1, "followConversion": 0.3, "language": 0.5, "location": 0.1, "relationship": 0.01, "interaction": 0.3, "category": 0.3, "engagement": 0.3, "recency": 0.25, "completion": 0.5, "search": 0.5}
    shown = [k for k in sorted(contrib, key=lambda k: -contrib[k]) if k in text and f.get(k, 0) >= floor.get(k, 1) and contrib[k] > 0][:4]
    details = [{"code": k, "text": text[k]} for k in shown]
    fd, hd = ctx["friendsDial"], ctx["hypeDial"]
    dial = {"friends": fd, "hype": hd, "text": ("Your Feed Dial favours people you know" if fd >= 0.7 else "Your Feed Dial favours discovery" if fd <= 0.3 else "Your Feed Dial is balanced")
            + (", with lively posts turned up" if hd >= 0.7 else ", kept calm" if hd <= 0.3 else "")}
    boost = None
    if p.author_id != u.id and p.audience == "public":
        b = SB.live(db, "post", [p.id]).get(p.id)
        if b and SB.delivering(db) and SB.viewer_ok(db, u, b.author_id, ctx):  # not disclosed while boosts aren't being applied (off / kill switch)
            boost = {"boosted": True, "kind": b.kind, "text": "The creator boosted this post (paid)" if b.kind == "paid" else "LoopVib gave this post a boost",
                     "note": f"A boost can raise a post's ranking by at most {SB.settings(db)['maxMultiplier']:g}×. It never shows posts to people who couldn't see them otherwise."}
            details.insert(0, {"code": "boost", "text": boost["text"]})
    from .my_algorithm import why as mine
    if t := mine(db, u, p): details.append({"code": "mine", "text": t})
    if not details: details = [{"code": "popular", "text": "It's popular in Glow right now"}]
    return {"postId": p.id, "reasons": [d["text"] for d in details], "details": details, "feedDial": dial, "boost": boost,
            "controls": ["Not interested in this post", "See less from this person", f"See less about {p.interest}", "Feed Dial", "Turn off boosted posts"]}


# ---------- admin ----------
CFG = perm("config")

@router.get("/admin/ranking/config")
def get_cfg(module: Literal["glow", "hush"] = "glow", a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    return {"module": module, "current": RK.get_config(db, module), "defaults": RK.DEFAULTS, "limits": RK.LIMITS, "presets": RK.PRESETS, "surfaces": RK.RANKED}

class CfgIn(BaseModel):
    changes: dict
    note: str = Field(default="", max_length=200)
    module: Literal["glow", "hush"] = "glow"

@router.put("/admin/ranking/config")
def put_cfg(b: CfgIn, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    try: patch = RK.validate(b.changes)
    except ValueError as e: raise HTTPException(400, str(e))  # noqa: B904
    new = RK.save_config(db, patch, a.handle, b.note, b.module); audit(db, a.handle, "ranking.config", f"{b.module} v{new['version']} {json.dumps(patch)[:300]}"); db.commit()
    return new

@router.get("/admin/ranking/history")
def cfg_history(module: Literal["glow", "hush"] = "glow", a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    return [{"version": h["config"]["version"], "by": h["by"], "at": h["at"], "note": h.get("note", ""), "config": h["config"]} for h in reversed(RK.history(db, module))]

@router.post("/admin/ranking/rollback/{version}")
def rollback(version: int, module: Literal["glow", "hush"] = "glow", a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    if version == 1: target = dict(RK.DEFAULTS)
    else:
        h = next((h for h in RK.history(db, module) if h["config"]["version"] == version), None)
        if not h: raise HTTPException(404, "Version not found")
        target = h["config"]
    new = RK.save_config(db, {k: v for k, v in target.items() if k != "version"}, a.handle, f"rollback to v{version}", module)
    audit(db, a.handle, "ranking.rollback", f"{module} to v{version} as v{new['version']}"); db.commit()
    return new


# ---------- personalization switches (FSI-1) ----------
class PersonalizationIn(BaseModel):
    activity: bool | None = None      # use my activity (views, likes, searches) to personalise
    crossModule: bool | None = None   # let Hush and Glow use each other's activity (off by default; consent)

@router.get("/me/personalization")
def get_personalization(u: M.User = Depends(current_user)):
    return RK.personalization(u)

@router.put("/me/personalization")
def put_personalization(b: PersonalizationIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh_settings; fresh_settings(db, u)
    cur = RK.personalization(u); ch = b.model_dump(exclude_none=True)
    if cur.get("locked") and (b.activity or b.crossModule): raise HTTPException(403, "Personalised ranking is always off for accounts under 18")
    new = {"activity": ch.get("activity", cur["activity"]), "crossModule": ch.get("crossModule", cur["crossModule"]), "at": M.now_ms(), "resetAt": cur.get("resetAt")}
    u.settings = {**(u.settings or {}), "personalization": new}
    from .security import audit as _audit
    _audit(db, u.handle, "personalization.update", str(ch)); db.commit()  # consent record for cross-module use
    return new


@router.delete("/me/recommendation-history")
def reset_recommendations(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Reset recommendation history (spec §11): learned signals before now stop counting. Your explicit choices
    (interests, Not interested, mutes) are kept — reset those on the Content preferences page."""
    from .private_account import fresh_settings; fresh_settings(db, u)
    p = RK.personalization(u); p["resetAt"] = M.now_ms()
    u.settings = {**(u.settings or {}), "personalization": p}
    audit(db, u.handle, "personalization.reset", ""); db.commit(); return {"ok": True, "resetAt": p["resetAt"]}



# ---------------- R53: the person's own location-discovery choice ----------------
class DiscoveryIn(BaseModel):
    useLocation: bool | None = None                           # none: as it was
    state: str | None = Field(default=None, max_length=4)     # a state chosen by hand (India); none = the profile's state
    langs: list[str] | None = Field(default=None, max_length=20)      # the languages they read; none: as it was, empty: all


@router.get("/me/discovery")
def get_discovery(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    from .text_lang import LANGS
    d = (u.settings or {}).get("discovery") or {}
    return {"available": feature(db, u, "locationDiscovery"), "useLocation": d.get("useLocation") is True, "state": d.get("state"), "profileState": u.state or None,      # what is used when none was chosen here; neither: the switch does nothing yet
            "languagesAvailable": feature(db, u, "feedLanguages"), "langs": d.get("langs") or [], "languages": [{"code": k, "name": v} for k, v in LANGS.items()],
            "note": "Only your state is used, never an exact place, and only while this is on. Nobody sees where you are."}


@router.put("/me/discovery")
def put_discovery(b: DiscoveryIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if b.useLocation and not feature(db, u, "locationDiscovery"): raise HTTPException(403, "Location discovery isn't available right now")
    if b.langs and not feature(db, u, "feedLanguages"): raise HTTPException(403, "Choosing languages isn't available right now")
    from .text_lang import LANGS
    if b.langs and set(b.langs) - set(LANGS): raise HTTPException(422, "Pick from the languages shown")
    st = None
    if b.state:
        from .india_types import _state
        try: st = _state(b.state)
        except ValueError: raise HTTPException(422, "Pick an Indian state or union territory")  # noqa: B904
    from .private_account import fresh_settings; fresh_settings(db, u)
    s = dict(u.settings or {}); was = dict(s.get("discovery") or {})
    new = {"useLocation": b.useLocation, **({"state": st} if st else {})} if b.useLocation is not None else {k: was[k] for k in ("useLocation", "state") if k in was}
    langs = was.get("langs") if b.langs is None else sorted(set(b.langs)); s["discovery"] = {**new, **({"langs": langs} if langs else {})}; u.settings = s
    if b.useLocation is not None: audit(db, u.handle, "discovery.location", "on" if b.useLocation else "off")
    db.commit()
    return get_discovery(u, db)
