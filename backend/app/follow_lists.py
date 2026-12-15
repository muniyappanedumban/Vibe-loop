"""Followers / Following lists (EM-17-086/087). Counts already show on profiles; these list the people.

  GET /users/{uid}/followers?cursor=&q=   GET /users/{uid}/following?cursor=&q=
A private account's lists are visible only to the owner and people who follow them; blocked pairs see nothing (404,
same as the profile). Either side of a block is left out of the lists. Accounts that asked to be hidden from
discovery still appear (they chose to follow), but deleted accounts don't. 30 per page, newest first.
"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user
from .v2common import blocked_between, user_json

router = APIRouter(tags=["social"])
PAGE = 30

def _list(uid: str, which: Literal["followers", "following"], cursor: int, q: str, u: M.User, db: Session):
    t = db.get(M.User, uid[:40])
    from .leaving import hidden_from
    if not t or (t.settings or {}).get("deletedAt") or hidden_from(u, t) or blocked_between(db, u.id, t.id): raise HTTPException(404, "Not found")
    from .routes_v6 import is_private
    if is_private(t) and u.id != t.id and not db.get(M.Edge, (u.id, "follow", t.id)): raise HTTPException(403, "This account is private")
    from .profile_parts import parts
    if u.id != t.id and not parts(t)["numbers"]: raise HTTPException(403, "This person keeps these lists to themselves")
    col_me, col_other = (M.Edge.target, M.Edge.user_id) if which == "followers" else (M.Edge.user_id, M.Edge.target)
    ids = db.scalars(select(col_other).where(M.Edge.kind == "follow", col_me == t.id)).all()
    blocked = set(db.scalars(select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == "block"))) | set(db.scalars(select(M.Edge.user_id).where(M.Edge.target == u.id, M.Edge.kind == "block")))
    from .v2common import pending
    P = pending(db).load(ids); blocked |= {i for i in ids if i in P and i != u.id}   # a pending deletion or a deactivation is hidden from lists too (asked about these people only)
    people = [p for p in (db.get(M.User, i) for i in ids if i not in blocked) if p and not (p.settings or {}).get("deletedAt") and not hidden_from(u, p)]
    k = q.strip().lower().lstrip("@")
    if k: people = [p for p in people if k in (p.name or "").lower() or k in (p.handle or "").lower()]
    people.sort(key=lambda p: (p.name or p.handle or "").lower())
    page = people[cursor:cursor + PAGE]
    mine = set(db.scalars(select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == "follow")))
    return {"items": [{**{k: v for k, v in user_json(p).items() if k in ("id", "handle", "name", "hue", "avatar", "verified")}, "following": p.id in mine, "me": p.id == u.id} for p in page], "total": len(people),
            "next": cursor + PAGE if cursor + PAGE < len(people) else None}

@router.get("/users/{uid}/followers")
def followers(uid: str, cursor: int = Query(0, ge=0), q: str = Query("", max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return _list(uid, "followers", cursor, q, u, db)

@router.get("/users/{uid}/following")
def following(uid: str, cursor: int = Query(0, ge=0), q: str = Query("", max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return _list(uid, "following", cursor, q, u, db)


@router.get("/me/followers-count")
def my_followers_count(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """R72 (LiveRoom liveNewFollowers): one number, so a live host's phone needn't load their Drops to read it."""
    from sqlalchemy import func
    return {"followers": db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.kind == "follow", M.Edge.target == u.id)) or 0}

@router.get("/me/graph")
def my_graph(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """L1650 personal graph export (features.graphExport OFF): my followers and the people I follow as a CSV, by the same
    rules as the lists above (blocked, hidden, leaving and deleted people left out). Handles and names only."""
    from .realtime import feature
    from .security import audit
    if not feature(db, u, "graphExport"): raise HTTPException(404, "Not found")
    def every(which):
        out, c = [], 0
        while c is not None: r = _list(u.id, which, c, "", u, db); out += r["items"]; c = r["next"]
        return {p["id"]: p for p in out}
    fs, fg = every("followers"), every("following")
    import csv, io
    safe = lambda v: ("'" + v) if (v := str(v or "")) and v[0] in "=+-@\t\r" else v      # a spreadsheet must not run a cell as a formula
    buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n"); w.writerow(["handle", "name", "follows_you", "you_follow"])
    for i, p in sorted({**fs, **fg}.items(), key=lambda x: (x[1]["name"] or x[1]["handle"] or "").lower()):
        w.writerow([safe(p["handle"]), safe(p["name"]), "yes" if i in fs else "no", "yes" if i in fg else "no"])
    audit(db, u.handle, "graph.export", f"{len(fs)} followers {len(fg)} following"); db.commit()
    return {"csv": buf.getvalue(), "followers": len(fs), "following": len(fg)}   # JSON so the app's call() reads it; the app saves or shares the csv
