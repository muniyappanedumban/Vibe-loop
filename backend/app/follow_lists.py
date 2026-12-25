"""Followers / Following lists (EM-17-086/087). Counts already show on profiles; these list the people.

  GET /users/{uid}/followers?cursor=&q=   GET /users/{uid}/following?cursor=&q=
A private account's lists are visible only to the owner and people who follow them; blocked pairs see nothing (404,
same as the profile). Either side of a block is left out of the lists. Accounts that asked to be hidden from
discovery still appear (they chose to follow), but deleted and suspended accounts don't. 30 per page, by name.
"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user
from .v2common import blocked_between, user_json

router = APIRouter(tags=["social"])
PAGE = 30
EXACT = 5_000

def _sides(which: str): return (M.Edge.target, M.Edge.user_id) if which == "followers" else (M.Edge.user_id, M.Edge.target)

def _shown(uid: str, which: str, viewer: str) -> tuple:
    """Who is on this list for this viewer, as conditions of one question to the database (the first one joins the account): the account is open (not
    suspended, not erased) and not leaving, switched off or blocked either way. The list, its total and the numbers on the profile all ask this, so a
    profile never says "Following 3" over a list of one (found on the phone, 26 Dec)."""
    from .leaving import away_sql
    me, other = _sides(which)
    return M.User.id == other, M.Edge.kind == "follow", me == uid, M.User.suspended == False, away_sql(other, viewer)  # noqa: E712

def number(db: Session, uid: str, which: Literal["followers", "following"], viewer: str) -> int:
    """How many people that list has. Above EXACT the follows are only counted, not looked at one by one: a closed account or two does not show in "12.4K",
    and a profile must open at once."""
    n = db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.kind == "follow", _sides(which)[0] == uid)) or 0
    if not n or n > EXACT: return n
    rule = _shown(uid, which, viewer); return db.scalar(select(func.count()).select_from(M.Edge).join(M.User, rule[0]).where(*rule[1:])) or 0

def _list(uid: str, which: Literal["followers", "following"], cursor: int, q: str, u: M.User, db: Session):
    t = db.get(M.User, uid[:40])
    from .leaving import hidden_from
    if not t or (t.settings or {}).get("deletedAt") or hidden_from(u, t) or blocked_between(db, u.id, t.id): raise HTTPException(404, "Not found")
    from .routes_v6 import is_private
    if is_private(t) and u.id != t.id and not db.get(M.Edge, (u.id, "follow", t.id)): raise HTTPException(403, "This account is private")
    from .profile_parts import parts
    if u.id != t.id and not parts(t)["numbers"]: raise HTTPException(403, "This person keeps these lists to themselves")
    rule = _shown(t.id, which, u.id); k = q.strip().lower().lstrip("@")
    if k: rule = (*rule, func.lower(M.User.name).contains(k, autoescape=True) | func.lower(M.User.handle).contains(k, autoescape=True))
    total = db.scalar(select(func.count()).select_from(M.Edge).join(M.User, rule[0]).where(*rule[1:])) or 0
    name = func.lower(func.coalesce(func.nullif(M.User.name, ""), M.User.handle, ""))
    page = db.scalars(select(M.User).join(M.Edge, rule[0]).where(*rule[1:]).order_by(name, M.User.id).offset(cursor).limit(PAGE)).all()
    mine = set(db.scalars(select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == "follow", M.Edge.target.in_([p.id for p in page])))) if page else set()
    return {"items": [{**{k: v for k, v in user_json(p).items() if k in ("id", "handle", "name", "hue", "avatar", "verified")}, "following": p.id in mine, "me": p.id == u.id} for p in page], "total": total,
            "next": cursor + PAGE if cursor + PAGE < total else None}

@router.get("/users/{uid}/followers")
def followers(uid: str, cursor: int = Query(0, ge=0), q: str = Query("", max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return _list(uid, "followers", cursor, q, u, db)

@router.get("/users/{uid}/following")
def following(uid: str, cursor: int = Query(0, ge=0), q: str = Query("", max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return _list(uid, "following", cursor, q, u, db)


@router.get("/me/followers-count")
def my_followers_count(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """R72 (LiveRoom liveNewFollowers): one number, so a live host's phone needn't load their Drops to read it."""
    return {"followers": number(db, u.id, "followers", u.id)}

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
