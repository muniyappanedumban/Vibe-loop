"""R167-04 VibeConstellation (tab vibeloop7): a graph of me -> my Glow interests -> people who chose the same ones. Built only from interests.py
(user_interests, the catalogue); no copy, no new storage. features.vibeConstellation (admin, strict OFF, targeting) and the person's own off
(feature_center.may) for the viewer AND for everyone shown: who switched it off is never a star in anybody's sky.
Never shown: somebody the viewer may not meet (adult.may_meet: a minor sees only people their age or friends; an adult never a minor stranger),
blocked either way, suspended, erased or leaving (leaving.gone_for, blocked_between). Hush interests are never used (spec §5).
Communities (Hoods) are left out on purpose: whose Hood somebody is in is not this graph's to tell (owner decision)."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user

router = APIRouter(tags=["vibeConstellation"])
KEY = "vibeConstellation"
PER_STAR = 8


def visible_people(db: Session, me: M.User, ids) -> dict[str, M.User]:
    """The ones of `ids` this person may be shown, in one users query (each still asks may_meet and their own switch)."""
    from .adult import may_meet
    from .feature_center import may
    from .leaving import Leaving, gone_for
    from .v2common import blocked_between
    ids = [i for i in dict.fromkeys(ids) if i != me.id]
    lv = Leaving(db, me.id).load(ids); out = {}
    for t in db.scalars(select(M.User).where(M.User.id.in_(ids or [""]))):
        if t.id in lv or gone_for(me, t) or blocked_between(db, me.id, t.id) or not may_meet(db, me, t) or not may(db, t, KEY): continue
        out[t.id] = t
    return out


@router.get("/constellation")
def constellation(per: int = Query(PER_STAR, ge=1, le=20), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .feature_center import may
    if not may(db, u, KEY): raise HTTPException(404, "Not available")
    from .interests import UserInterest, mine, name
    from .serial import author_json
    stars = mine(db, u, "glow"); now = M.now_ms(); nodes, edges, seen = [], [], {}
    for ui, i in stars:
        nodes.append({"id": f"i:{i.id}", "kind": "interest", "label": name(i)}); edges.append({"from": "me", "to": f"i:{i.id}"})
        cand = list(db.scalars(select(UserInterest.user_id).where(UserInterest.interest_id == i.id, UserInterest.module == "glow", UserInterest.user_id != u.id,
                                                              (UserInterest.until.is_(None)) | (UserInterest.until > now)).order_by(UserInterest.at.desc()).limit(per * 4)))
        ok = visible_people(db, u, cand)
        for pid in [c for c in cand if c in ok][:per]:
            if pid not in seen: seen[pid] = author_json(ok[pid]); nodes.append({"id": f"p:{pid}", "kind": "person", "person": seen[pid]})
            edges.append({"from": f"i:{i.id}", "to": f"p:{pid}"})
    return {"nodes": [{"id": "me", "kind": "me"}] + nodes, "edges": edges}
