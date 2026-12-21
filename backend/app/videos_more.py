"""Videos: the 10 ideas from vl3's preview (owner yes 21 Dec), built by vl5. Each part is its own switch, OFF; admin on/off,
per person and per state through the Feature Center. Extends the one player (mobile PlayerHost) and the post; nothing outside LoopVib.
  vidClip        clip a moment: a link to the same video from second A to B (nothing new is uploaded)
  vidMuteCaps    sound off: the video's own subtitles turn on by themselves (phone only)
  vidSpeedMemo   the speed you chose is kept for each channel (person who posted)
  vidSameChannel "Next" offers more from the same channel first
  vidDataSaver   on mobile data the player starts at the smallest picture
  vidTrailer     a channel trailer: one of your videos shown first on your profile
  vidShortsLink  a short video points to its long one ("Watch the full video")
  vidShelf       an offline shelf: videos kept on the phone for later (only where saving is allowed)
  vidTogether    "Watch together" in the player, into a Hush watch party
  vidFeedSound   feed cards: after you turn the sound on, the next card that plays keeps it on (phone only)
Already built, so NOT here: chapters (studioChapters), bedtime stop (player stop timer), More like this (relatedPosts), up next, speed, quality, captions."""
import copy
from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .security import current_user

PARTS = ("vidClip", "vidMuteCaps", "vidSpeedMemo", "vidSameChannel", "vidDataSaver", "vidTrailer", "vidShortsLink", "vidShelf", "vidTogether", "vidFeedSound")
for _k in PARTS: BASE["features"].setdefault(_k, False); META.setdefault(_k, ("glow", "vibeloop5", "normal", []))
router = APIRouter(tags=["videos-more"])
NS = "vidmore"; SPEEDS = (0.5, 0.75, 1, 1.25, 1.5, 1.75, 2); SHELF = 50


def _on(db: Session, u: M.User | None, k: str) -> bool:
    from .realtime import feature
    return feature(db, u, k) is True

def _need(db: Session, u: M.User, k: str) -> None:
    if not _on(db, u, k): raise HTTPException(404, "Not found")

def _kv(db: Session, key: str) -> dict:
    r = db.get(M.KV, (NS, key)); return dict(r.value) if r and isinstance(r.value, dict) else {}

def _video(db: Session, u: M.User, pid: str) -> M.Post:
    from .routes_feed import can_see
    p = db.get(M.Post, pid)
    if not p or p.hidden or not p.media_url or p.media_kind not in (None, "video") or not can_see(db, p, u): raise HTTPException(404, "Not found")
    return p

def _mine(db: Session, u: M.User, pid: str) -> M.Post:
    p = db.get(M.Post, pid)
    if not p or p.author_id != u.id or not p.media_url: raise HTTPException(404, "Not found")
    return p

def _card(p: M.Post) -> dict:
    return {"id": p.id, "text": (p.text or "")[:80], "mediaUrl": p.media_url, "author": p.author_id}


# ---------------------------------------------------------------- what the player needs about one video
@router.get("/posts/{pid}/video-more")
def video_more(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = _video(db, u, pid); out: dict = {"parts": [k for k in PARTS if _on(db, u, k)], "channel": p.author_id}
    if "vidSpeedMemo" in out["parts"]: out["speed"] = _kv(db, u.id).get("speeds", {}).get(p.author_id)
    if "vidShortsLink" in out["parts"]:
        lid = _kv(db, "p:" + p.id).get("long"); lp = db.get(M.Post, lid) if lid else None
        if lp and not lp.hidden: out["long"] = _card(lp)
    if "vidSameChannel" in out["parts"]:
        rows = db.scalars(select(M.Post).where(M.Post.author_id == p.author_id, M.Post.id != p.id, M.Post.hidden.is_(False), M.Post.media_url.is_not(None)).order_by(M.Post.at.desc()).limit(12))
        from .routes_feed import can_see
        out["sameChannel"] = [_card(x) for x in rows if x.media_kind in (None, "video") and can_see(db, x, u)][:5]
    if "vidDataSaver" in out["parts"]: out["dataSaver"] = bool(_kv(db, u.id).get("saver"))
    return out

@router.post("/posts/{pid}/clip")
def clip(pid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "vidClip"); _video(db, u, pid)
    try: a, e = int(b.get("from", 0)), int(b.get("to", 0))
    except (TypeError, ValueError): raise HTTPException(422, "Pick the start and the end")
    if a < 0 or e <= a or e - a > 180: raise HTTPException(422, "A clip is up to 3 minutes")
    return {"link": f"/p/{pid}?t={a}&e={e}", "from": a, "to": e}


# ---------------------------------------------------------------- the person's own choices
@router.put("/me/videos/prefs")
def put_prefs(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = kv_lock(db, NS, u.id, {}); v = copy.deepcopy(r.value or {})
    if "speed" in b:
        _need(db, u, "vidSpeedMemo"); ch, sp = str(b.get("channel") or "")[:40], b["speed"]
        if not ch or sp not in SPEEDS: raise HTTPException(422, "Pick a speed")
        sps = v.setdefault("speeds", {}); sps[ch] = sp
        if len(sps) > 300: sps.pop(next(iter(sps)))
    if "dataSaver" in b: _need(db, u, "vidDataSaver"); v["saver"] = bool(b["dataSaver"])
    r.value = v; db.commit(); return {"ok": True}

@router.get("/me/videos/shelf")
def shelf(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "vidShelf"); ids = _kv(db, u.id).get("shelf", [])
    ps = {p.id: p for p in db.scalars(select(M.Post).where(M.Post.id.in_(ids)))} if ids else {}
    return {"items": [_card(ps[i]) for i in ids if i in ps and not ps[i].hidden], "most": SHELF}

@router.post("/me/videos/shelf/{pid}")
def shelf_add(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "vidShelf"); _video(db, u, pid)
    r = kv_lock(db, NS, u.id, {}); v = copy.deepcopy(r.value or {}); s = [x for x in v.get("shelf", []) if x != pid]
    if len(s) >= SHELF: raise HTTPException(409, f"The shelf holds {SHELF} videos. Take one off first.")
    v["shelf"] = [pid, *s]; r.value = v; db.commit(); return {"ok": True}

@router.delete("/me/videos/shelf/{pid}")
def shelf_del(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "vidShelf"); r = kv_lock(db, NS, u.id, {}); v = copy.deepcopy(r.value or {})
    v["shelf"] = [x for x in v.get("shelf", []) if x != pid]; r.value = v; db.commit(); return {"ok": True}


# ---------------------------------------------------------------- channel owner: trailer and short→long
@router.put("/me/channel/trailer")
def put_trailer(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "vidTrailer"); pid = b.get("postId")
    if pid: _mine(db, u, pid)
    r = kv_lock(db, NS, "t:" + u.id, {}); r.value = {"post": pid or None}; db.commit(); return {"ok": True}

@router.get("/people/{handle}/trailer")
def get_trailer(handle: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .profile_post_more import _person
    _need(db, u, "vidTrailer"); p = _person(db, u, handle); pid = _kv(db, "t:" + p.id).get("post")
    tp = db.get(M.Post, pid) if pid else None
    return {"trailer": _card(tp) if tp and not tp.hidden else None}

@router.get("/me/videos/mine")
def my_videos(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not (_on(db, u, "vidShortsLink") or _on(db, u, "vidTrailer")): raise HTTPException(404, "Not found")
    rows = db.scalars(select(M.Post).where(M.Post.author_id == u.id, M.Post.hidden.is_(False), M.Post.media_url.is_not(None)).order_by(M.Post.at.desc()).limit(40))
    return {"items": [_card(p) for p in rows if p.media_kind in (None, "video")][:20]}

@router.put("/posts/{pid}/long")
def put_long(pid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "vidShortsLink"); _mine(db, u, pid); lid = b.get("longId")
    if lid:
        if lid == pid: raise HTTPException(422, "Pick another video")
        _mine(db, u, lid)
    r = kv_lock(db, NS, "p:" + pid, {}); r.value = {"long": lid or None}; db.commit(); return {"ok": True}
