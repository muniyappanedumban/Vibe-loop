"""FSI-7 · Blink (story) tray + story recommendations (spec §10).
Tray (bootstrap): yourself first, then people you follow / friends — unseen before seen — then the rest by time.
Never shown to someone who may not see it: close-friends Blinks only to the author's close friends, private
accounts only to their followers, blocked / muted (stories) / hidden never (bootstrap already removes those).
Suggestions: GET /blinks/suggested — public, live Blinks from people you don't follow, matching your interests (by the
topics the author posts about), unseen first; off with PUT /me/story-prefs {suggestions:false}. Teens get none from adults
they don't follow. Hush status (Moods) is shown only to its audience (routes_chat.list_status) and never suggested."""
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select, func, or_, and_
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user

router = APIRouter()
DAY = 86_400_000


def _close_of(db: Session, u: M.User, authors: set) -> set:
    """Authors who have me as a close friend."""
    if not authors: return set()
    return set(db.scalars(select(M.Friend.user_id).where(M.Friend.user_id.in_(authors), M.Friend.friend_id == u.id, M.Friend.close == True)))  # noqa: E712

def tray_filter(db: Session, u: M.User, sparks: list, hidden_private: set) -> list:
    others = {s.author_id for s in sparks if s.author_id != u.id}
    # Who may see a Blink is decided once, by blink_rule.Viewer.in_tray, before this is called (bootstrap). A second close/private filter
    # here disagreed with it: a close frame added to my chain is mine to see (Viewer.sees), but its author's close circle may not hold me.
    ok = list(sparks)
    follows = set(db.scalars(select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == "follow", M.Edge.target.in_(others or {""}))))
    follows |= set(db.scalars(select(M.Friend.friend_id).where(M.Friend.user_id == u.id, M.Friend.friend_id.in_(others or {""}))))
    seen = set(db.scalars(select(M.SparkView.spark_id).where(M.SparkView.viewer_id == u.id, M.SparkView.spark_id.in_([s.id for s in ok] or [""]))))
    rank = lambda s: (0 if s.author_id == u.id else 1 if s.author_id in follows and s.id not in seen else 2 if s.author_id in follows else 3, -s.at)  # noqa: E731
    return sorted(ok, key=rank)

def prefs(u: M.User) -> dict:
    """"No strangers in my story row" (blink_order) also means no suggested stories: one choice for the person."""
    st = u.settings or {}
    return {"suggestions": st.get("blinkStrangers", True) is not False and bool(((u.settings or {}).get("stories") or {}).get("suggestions", True))}

class PrefsIn(BaseModel): suggestions: bool

@router.get("/me/story-prefs")
def get_prefs(u: M.User = Depends(current_user)): return prefs(u)

@router.put("/me/story-prefs")
def put_prefs(b: PrefsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh_settings; fresh_settings(db, u)   # settings are one JSON written whole: read them anew first
    u.settings = {**(u.settings or {}), "stories": {"suggestions": b.suggestions}}; db.commit(); return prefs(u)

@router.get("/blinks/suggested")
def suggested(limit: int = Query(10, ge=1, le=30), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not prefs(u)["suggestions"]: return {"items": [], "off": True}
    from .routes_feed import blocked_ids
    from .routes_v6 import hidden_private
    from .content_prefs import active, muted_author
    now = M.now_ms(); hide = blocked_ids(db, u) | {u.id}
    known = set(db.scalars(select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == "follow"))) | set(db.scalars(select(M.Friend.friend_id).where(M.Friend.user_id == u.id)))
    priv = hidden_private(db, u); cp = active(db, u, "glow")
    no = cp["hide"].get("story", set()) | cp["ni"].get("story", set())
    rows = db.scalars(select(M.Spark).where(M.Spark.close == False, M.Spark.author_id.not_in(hide | known or {""}),  # noqa: E712
                                            or_(and_(M.Spark.expires_at == None, M.Spark.at > now - DAY), M.Spark.expires_at > now))  # noqa: E711
                      .order_by(M.Spark.at.desc()).limit(300)).all()
    priv.load({s.author_id for s in rows})   # HiddenAuthors answers per author (not a set): private/leaving authors are dropped here
    rows = [s for s in rows if s.author_id not in priv and s.id not in no and s.author_id not in cp["ni"].get("author", set()) and not muted_author(cp, s.author_id, "stories")]
    authors = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({s.author_id for s in rows} or {""})))}
    if (u.profile or {}).get("teen"):  # teens: no suggestions from adults they don't know
        rows = [s for s in rows if (authors.get(s.author_id) and (authors[s.author_id].profile or {}).get("teen"))]
    rows = [s for s in rows if authors.get(s.author_id) and not authors[s.author_id].suspended]
    from .reposts import drop_orphans; rows = drop_orphans(db, u, rows)   # a repost Blink never stays without its original (R187 s21)
    mine = {str(x).lower() for x in ((u.social or {}).get("interests") or [])} | cp["interested"].get("topic", set())
    topics = dict(db.execute(select(M.Post.author_id, func.array_agg(func.lower(M.Post.interest))).where(M.Post.author_id.in_({s.author_id for s in rows} or {""}),
                                                                                                         M.Post.at > now - 30 * DAY).group_by(M.Post.author_id)).all())
    seen = set(db.scalars(select(M.SparkView.spark_id).where(M.SparkView.viewer_id == u.id, M.SparkView.spark_id.in_([s.id for s in rows] or [""]))))
    def score(s):
        overlap = len(mine & set(topics.get(s.author_id) or []))
        return (s.id in seen, -overlap, -s.at)
    rows.sort(key=score)
    out, per = [], {}
    for s in rows:  # at most 2 per person
        if per.get(s.author_id, 0) >= 2: continue
        per[s.author_id] = per.get(s.author_id, 0) + 1
        out.append({"id": s.id, "by": s.author_id, "handle": authors[s.author_id].handle, "text": s.text, "mediaUrl": s.media_url, "hue": s.hue, "at": s.at,
                    "expiresAt": s.expires_at or s.at + DAY, "seen": s.id in seen, "suggested": True,
                    "why": "Matches your interests" if mine & set(topics.get(s.author_id) or []) else "Popular right now"})
        if len(out) >= limit: break
    return {"items": out}
