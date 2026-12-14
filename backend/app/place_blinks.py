"""City Blinks (gaps L1327 / L495 / L961, vibeloop4): the live Blinks tagged with one place NAME, for everyone who may see them.
features.placeBlinks, OFF by default.
  GET /sparks/place?name=   the person's open Blinks for everyone at that place, newest first (at most 50)
A place on a Blink is a name the author picked (routes_media refuses coordinates, serial.no_coords), so nothing new is learnt about
anybody's position; only Blinks for everyone are listed (never close-friends or chosen people), and each goes through blink_rule's
own tray check for this viewer (blocks both ways, private accounts, removed or leaving people, mutes). Under-18s' Blinks are never
listed by place: nobody can look for a minor by where they were."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user

router = APIRouter()


@router.get("/sparks/place")
def at_place(name: str = Query(..., min_length=2, max_length=120), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if feature(db, u, "placeBlinks") is not True: raise HTTPException(404, "Not found")
    from .serial import safe_place
    want = safe_place(name.strip())
    if not want: raise HTTPException(400, "Pick a place by its name")
    from .blink_rule import Viewer, for_some
    from .adult import is_known_adult
    from .routes_media import blink_url
    since = M.now_ms() - 86_400_000 * 7      # nothing lives longer than a week; alive() decides exactly
    rows = db.scalars(select(M.Spark).where(func.lower(M.Spark.place) == want.lower(), M.Spark.at > since, M.Spark.close == False,  # noqa: E712
                                            M.Spark.include_ids.is_(None), M.Spark.hide_from.is_(None)).order_by(M.Spark.at.desc()).limit(200)).all()
    v = Viewer(db, u); v.load([s.author_id for s in rows]); out = []
    for s in rows:
        a = v.authors.get(s.author_id) if s.author_id != u.id else u
        if for_some(s) or not is_known_adult(a) or not v.in_tray(s): continue
        out.append({"id": s.id, "by": "me" if s.author_id == u.id else s.author_id, "hue": s.hue, "text": s.text, "at": s.at, "lens": s.lens,
                    "mediaUrl": blink_url(s), "place": safe_place(s.place), "expiresAt": s.expires_at})
        if len(out) >= 50: break
    return {"place": want, "items": out}
