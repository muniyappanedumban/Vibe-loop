"""FSI-3 · Content preferences: Interested / Not interested (with reasons), hide, mute (with durations, per content type,
keywords) — kept separately for Hush and Glow (spec §2 §3 §5). One table, applied on the server: feed, search, Blinks
tray and Hush Moods/status read `active()` so a choice takes effect on the very next request.

  POST   /me/content-prefs            {module, kind, targetType, target, scope?, reason?, duration?}  → the saved row (id = undo)
  GET    /me/content-prefs?module=&kind=   active rows (expired mutes are gone) + blocked / restricted accounts
  DELETE /me/content-prefs/{id}        undo / unmute / unhide
  DELETE /me/content-prefs?module=&kind=   reset (all Not interested, all mutes, …) for one module

kind         target types
interested   topic, hashtag, author, hood
ni           post, author, topic, hashtag, story, status, hood, profile, ad      (reason: see REASONS)
hide         post, story, status, reel, profile, hashtag, topic
mute         author (scope all | posts | stories | status | notifications), keyword, hashtag, topic
Durations: 24h, 7d, 15d, 30d, forever (default forever). Block, unblock, restrict and unfollow stay where they are
(POST /block, /restrict, /follow …); this page lists them so everything is managed in one place.

Older endpoints keep working: POST /posts/{id}/not-interested writes here too, and the ni_* edges it used to write are
still honoured by ranking."""
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, select, or_, UniqueConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column, Session
from typing import Literal
from .db import Base, get_db
from . import models as M
from .security import current_user

router = APIRouter()
H = 3_600_000
DURATIONS = {"24h": 24 * H, "7d": 7 * 24 * H, "15d": 15 * 24 * H, "30d": 30 * 24 * H, "forever": None}
REASONS = ("not_relevant", "fewer_like_this", "topic", "creator", "repetitive", "inappropriate", "seen", "language", "other")
TYPES = {"interested": ("topic", "hashtag", "author", "hood"),
         "ni": ("post", "author", "topic", "hashtag", "story", "status", "hood", "profile", "ad"),
         "hide": ("post", "story", "status", "reel", "profile", "hashtag", "topic"),
         "mute": ("author", "keyword", "hashtag", "topic")}
SCOPES = ("all", "posts", "stories", "status", "notifications")
MAX_ROWS = 2000  # per person and module


class ContentPref(Base):
    __tablename__ = "content_prefs"
    __table_args__ = (UniqueConstraint("user_id", "module", "kind", "target_type", "target", "scope", name="uq_content_pref"),
                      Index("ix_content_prefs_user_module", "user_id", "module"))
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(40)); module: Mapped[str] = mapped_column(String(5))
    kind: Mapped[str] = mapped_column(String(10)); target_type: Mapped[str] = mapped_column(String(10))
    target: Mapped[str] = mapped_column(String(80)); scope: Mapped[str] = mapped_column(String(14), default="all")
    reason: Mapped[str] = mapped_column(String(16), default="")
    until: Mapped[int | None] = mapped_column(BigInteger, nullable=True); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


def norm_target(tt: str, t: str) -> str:
    t = (t or "").strip()
    if tt in ("topic", "keyword"): return " ".join(t.lower().split())[:80]
    if tt == "hashtag": return t.lower().lstrip("#")[:80]
    return t[:80]

def active(db: Session, u: M.User, module: str = "glow") -> dict:
    """Everything this person has chosen, still in force, as sets ready for filtering. Cached on the session per request."""
    key = f"cprefs:{u.id}:{module}"
    if key in db.info: return db.info[key]
    now = M.now_ms(); out: dict = {"interested": {}, "ni": {}, "hide": {}, "mute": {}, "muteScopes": {}}
    for r in db.scalars(select(ContentPref).where(ContentPref.user_id == u.id, ContentPref.module == module,
                                                  or_(ContentPref.until.is_(None), ContentPref.until > now))):
        out[r.kind].setdefault(r.target_type, set()).add(r.target)
        if r.kind == "mute" and r.target_type == "author": out["muteScopes"].setdefault(r.target, set()).add(r.scope)
    db.info[key] = out
    return out

def muted_author(prefs: dict, author_id: str, scope: str) -> bool:
    s = prefs["muteScopes"].get(author_id)
    return bool(s) and ("all" in s or scope in s)

def post_blocked(prefs: dict, p: M.Post) -> bool:
    """Should this post stay out of feeds and search for this person (their own choices; blocks are handled elsewhere)?"""
    g = lambda kind, tt: prefs[kind].get(tt, set())  # noqa: E731
    if p.id in g("ni", "post") or p.id in g("hide", "post") or (p.kind == "motion" and p.id in g("hide", "reel")): return True
    if p.author_id in g("ni", "author") or muted_author(prefs, p.author_id, "posts"): return True
    topics = {(p.interest or "").lower(), (p.mood or "").lower()} - {""}
    if topics & (g("ni", "topic") | g("hide", "topic") | g("mute", "topic")): return True
    tags = {str(t).lower().lstrip("#") for t in (p.tags or [])}
    if tags & (g("ni", "hashtag") | g("hide", "hashtag") | g("mute", "hashtag")): return True
    words = g("mute", "keyword")
    if words:
        from .layers import post_words
        text = " ".join(f"{p.text or ''} {post_words(p.canvas)}".lower().split())   # also what is written on the photo
        if any(w in text for w in words): return True
    return False


class PrefIn(BaseModel):
    module: Literal["glow", "hush"] = "glow"
    kind: Literal["interested", "ni", "hide", "mute"]
    targetType: str = Field(max_length=10); target: str = Field(min_length=1, max_length=80)
    scope: Literal["all", "posts", "stories", "status", "notifications"] = "all"
    reason: str | None = Field(default=None, max_length=16)
    duration: Literal["24h", "7d", "15d", "30d", "forever"] = "forever"

def save(db: Session, u: M.User, b: PrefIn) -> ContentPref:
    if b.targetType not in TYPES[b.kind]: raise HTTPException(400, f"{b.kind} works on: {', '.join(TYPES[b.kind])}")
    if b.reason and (b.kind != "ni" or b.reason not in REASONS): raise HTTPException(400, f"reason (Not interested only): {', '.join(REASONS)}")
    if b.scope != "all" and not (b.kind == "mute" and b.targetType == "author"): raise HTTPException(400, "Only muting an account can be limited to posts, stories, status or notifications")
    if b.duration != "forever" and b.kind != "mute": raise HTTPException(400, "Only mutes can be time-limited")
    t = norm_target(b.targetType, b.target)
    if not t: raise HTTPException(400, "Empty target")
    if b.targetType in ("author", "profile") and t == u.id: raise HTTPException(400, "That's you")
    if b.targetType == "keyword" and len(t) < 2: raise HTTPException(400, "A muted word needs at least 2 characters")
    n = db.query(ContentPref).filter(ContentPref.user_id == u.id, ContentPref.module == b.module).count()
    row = db.scalar(select(ContentPref).where(ContentPref.user_id == u.id, ContentPref.module == b.module, ContentPref.kind == b.kind,
                                              ContentPref.target_type == b.targetType, ContentPref.target == t, ContentPref.scope == b.scope))
    if not row:
        if n >= MAX_ROWS: raise HTTPException(400, "You've reached the limit — remove some old preferences first")
        row = ContentPref(user_id=u.id, module=b.module, kind=b.kind, target_type=b.targetType, target=t, scope=b.scope); db.add(row)
    # opposite choices cancel each other: Interested in a topic removes Not interested in it, and the other way round
    opp = {"interested": "ni", "ni": "interested"}.get(b.kind)
    if opp: db.query(ContentPref).filter(ContentPref.user_id == u.id, ContentPref.module == b.module, ContentPref.kind == opp,
                                         ContentPref.target_type == b.targetType, ContentPref.target == t).delete(synchronize_session=False)
    row.reason = b.reason or ""; row.at = M.now_ms()
    d = DURATIONS[b.duration]; row.until = (M.now_ms() + d) if d else None
    db.flush(); db.info.pop(f"cprefs:{u.id}:{b.module}", None)
    return row

def pj(r: ContentPref) -> dict:
    return {"id": r.id, "module": r.module, "kind": r.kind, "targetType": r.target_type, "target": r.target, "scope": r.scope,
            "reason": r.reason or None, "until": r.until, "at": r.at}

@router.post("/me/content-prefs")
def add(b: PrefIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .ratelimit import enforce_write, client_ip
    enforce_write("pref", u.id, client_ip(req))
    r = save(db, u, b); db.commit(); return pj(r)

@router.get("/me/content-prefs")
def list_prefs(module: Literal["glow", "hush"] = "glow", kind: Literal["interested", "ni", "hide", "mute"] | None = None,
               u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    now = M.now_ms()
    q = select(ContentPref).where(ContentPref.user_id == u.id, ContentPref.module == module, or_(ContentPref.until.is_(None), ContentPref.until > now))
    if kind: q = q.where(ContentPref.kind == kind)
    rows = [pj(r) for r in db.scalars(q.order_by(ContentPref.at.desc()).limit(MAX_ROWS))]
    # accounts shown by id → name, so the page can say who
    ids = {r["target"] for r in rows if r["targetType"] in ("author", "profile")}
    edges = db.execute(select(M.Edge.kind, M.Edge.target, M.Edge.at).where(M.Edge.user_id == u.id, M.Edge.kind.in_(("block", "restrict")))).all()
    ids |= {t for _, t, _ in edges}
    names = {x.id: {"id": x.id, "handle": x.handle, "name": x.name} for x in db.scalars(select(M.User).where(M.User.id.in_(ids or {""})))}
    for r in rows:
        if r["targetType"] in ("author", "profile"): r["user"] = names.get(r["target"])
    return {"module": module, "items": rows,
            "blocked": [{"user": names.get(t), "at": at} for k, t, at in edges if k == "block" and t in names],
            "restricted": [{"user": names.get(t), "at": at} for k, t, at in edges if k == "restrict" and t in names],
            "reasons": list(REASONS), "durations": list(DURATIONS), "types": {k: list(v) for k, v in TYPES.items()}}

@router.delete("/me/content-prefs/{pid}")
def undo(pid: int, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(ContentPref, pid)
    if not r or r.user_id != u.id: raise HTTPException(404, "Not found")
    db.delete(r); db.commit(); return {"ok": True}

@router.delete("/me/content-prefs")
def reset(module: Literal["glow", "hush"] = Query(...), kind: Literal["interested", "ni", "hide", "mute"] | None = None,
          u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    q = db.query(ContentPref).filter(ContentPref.user_id == u.id, ContentPref.module == module)
    if kind: q = q.filter(ContentPref.kind == kind)
    n = q.delete(synchronize_session=False)
    if module == "glow" and kind in (None, "ni"):  # older Not interested rows (edges) go too
        from . import ranking as RK
        n += db.query(M.Edge).filter(M.Edge.user_id == u.id, M.Edge.kind.in_(list(RK.NI_KINDS.values()))).delete(synchronize_session=False)
    db.commit(); return {"deleted": n}
