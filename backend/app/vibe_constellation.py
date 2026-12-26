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
PER_STAR, MAX_STARS, MAX_PEOPLE = 8, 12, 60


def visible_people(db: Session, me: M.User, ids, key: str = KEY) -> dict[str, dict]:
    """The ones of `ids` this person may be shown, as their public label (serial.author_json). Cheap filters first, all at once: ONE users query, ONE blocks query (both ways), one
    Leaving.load, one follows query for private accounts; then adult.may_meet; feature_center.may (the person's own off, a config resolve)
    last, once per person, for at most MAX_PEOPLE of them. key: the switch that shows them (the Vibe deck asks the same with its own)."""
    from sqlalchemy import or_
    from .adult import may_meet
    from .feature_center import may
    from .leaving import Leaving, gone_for
    from .private_account import is_private
    ids = [i for i in dict.fromkeys(ids) if i != me.id]
    if not ids: return {}
    E = M.Edge
    blocked = {a if b == me.id else b for a, b in db.execute(select(E.user_id, E.target).where(E.kind == "block", or_((E.user_id == me.id) & E.target.in_(ids), E.user_id.in_(ids) & (E.target == me.id))))}
    follows = set(db.scalars(select(E.target).where(E.user_id == me.id, E.kind == "follow", E.target.in_(ids))))
    lv = Leaving(db, me.id).load(ids); rows = {t.id: t for t in db.scalars(select(M.User).where(M.User.id.in_(ids)))}
    out, asked = {}, 0
    for i in ids:
        if len(out) >= MAX_PEOPLE or asked >= 2 * MAX_PEOPLE: break      # the person's own switch is a config resolve each: bounded either way
        t = rows.get(i)
        if t is None or i in blocked or i in lv or gone_for(me, t) or (is_private(t) and i not in follows): continue     # a private account: only to who follows it (profile rule)
        if not may_meet(db, me, t): continue
        asked += 1
        if may(db, t, key): out[i] = t
    from .serial import author_json
    return {i: author_json(t) for i, t in out.items()}


def round_robin(lists: list[list[str]]) -> list[str]:
    """The first of each list, then the second of each, and so on."""
    out = []
    for k in range(max((len(x) for x in lists), default=0)): out += [x[k] for x in lists if k < len(x)]
    return out


@router.get("/constellation")
def constellation(per: int = Query(PER_STAR, ge=1, le=20), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .feature_center import may
    if not may(db, u, KEY): raise HTTPException(404, "Not available")
    from .ratelimit import _deny, limiter
    if retry := limiter.hit(f"constellation:{u.id}", 30, 600): _deny(retry)
    from .interests import UserInterest, mine, name
    stars = mine(db, u, "glow")[:MAX_STARS]; now = M.now_ms(); cand: dict[str, list[str]] = {}
    for ui, i in stars:
        cand[i.id] = list(db.scalars(select(UserInterest.user_id).where(UserInterest.interest_id == i.id, UserInterest.module == "glow", UserInterest.user_id != u.id,
                                                                   (UserInterest.until.is_(None)) | (UserInterest.until > now)).order_by(UserInterest.at.desc()).limit(per * 4)))
    ok = visible_people(db, u, round_robin(list(cand.values())))      # one pass over everybody; round-robin so a later interest isn't left empty
    nodes, edges, seen, more = [], [], {}, False
    for ui, i in stars:
        nodes.append({"id": f"i:{i.id}", "kind": "interest", "label": name(i)}); edges.append({"from": "me", "to": f"i:{i.id}"})
        shown = [c for c in cand[i.id] if c in ok][:per]
        if len(shown) < per and len(cand[i.id]) == per * 4: more = True      # thin after filtering: more may exist
        for pid in shown:
            if pid not in seen: seen[pid] = ok[pid]; nodes.append({"id": f"p:{pid}", "kind": "person", "person": seen[pid]})
            edges.append({"from": f"i:{i.id}", "to": f"p:{pid}"})
    return {"nodes": [{"id": "me", "kind": "me"}] + nodes, "edges": edges, "moreMayExist": more}
