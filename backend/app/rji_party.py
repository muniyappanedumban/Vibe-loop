"""RAJI suggests the next video in a Watch-party (owner 15 Dec via vibeloop1, release 23). Behind partyHost + raji01 + rji, all OFF.
Only the host asks; RAJI only suggests. The host taps one, and the existing party.next frame (vibeloop7) puts it in Up next.
How it picks, by rules (no model, nothing paid): videos the host may see, not the one playing and not already queued,
first from the same creator, then the same interest, then the same mood; newest first; at most 5. Nothing is kept."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user

router = APIRouter(tags=["rji"])

def _on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return all(feature(db, u, k) is True for k in ("watchParty", "partyHost", "raji01", "rji"))

def pick(cur: M.Post, pool: list, skip: set, most: int = 5) -> list:
    """Same creator, then same interest, then same mood; newest first inside each; never the playing or queued ones."""
    rank = lambda p: (0 if p.author_id == cur.author_id else 1 if p.interest == cur.interest else 2 if p.mood == cur.mood else 3, -p.at)      # noqa: E731
    return [p for p in sorted((p for p in pool if p.id not in skip), key=rank) if rank(p)[0] < 3][:most]

@router.get("/raji/party/{cid}/suggest")
def suggest(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_feed import viewable_posts
    from .routes_signature import PARTY_NS, _party_conv
    if not _on(db, u): raise HTTPException(404, "Not available")
    c = _party_conv(db, u, cid); row = db.get(M.KV, (PARTY_NS, c.id)); st = (row.value if row else None) or {}
    if not st.get("postId"): raise HTTPException(409, "Start a video first")
    if st.get("host") != u.id: raise HTTPException(403, "Only the host can ask")
    cur = db.get(M.Post, st["postId"])
    if not cur: raise HTTPException(409, "Start a video first")
    q = select(M.Post).where(M.Post.hidden.is_(False), M.Post.media_kind == "video", M.Post.media_url.is_not(None),
                             (M.Post.author_id == cur.author_id) | (M.Post.interest == cur.interest) | (M.Post.mood == cur.mood)).order_by(M.Post.at.desc()).limit(200)
    pool = list(db.scalars(q)); ok = viewable_posts(db, [p.id for p in pool], u)
    got = pick(cur, [p for p in pool if p.id in ok], {cur.id, *(st.get("next") or [])})
    from .serial import post_label
    why = lambda p: "Same creator" if p.author_id == cur.author_id else f"Also {p.interest}" if p.interest == cur.interest else f"Same mood: {p.mood}"      # noqa: E731
    return {"items": [{"postId": p.id, "title": post_label(p), "why": why(p)} for p in got],
            "say": "Tap one to add it to Up next." if got else "I don't have a suggestion for this one yet."}
