"""Feed v2 (ranked, keyset/snapshot paging), Not interested, "Why am I seeing this?", admin ranking config + rollback.

GET /feed/v2?mode=foryou|circle|trending|fresh|mood|interests[&tag=][&cursor=]
  fresh / mood / interests: keyset paging on (at, id) — stable under inserts.
  ranked modes: the first page fixes a snapshot time t0 carried in the cursor, so scores are reproducible across pages
  and no post repeats or disappears while you scroll. The original /feed stays for older app builds."""
import base64, json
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
from .routes_feed import can_see, my_circles, blocked_ids, viewable_post

router = APIRouter()
from . import spark_boost as SB  # noqa: E402  Spark Boost (mounted here; ranking hook below)
router.include_router(SB.router)


def enc(d: dict) -> str: return base64.urlsafe_b64encode(json.dumps(d, separators=(",", ":")).encode()).decode().rstrip("=")
def dec(s: str) -> dict:
    try: return json.loads(base64.urlsafe_b64decode(s + "=" * (-len(s) % 4)))
    except Exception: raise HTTPException(400, "Bad cursor")  # noqa: B904


def _base(db: Session, u: M.User):
    from .routes_schedule import publish_due
    publish_due(db)
    hide = blocked_ids(db, u)
    q = select(M.Post).where(M.Post.hidden == False, M.Post.publish_at.is_(None))  # noqa: E712
    if hide: q = q.where(M.Post.author_id.not_in(hide))
    return q

def _visible(db: Session, u: M.User, posts: list[M.Post], ctx: dict | None = None) -> list[M.Post]:
    from .routes_v6 import hidden_private
    circles, hid = my_circles(db, u), hidden_private(db, u)
    ni = ctx["ni"] if ctx else {k: set() for k in RK.NI_KINDS.values()}
    return [p for p in posts if can_see(db, p, u, circles, hid) and p.id not in ni["ni_post"] and p.author_id not in ni["ni_author"]
            and (p.interest or "").lower() not in ni["ni_topic"] and (p.mood or "").lower() not in ni["ni_topic"]]

def tab_allowed(db: Session, u: M.User, mode: str):
    from .user_app import setting, LEGACY_TABS
    tabs = {LEGACY_TABS.get(t, t).lower() for t in (setting(db, "defaults.glow.feedTabs", u) or [])}
    if tabs and mode not in tabs: raise HTTPException(403, "This feed is turned off")


@router.get("/feed/v2")
def feed_v2(mode: Literal["foryou", "circle", "trending", "fresh", "mood", "interests"] = "foryou", tag: str | None = Query(None, max_length=30),
            cursor: str | None = Query(None, max_length=400), kind: Literal["video", "photo", "text"] | None = None,
            u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """kind narrows the feed before ranking/paging (e.g. Flicks = kind=video): video = motion posts or video uploads,
    photo = photo/carousel posts, text = thoughts."""
    tab_allowed(db, u, mode)
    cfg = RK.get_config(db); size = int(cfg["pageSize"]); ctx = RK.user_context(db, u)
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
        return {"mode": mode, "items": posts_json(db, page, u), "next": nxt, "rankVersion": None}

    t0 = int(c.get("t0") or M.now_ms()); off = int(c.get("off") or 0)
    window = cfg["trendingWindowHours"] * 3_600_000 if mode == "trending" else cfg["windowDays"] * 86_400_000
    q = q.where(M.Post.at > t0 - window, M.Post.at <= t0)
    if mode == "circle":
        q = q.where(M.Post.author_id.in_(ctx["follows"] | set(ctx["friends"]) | {u.id}))
    cands = db.scalars(q.order_by(M.Post.at.desc(), M.Post.id).limit(int(cfg["candidateLimit"]))).all()
    cands = _visible(db, u, cands, ctx)
    ids = [p.id for p in cands]
    eng = RK.engagement_counts(db, ids); comp = RK.completion_rates(db, ids)
    cands = [p for p in cands if p.author_id == u.id or eng[p.id]["reports"] < cfg["safetyReportThreshold"]]
    scored = []
    for p in cands:
        f = RK.features(p, ctx, eng, comp, t0, cfg)
        if mode == "trending": f["relationship"] = f["interaction"] = f["category"] = 0.0
        scored.append((RK.score(f, cfg, ctx), p))
    boosts = {}
    if mode in ("foryou", "trending"): scored, boosts = SB.apply(db, u, scored, ctx)  # capped; never in Circle/Fresh/Mood/Interests
    scored.sort(key=lambda x: (-x[0], -x[1].at, x[1].id))
    ranked = RK.diversify([p for _, p in scored], cfg)
    page = ranked[off:off + size]
    nxt = enc({"t0": t0, "off": off + size}) if off + size < len(ranked) else None
    items = posts_json(db, page, u)
    if boosts:
        used = SB.limit_page(page, boosts, SB.settings(db))
        for it, p in zip(items, page):
            if p.id in used: SB.charge(db, boosts[p.id], u); it.update(SB.label(boosts[p.id]))
        db.commit()
    return {"mode": mode, "items": items, "next": nxt, "rankVersion": cfg["version"]}


# ---------- negative feedback ----------
class NotInterestedIn(BaseModel):
    reason: Literal["post", "author", "topic"] = "post"

@router.post("/posts/{pid}/not-interested")
def not_interested(pid: str, b: NotInterestedIn | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = viewable_post(db, pid, u); reason = (b.reason if b else "post")
    if reason == "author" and p.author_id == u.id: raise HTTPException(400, "That's you")
    target = {"post": p.id, "author": p.author_id, "topic": (p.interest or "").lower()}[reason]
    if not target: raise HTTPException(400, "This post has no topic")
    kind = RK.NI_KINDS[reason]
    if not db.get(M.Edge, (u.id, kind, target)): db.add(M.Edge(user_id=u.id, kind=kind, target=target)); db.commit()
    return {"ok": True, "reason": reason, "target": target}

@router.delete("/me/not-interested/{reason}/{target}")
def undo_not_interested(reason: Literal["post", "author", "topic"], target: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    e = db.get(M.Edge, (u.id, RK.NI_KINDS[reason], target[:40]))
    if not e: raise HTTPException(404, "Not found")
    db.delete(e); db.commit(); return {"ok": True}

@router.get("/me/not-interested")
def list_not_interested(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    inv = {v: k for k, v in RK.NI_KINDS.items()}
    rows = db.scalars(select(M.Edge).where(M.Edge.user_id == u.id, M.Edge.kind.in_(list(inv))).order_by(M.Edge.at.desc()).limit(500))
    return [{"reason": inv[e.kind], "target": e.target, "at": e.at} for e in rows]

@router.get("/posts/{pid}/why")
def why(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Plain-language reasons a post shows in your feed (no internal weights exposed)."""
    p = viewable_post(db, pid, u); cfg = RK.get_config(db); ctx = RK.user_context(db, u)
    f = RK.features(p, ctx, RK.engagement_counts(db, [p.id]), RK.completion_rates(db, [p.id]), M.now_ms(), cfg)
    reasons = []
    if f["relationship"] >= 1.5: reasons.append("You're close friends")
    elif f["relationship"]: reasons.append("You follow this person")
    if f["interaction"] >= 0.3: reasons.append("You often react to or comment on their posts")
    if f["category"] >= 0.6: reasons.append(f"You're into {p.interest}")
    if f["engagement"] >= 0.5: reasons.append("People are having good conversations on it")
    if f["recency"] >= 0.5: reasons.append("It's recent")
    if f["completion"] >= 0.6: reasons.append("Most people watch it to the end")
    return {"postId": p.id, "reasons": reasons or ["It's popular in Glow right now"],
            "controls": ["Not interested in this post", "See less from this person", f"See less about {p.interest}", "Feed Dial"]}


# ---------- admin ----------
CFG = perm("config")

@router.get("/admin/ranking/config")
def get_cfg(a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    return {"current": RK.get_config(db), "defaults": RK.DEFAULTS, "limits": RK.LIMITS}

class CfgIn(BaseModel):
    changes: dict
    note: str = Field(default="", max_length=200)

@router.put("/admin/ranking/config")
def put_cfg(b: CfgIn, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    try: patch = RK.validate(b.changes)
    except ValueError as e: raise HTTPException(400, str(e))  # noqa: B904
    new = RK.save_config(db, patch, a.handle, b.note); audit(db, a.handle, "ranking.config", f"v{new['version']} {json.dumps(patch)[:300]}"); db.commit()
    return new

@router.get("/admin/ranking/history")
def cfg_history(a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    return [{"version": h["config"]["version"], "by": h["by"], "at": h["at"], "note": h.get("note", ""), "config": h["config"]} for h in reversed(RK.history(db))]

@router.post("/admin/ranking/rollback/{version}")
def rollback(version: int, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    if version == 1: target = dict(RK.DEFAULTS)
    else:
        h = next((h for h in RK.history(db) if h["config"]["version"] == version), None)
        if not h: raise HTTPException(404, "Version not found")
        target = h["config"]
    new = RK.save_config(db, {k: v for k, v in target.items() if k != "version"}, a.handle, f"rollback to v{version}")
    audit(db, a.handle, "ranking.rollback", f"to v{version} as v{new['version']}"); db.commit()
    return new
