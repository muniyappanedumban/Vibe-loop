"""V2 feature registry (owner 28 Nov, .coord/OWNER_SPEC_V2_FEATURE_REGISTRY.md), Glow discovery rows built here (vlq #349).

F002 glow.discovery.timebox → features.timeBox (OFF by default)
  GET /discovery/timebox?minutes=10   a FINITE list of public Drops/Flicks that fits the chosen time (video length, or
                                      `photoSec` per photo/thought), best first; never more than maxItems. OFF → 403 and
                                      the app keeps the standard feed.
F015 glow.reset → features.discoveryReset (OFF by default; only hides the optional shortcut)
  POST /me/discovery/reset {scope}    history (learned signals stop counting) | interests (picked interests cleared) |
                                      notInterested (hidden posts/authors restored) | all. Only scopes the admin allows.
                                      The statutory route DELETE /me/recommendation-history keeps working when OFF.
Admin (config perm): GET/PUT /admin/glow/discovery  {timebox: {durations, customMaxMin, maxItems, photoSec}, reset: {scopes}}
Stored in KV glow/discovery — no migration.
"""
from typing import Literal
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .perms import perm

router = APIRouter(tags=["glow-discovery"])
STAFF = perm("config")
SCOPES = ("history", "interests", "notInterested")
DEFAULTS = {"timebox": {"durations": [5, 10, 20], "customMaxMin": 60, "maxItems": 30, "photoSec": 8},
            "reset": {"scopes": list(SCOPES)}}
WINDOW_DAYS = 14


def settings(db: Session) -> dict:
    r = db.get(M.KV, ("glow", "discovery")); v = (r.value if r else None) or {}
    return {k: {**d, **(v.get(k) or {})} for k, d in DEFAULTS.items()}


def _on(db: Session, u: M.User, key: str):
    from .realtime import feature
    if not feature(db, u, key): raise HTTPException(403, "Not enabled")


def _media_secs(db: Session, posts: list[M.Post], photo_sec: int) -> dict[str, float]:
    ids = {p.id: (p.media_url or "").split("/")[-1].split(".")[0] for p in posts if p.media_kind == "video" and p.media_url}
    durs = dict(db.execute(select(M.MediaFile.id, M.MediaFile.duration_sec).where(M.MediaFile.id.in_(set(ids.values())))).all()) if ids else {}
    return {p.id: float(durs.get(ids.get(p.id, ""), 0) or 0) or (30.0 if p.id in ids else photo_sec) for p in posts}


@router.get("/discovery/options")
def options(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    s = settings(db)
    return {"timebox": {k: s["timebox"][k] for k in ("durations", "customMaxMin")} if feature(db, u, "timeBox") else None,
            "reset": s["reset"]["scopes"] if feature(db, u, "discoveryReset") else None}

@router.get("/discovery/timebox")
def timebox(minutes: int = Query(..., ge=1, le=240), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "timeBox"); cfg = settings(db)["timebox"]
    if minutes not in cfg["durations"] and minutes > cfg["customMaxMin"]: raise HTTPException(400, f"Pick {', '.join(map(str, cfg['durations']))} minutes or up to {cfg['customMaxMin']}")
    from .routes_feed import can_see
    from .serial import posts_json
    since = M.now_ms() - WINDOW_DAYS * 86_400_000
    cands = db.scalars(select(M.Post).where(M.Post.hidden.is_(False), M.Post.audience == "public", M.Post.publish_at.is_(None), M.Post.at >= since,
                                            M.Post.author_id != u.id).order_by((M.Post.views + M.Post.shares * 5).desc(), M.Post.at.desc()).limit(400)).all()
    cands = [p for p in cands if can_see(db, p, u)]
    secs = _media_secs(db, cands, int(cfg["photoSec"])); budget = minutes * 60.0; out, used = [], 0.0
    for p in cands:
        if len(out) >= int(cfg["maxItems"]): break
        if used + secs[p.id] > budget: continue
        out.append(p); used += secs[p.id]
    return {"minutes": minutes, "seconds": round(used), "count": len(out), "finite": True, "items": posts_json(db, out, u)}


class ResetIn(BaseModel): scope: Literal["history", "interests", "notInterested", "all"] = "history"

@router.post("/me/discovery/reset")
def discovery_reset(b: ResetIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "discoveryReset"); allowed = settings(db)["reset"]["scopes"]
    want = [s for s in SCOPES if s in allowed] if b.scope == "all" else [b.scope]
    if not want or any(s not in allowed for s in want): raise HTTPException(400, f"Allowed: {', '.join(allowed) or 'none'}")
    done = []
    if "history" in want:
        from . import ranking as RK
        p = RK.personalization(u); p["resetAt"] = M.now_ms(); u.settings = {**(u.settings or {}), "personalization": p}; done.append("history")
    if "interests" in want:
        u.social = {**(u.social or {}), "interests": []}; done.append("interests")
    if "notInterested" in want:
        from . import ranking as RK
        from .content_prefs import ContentPref
        db.query(M.Edge).filter(M.Edge.user_id == u.id, M.Edge.kind.in_(list(RK.NI_KINDS.values()))).delete(synchronize_session=False)
        db.query(ContentPref).filter(ContentPref.user_id == u.id, ContentPref.module == "glow", ContentPref.kind == "ni").delete(synchronize_session=False)
        done.append("notInterested")
    audit(db, u.handle, "discovery.reset", ",".join(done)); db.commit()
    return {"ok": True, "reset": done}


@router.get("/admin/glow/discovery")
def admin_get(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return settings(db)

@router.put("/admin/glow/discovery")
def admin_put(b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    cur = settings(db)
    if set(b) - set(DEFAULTS): raise HTTPException(400, f"Sections: {', '.join(DEFAULTS)}")
    if "timebox" in b:
        t = {**cur["timebox"], **b["timebox"]}
        if not (isinstance(t["durations"], list) and 1 <= len(t["durations"]) <= 6 and all(isinstance(x, int) and 1 <= x <= 240 for x in t["durations"])): raise HTTPException(400, "durations: 1–6 whole minutes, 1–240")
        if not (1 <= int(t["customMaxMin"]) <= 240 and 1 <= int(t["maxItems"]) <= 200 and 1 <= int(t["photoSec"]) <= 60): raise HTTPException(400, "customMaxMin 1–240, maxItems 1–200, photoSec 1–60")
        cur["timebox"] = t
    if "reset" in b:
        sc = (b["reset"] or {}).get("scopes", [])
        if not isinstance(sc, list) or any(s not in SCOPES for s in sc): raise HTTPException(400, f"scopes: {', '.join(SCOPES)}")
        cur["reset"] = {"scopes": sc}
    db.merge(M.KV(ns="glow", key="discovery", value=cur)); audit(db, a.handle, "glow.discovery", str(cur)[:300]); db.commit()
    return cur
