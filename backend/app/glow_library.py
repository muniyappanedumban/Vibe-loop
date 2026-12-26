"""V2 F021 glow.library → features.library (OFF by default; vlq #371). The web app's / app's Library, built ONLY from
what already exists — no new tables:
  GET    /me/library/history?cursor=   Drops you watched (post_views, newest first, one row per Drop), visible ones only
  DELETE /me/library/history           clear your watch history (your rows only; other people's counts are untouched)
  GET    /me/library/saved             your saved Drops (save edges)
  GET    /me/library/continue          videos you stopped in the middle (features.continueWatching); DELETE /me/library/resume[/{pid}] forgets them
  GET/PUT /collections/{cid}/playlist  the videos of a collection, in order (features.videoPlaylists)
Watch later = a Save Stack collection named "Watch later" (existing /collections API, created by the app on first use).
Subscriptions = the existing following feed (/feed/v2?mode=circle). OFF → 403; history clearing always works (data right).
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func, delete
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .models_signals import PostView
from .security import current_user

router = APIRouter(tags=["glow-library"])

def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "library"): raise HTTPException(403, "Not enabled")

@router.get("/me/library/history")
def history(cursor: int | None = Query(None, ge=0), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .serial import posts_json
    PAGE, got, cur, more = 40, [], cursor, True
    for _ in range(5):          # a page is filled from up to 5 batches, so hidden Drops don't make it short (a fixed number of queries each)
        q = select(PostView.post_id, func.max(PostView.last_at).label("t")).where(PostView.viewer_id == u.id, PostView.last_at > int((u.settings or {}).get("recallClearedAt") or 0)).group_by(PostView.post_id)      # cleared in Recall: gone here too, it is one list
        if cur: q = q.having(func.max(PostView.last_at) < cur)
        rows = db.execute(q.order_by(func.max(PostView.last_at).desc()).limit(PAGE)).all()
        more = len(rows) == PAGE
        if rows: cur = rows[-1][1]
        ok = _visible(db, u, [r[0] for r in rows]); got += [(pid, t) for pid, t in rows if pid in ok]
        if len(got) >= PAGE or not more: break
    got = got[:PAGE]; by = _posts(db, [pid for pid, _ in got])
    ps = [(by[pid], t) for pid, t in got if pid in by]
    items = posts_json(db, [p for p, _ in ps], u)
    for it, (_, t) in zip(items, ps): it["watchedAt"] = t
    return {"items": items, "next": (ps[-1][1] if len(got) == PAGE else cur) if more else None}


def _visible(db: Session, u: M.User, ids: list) -> set:
    """One batched answer (feed.viewable_posts: blocks both ways, suspended and leaving authors, audience): no query per Drop."""
    from .routes_feed import viewable_posts
    ok = viewable_posts(db, ids, u)
    if not ok: return ok
    authors = dict(db.execute(select(M.Post.id, M.Post.author_id).where(M.Post.id.in_(ok))).all())
    from .leaving import Leaving
    away = Leaving(db).load(authors.values())
    sus = set(db.scalars(select(M.User.id).where(M.User.id.in_(set(authors.values())), M.User.suspended == True)))  # noqa: E712
    return {i for i in ok if authors.get(i) not in sus and (authors.get(i) not in away or authors.get(i) == u.id)}


def _posts(db: Session, ids: list) -> dict: return {p.id: p for p in db.scalars(select(M.Post).where(M.Post.id.in_(ids or [""])))}

@router.delete("/me/library/history")
def clear_history(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    # no switch check here on purpose: clearing your own history is erasure and stays open to the person whose it is (bg vibeloop2)
    from .view_quality import keep; keep(db, u.id)      # a creator's count doesn't change, and says nothing about this person
    n = db.execute(delete(PostView).where(PostView.viewer_id == u.id)).rowcount or 0
    r = db.get(M.KV, (RESUME_NS, u.id))
    if r: db.delete(r)          # where I stopped in long videos goes with the history
    db.commit(); return {"ok": True, "removed": n}

@router.get("/me/library/saved")
def saved(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .serial import posts_json
    ids = [e.target for e in db.scalars(select(M.Edge).where(M.Edge.user_id == u.id, M.Edge.kind == "save").order_by(M.Edge.at.desc()).limit(200))]
    ok = _visible(db, u, ids); by = _posts(db, [i for i in ids if i in ok])
    ps = [by[i] for i in ids if i in by]
    return {"items": posts_json(db, ps, u)}


# ---- item 30: resume a long video where I stopped (features.library). kv "resume"/<my id> {pid: [at, at_ms]}, newest 100 kept ----
RESUME_NS, RESUME_KEEP, RESUME_MIN_DUR = "resume", 100, 60

# Continue watching (owner 16 Dec, platform list M6; features.continueWatching, OFF, needs library): the same places, shown as a row on the Watched page.
# The person's own off switch is the ordinary one (feature_center.USER_OFF, PUT /me/extensions/continueWatching): while it is off no place is kept at all.
from .config_resolver import BASE as _BASE
from .feature_registry import META as _META
from .feature_center import USER_OFF as _USER_OFF
CONTINUE, PLAYLISTS = "continueWatching", "videoPlaylists"
_BASE["features"].setdefault(CONTINUE, False); _META[CONTINUE] = ("glow", "vibeloop7", "normal", ["library"]); _USER_OFF.add(CONTINUE)
_BASE["features"].setdefault(PLAYLISTS, False); _META[PLAYLISTS] = ("glow", "vibeloop7", "normal", []); _USER_OFF.add(PLAYLISTS)

def _keeps(db: Session, u: M.User) -> bool:
    """False when the admin offers Continue watching and it is off for this person: then nothing is kept. While the admin has it off, the player works as before."""
    from .config_resolver import resolve
    from .realtime import feature
    return resolve(db, None)["features"].get(CONTINUE) is not True or feature(db, u, "continueWatching") is True

class ResumeIn(BaseModel): at: float = Field(ge=0, le=36000); dur: float = Field(ge=0, le=36000)

@router.put("/me/library/resume/{pid}")
def put_resume(pid: str, b: ResumeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    _on(db, u); pid = pid[:40]
    if not _keeps(db, u): return {"at": None}
    if pid not in _visible(db, u, [pid]): raise HTTPException(404, "Not found")
    r = kv_lock(db, RESUME_NS, u.id, {}); d = dict(r.value or {})      # locked: two videos saved at the same moment both stay
    d.pop(pid, None)
    if b.dur >= RESUME_MIN_DUR and 5 <= b.at < b.dur - 10: d[pid] = [round(b.at, 1), M.now_ms(), round(b.dur)]   # near the start or the end: nothing to carry on
    r.value = d = dict(sorted(d.items(), key=lambda x: x[1][1])[-RESUME_KEEP:])
    db.commit(); return {"at": d.get(pid, [None])[0]}

@router.get("/me/library/resume/{pid}")
def get_resume(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); r = db.get(M.KV, (RESUME_NS, u.id))
    return {"at": (((r.value if r else None) or {}).get(pid[:40]) or [None])[0]}

@router.delete("/me/library/resume/{pid}")
def drop_resume(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Forget the place in one video. Works with every switch off."""
    r = db.get(M.KV, (RESUME_NS, u.id), with_for_update=True)
    if r and pid in (r.value or {}): r.value = {k: x for k, x in r.value.items() if k != pid}
    db.commit(); return {"ok": True}

@router.delete("/me/library/resume")
def clear_resume(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Forget every place; the list of watched Drops stays. Works with every switch off."""
    r = db.get(M.KV, (RESUME_NS, u.id))
    if r: db.delete(r)
    db.commit(); return {"ok": True}

@router.get("/me/library/continue")
def continue_watching(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Videos I stopped in the middle, newest first: [{post, at, dur}]. Only those I may still see."""
    from .realtime import feature
    from .serial import posts_json
    _on(db, u)
    if feature(db, u, "continueWatching") is not True: raise HTTPException(404, "Not available")
    r = db.get(M.KV, (RESUME_NS, u.id)); d = (r.value if r else None) or {}
    ids = [k for k, _ in sorted(d.items(), key=lambda x: -x[1][1])][:40]; ok = _visible(db, u, ids); by = _posts(db, [i for i in ids if i in ok])
    ps = [by[i] for i in ids if i in by and by[i].media_kind == "video"][:20]
    return {"items": [{"post": j, "at": d[p.id][0], "dur": d[p.id][2] if len(d[p.id]) > 2 else None} for p, j in zip(ps, posts_json(db, ps, u))]}


# ---------------- Playlists (owner 16 Dec, platform list M7; features.videoPlaylists, OFF) ----------------
# A playlist is a Save Stack collection played in order: same list, same people it is shared with, same "save" button. Only the order is new:
# kv "playlist"/<collection id> {order: [post ids]}; it goes with the collection (erase_extra._board_parts).
PL_NS = "playlist"

def _col(db: Session, u: M.User, cid: str) -> M.Collection:
    from .realtime import feature
    from .routes_micro import can_edit
    if feature(db, u, "videoPlaylists") is not True: raise HTTPException(404, "Not available")
    c = db.get(M.Collection, cid)
    if not c or not can_edit(db, c, u): raise HTTPException(404, "Collection not found")
    return c

def _play_order(db: Session, c: M.Collection) -> list[str]:
    """The chosen order first, then the rest in the order they were saved (a collection keeps its newest first)."""
    r = db.get(M.KV, (PL_NS, c.id)); have = list(dict.fromkeys(c.items or [])); picked = [i for i in ((r.value if r else None) or {}).get("order") or [] if i in have]
    return [*picked, *[i for i in reversed(have) if i not in picked]]

@router.get("/collections/{cid}/playlist")
def playlist(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The videos of a collection in their order. Only those this person may see; posts without a video are counted, not shown."""
    from .serial import posts_json
    c = _col(db, u, cid); ids = _play_order(db, c); ok = _visible(db, u, ids); by = _posts(db, [i for i in ids if i in ok]); seen = [by[i] for i in ids if i in by]
    vids = [p for p in seen if p.media_kind == "video"][:200]
    return {"id": c.id, "name": c.name, "items": posts_json(db, vids, u), "others": len(seen) - len(vids)}

class OrderIn(BaseModel): order: list[str] = Field(max_length=500)

@router.put("/collections/{cid}/playlist")
def playlist_order(cid: str, b: OrderIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    c = _col(db, u, cid); have = set(c.items or [])
    if len(set(b.order)) != len(b.order) or not set(b.order) <= have: raise HTTPException(409, "The list changed. Open it again.")
    r = kv_lock(db, PL_NS, cid, {}); r.value = {"order": b.order}; db.commit(); return {"ok": True}
