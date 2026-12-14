"""Your algorithm (owner, 13 Dec): people choose topics they want more or less of, and may switch their own tuning on and off. An ADDITION after the normal ranking:
the ranking's signals, weights and order are not touched. features.myAlgorithm (OFF), the person's own switch, or no topics chosen: every feed is exactly as before.

  GET    /me/algorithm    {on, more, less (topic ids), topics (the catalogue), suggested, watched, maxTopics, levels}
  PUT    /me/algorithm    {on?, more?, less?}        DELETE: the topics are cleared and the switch is on again
  GET/PUT /admin/my-algorithm   {moreBy, lessBy (percent), maxTopics, suggested (topic ids)}   (config perm, audited)

Used by For You in /feed, /feed/v2 (Flicks too) and the prepared pool (feed_scale). "Less" lowers a post, it never hides it: hiding stays Not interested / Hide / Mute.
The choices live in users.settings.myAlgo: they leave with the account and are in the person's own export. They are never read for ads (interests.for_ads)."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .interests import Interest, catalog, name
from .perms import perm
from .security import audit, current_user

KEY = "myAlgorithm"
BASE["features"].setdefault(KEY, False); META[KEY] = ("glow", "vibeloop4", "normal", [])
DEFAULTS = {"moreBy": 60, "lessBy": 60, "maxTopics": 20, "suggested": ["travel", "food", "fitness", "fashion", "tech"]}
LIMITS = {"moreBy": (5, 200), "lessBy": (5, 95), "maxTopics": (1, 60)}
WATCHED, DAYS = 6, 30
router = APIRouter(tags=["my-algorithm"])

def on(db: Session, u) -> bool:
    from .realtime import feature
    return feature(db, u, KEY) is True

def need(u: M.User = Depends(current_user), db: Session = Depends(get_db)) -> M.User:
    if not on(db, u): raise HTTPException(404, "Not found")
    return u

def cfg(db: Session) -> dict:
    r = db.get(M.KV, ("glow", "my_algorithm")); return {**DEFAULTS, **((r.value if r else None) or {})}

def saved(u: M.User) -> dict:
    s = (u.settings or {}).get("myAlgo") or {}; return {"on": s.get("on", True) is True, "more": list(s.get("more") or []), "less": list(s.get("less") or [])}

# ---------------- the extra step ----------------
def tuning(db: Session, u: M.User) -> dict[str, float]:
    """Topic (as posts carry it, small letters) -> what a post's score is multiplied with. Empty: nothing changes. A chosen topic brings its sub-topics."""
    s = (u.settings or {}).get("myAlgo") or {}
    if not (s.get("more") or s.get("less")) or s.get("on", True) is not True or not on(db, u): return {}
    c, v = cfg(db), saved(u); ids = set(v["more"]) | set(v["less"]); out: dict[str, float] = {}
    rows = list(db.scalars(select(Interest).where(Interest.active.is_(True), Interest.id.in_(ids) | Interest.parent.in_(ids) | Interest.merged_into.in_(ids))))
    by = {**{i: 1 + c["moreBy"] / 100 for i in v["more"]}, **{i: 1 - c["lessBy"] / 100 for i in v["less"]}}
    for i in sorted(rows, key=lambda i: i.id in by):      # a sub-topic's own choice comes last and wins over its parent's
        out[name(i).lower()] = by.get(i.id) or by.get(i.parent) or by.get(i.merged_into) or 1.0
    return out

def apply(db: Session, u: M.User, scored: list) -> list:
    """[(score, post)] of /feed/v2. A score below zero moves the same way: less is always lower."""
    t = tuning(db, u); return [(s + abs(s) * (t.get((p.interest or "").lower(), 1.0) - 1), p) for s, p in scored] if t else scored

def sql(db: Session, u: M.User, score):
    """The same for the SQL score of /feed (always above zero)."""
    t = tuning(db, u); return score * case(*((func.lower(M.Post.interest) == k, v) for k, v in t.items()), else_=1.0) if t else score

def of_posts(db: Session, u: M.User):
    """For the prepared pool, which doesn't carry topics: ids -> {post id: factor}; None when nothing changes."""
    t = tuning(db, u)
    return (lambda ids: {i: t[k] for i, k in db.execute(select(M.Post.id, func.lower(M.Post.interest)).where(M.Post.id.in_(ids), func.lower(M.Post.interest).in_(list(t))))}) if t else None

def why(db: Session, u: M.User, p: M.Post) -> str | None:
    f = tuning(db, u).get((p.interest or "").lower(), 1.0); return None if f == 1 else f"You asked to see {'more' if f > 1 else 'less'} {p.interest} in Your algorithm"

# ---------------- the person ----------------
def _topics(db: Session, u: M.User, lang: str = "en") -> list[dict]:
    return [{"id": x["id"], "name": x["name"], "icon": x["icon"], "parent": None if x is t else t["id"]} for t in catalog(db, "glow", lang, u.state or None) for x in [t, *t["children"]]]

def watched(db: Session, u: M.User, topics: list[dict]) -> list[str]:
    """What they watched most in the last month, only while they let activity shape their feed."""
    from .models_signals import PostView
    from .ranking import personalization
    p = personalization(u)
    if not p["activity"]: return []
    since = max(M.now_ms() - DAYS * 86_400_000, int(p.get("resetAt") or 0)); ids = {i.id: name(i).lower() for i in db.scalars(select(Interest).where(Interest.id.in_([t["id"] for t in topics])))}; by = {v: k for k, v in ids.items()}
    low = func.lower(M.Post.interest)
    return [by[k] for k in db.scalars(select(low).join(PostView, PostView.post_id == M.Post.id).where(PostView.viewer_id == u.id, PostView.last_at >= since, low.in_(list(by))).group_by(low).order_by(func.count().desc(), low).limit(WATCHED))] if by else []

def out(db: Session, u: M.User, lang: str = "en") -> dict:
    c, t = cfg(db), _topics(db, u, lang); ids = {x["id"] for x in t}; s = saved(u)
    return {"on": s["on"], "more": [i for i in s["more"] if i in ids], "less": [i for i in s["less"] if i in ids], "topics": t, "suggested": [i for i in c["suggested"] if i in ids], "watched": watched(db, u, t), "maxTopics": c["maxTopics"]}

class AlgoIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    on: bool | None = None; more: list[str] | None = Field(None, max_length=200); less: list[str] | None = Field(None, max_length=200)

def _put(db: Session, u: M.User, v: dict | None):
    from .private_account import fresh_settings; fresh_settings(db, u)
    s = {k: x for k, x in (u.settings or {}).items() if k != "myAlgo"}; u.settings = {**s, "myAlgo": {**v, "at": M.now_ms()}} if v else s; db.commit()

@router.get("/me/algorithm")
def get_mine(lang: str = Query("en", max_length=5), u: M.User = Depends(need), db: Session = Depends(get_db)):
    r = out(db, u, lang); db.commit(); return r

@router.put("/me/algorithm")
def put_mine(b: AlgoIn, lang: str = Query("en", max_length=5), u: M.User = Depends(need), db: Session = Depends(get_db)):
    from .private_account import fresh; fresh(db, u)      # the row is taken first: two changes at once never overwrite each other
    v = saved(u); ids = {t["id"] for t in _topics(db, u)}; was = set(v["more"]) | set(v["less"])
    if b.on is not None: v["on"] = b.on
    for k in ("more", "less"):
        if (n := getattr(b, k)) is not None: v[k] = list(dict.fromkeys(n))
    if bad := next((i for i in [*v["more"], *v["less"]] if i not in ids and i not in was), None): raise HTTPException(400, f"Unknown topic: {bad[:40]}")
    if set(v["more"]) & set(v["less"]): raise HTTPException(400, "A topic is either more or less, not both")
    n, mx = len(v["more"]) + len(v["less"]), cfg(db)["maxTopics"]
    if n > mx and n > len(was): raise HTTPException(400, f"You can choose up to {mx} topics")
    _put(db, u, v); return out(db, u, lang)

@router.delete("/me/algorithm")
def reset(lang: str = Query("en", max_length=5), u: M.User = Depends(need), db: Session = Depends(get_db)):
    from .private_account import fresh; fresh(db, u); _put(db, u, None); return out(db, u, lang)

# ---------------- staff ----------------
STAFF = perm("config")
class CfgIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    moreBy: int = Field(ge=LIMITS["moreBy"][0], le=LIMITS["moreBy"][1]); lessBy: int = Field(ge=LIMITS["lessBy"][0], le=LIMITS["lessBy"][1]); maxTopics: int = Field(ge=LIMITS["maxTopics"][0], le=LIMITS["maxTopics"][1])
    suggested: list[str] = Field(max_length=20)

def _admin(db: Session) -> dict:
    return {**cfg(db), "limits": LIMITS, "switch": bool(on(db, None)), "topics": [{"id": x["id"], "name": x["name"]} for t in catalog(db, "glow") for x in [t, *t["children"]]]}      # how many people use it: All switches counts that

@router.get("/admin/my-algorithm")
def admin_get(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    r = _admin(db); db.commit(); return r

@router.put("/admin/my-algorithm")
def admin_put(b: CfgIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    known = {x["id"] for t in catalog(db, "glow") for x in [t, *t["children"]]}
    if bad := next((i for i in b.suggested if i not in known), None): raise HTTPException(400, f"Unknown topic: {bad[:40]}")
    db.merge(M.KV(ns="glow", key="my_algorithm", value={**b.model_dump(), "suggested": list(dict.fromkeys(b.suggested))})); audit(db, a.handle, "algorithm.settings", f"more +{b.moreBy}% less -{b.lessBy}% max {b.maxTopics}"); db.commit(); return _admin(db)
