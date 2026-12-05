"""R167.2 VibeSphere, places side (bg vibeloop8, with tab vibeloop2 for Hoods): one page over what already exists, no second feed.
features.vibeSphere (OFF) AND the person's own choice (feature_center.may). Each part is there only while its own switches let this person see it:
  friends  Orbit (features.orbit): how many friends share their place with this person now. A count; positions stay in Orbit itself.
  hoods    features.towns + screens.Towns (as the middleware asks for /towns): the Hoods the person is a member of, not banned from, not suspended:
           members and board posts in the last 24 h. Counts only, no names of others.
  places   features.placeBlinks: place NAMES with live Blinks for everyone in the last 24 h, from FLOOR or more different adult authors; a count
           per place (newest first, live ones, not from private accounts), no Blinks and no authors (Place Blinks shows them, with its own checks). worldWindow: only says it is on (Discover opens it).
  GET /sphere"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user

router = APIRouter(tags=["sphere"])
FLOOR, DAY = 3, 86_400_000


def _friends(db: Session, u: M.User):
    from .routes_orbit import _enabled, status
    if not _enabled(db, u): return None
    return {"sharingWithMe": len(status(u, db)["withMe"])}


def _hoods(db: Session, u: M.User):
    from .realtime import feature
    from .config_resolver import resolve
    from .feature_center import may
    if not feature(db, u, "towns") or resolve(db, u).get("screens", {}).get("Towns") is False or not may(db, u, "towns"): return None
    banned = select(M.TownBan.town_id).where(M.TownBan.user_id == u.id)
    ts = db.scalars(select(M.Town).join(M.TownMember, M.TownMember.town_id == M.Town.id).where(
        M.TownMember.user_id == u.id, M.Town.suspended == False, M.Town.id.not_in(banned)).order_by(M.Town.name).limit(50)).all()  # noqa: E712
    ids = [t.id for t in ts] or [""]
    members = dict(db.execute(select(M.TownMember.town_id, func.count()).where(M.TownMember.town_id.in_(ids)).group_by(M.TownMember.town_id)).all())
    posts = dict(db.execute(select(M.TownBoard.town_id, func.count()).where(M.TownBoard.town_id.in_(ids), M.TownBoard.at > M.now_ms() - DAY)
                            .group_by(M.TownBoard.town_id)).all())
    return [{"id": t.id, "name": t.name, "hue": t.hue, "members": members.get(t.id, 0), "postsToday": posts.get(t.id, 0)} for t in ts]


def _places(db: Session, u: M.User):
    from .realtime import feature
    from .serial import safe_place
    from .adult import is_known_adult
    from .leaving import leaving
    from .private_account import is_private
    out = {"worldWindow": feature(db, u, "worldWindow") is True}
    if feature(db, u, "placeBlinks") is not True: return out
    rows = db.execute(select(M.Spark.place, M.Spark.author_id).where(M.Spark.place.is_not(None), M.Spark.at > M.now_ms() - DAY, M.Spark.close == False,  # noqa: E712
                                                                      M.Spark.include_ids.is_(None), M.Spark.hide_from.is_(None),
                                                                      or_(M.Spark.expires_at.is_(None), M.Spark.expires_at > M.now_ms())).order_by(M.Spark.at.desc()).limit(5000)).all()
    authors = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({a for _, a in rows} or {""})))}
    ok = {i for i, a in authors.items() if is_known_adult(a) and not a.suspended and not leaving(a) and not is_private(a)}      # never under-18s by place; private accounts don't count
    from collections import Counter
    by: dict[str, tuple[Counter, set]] = {}
    for place, a in rows:
        name = safe_place(place)
        if not name or a not in ok: continue
        k = " ".join(name.split()).lower(); got = by.setdefault(k, (Counter(), set())); got[0][name] += 1; got[1].add(a)
    top = sorted(((n.most_common(1)[0][0], len(s)) for n, s in by.values() if len(s) >= FLOOR), key=lambda x: (-x[1], x[0]))[:10]      # the spelling most used
    out["active"] = [{"place": n, "people": c} for n, c in top]
    return out


@router.get("/sphere")
def sphere(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    from .feature_center import may
    if feature(db, u, "vibeSphere") is not True or not may(db, u, "vibeSphere"): raise HTTPException(404, "Not found")
    return {"friends": _friends(db, u), "hoods": _hoods(db, u), "places": _places(db, u)}
