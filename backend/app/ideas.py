"""An idea board: people suggest features and vote, staff say what happens (R114 port of 767477828; features.ideas, OFF). Nobody but staff sees whose idea it is.
KV idea/<id> = {by, title, body, app, status, note, at, votes}; idea_vote/<id>:<person>. Screenshots aren't ported: support tickets take them."""
import secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .job_board import _clean
from .kvutil import kv_ms
from .perms import perm
from .realtime import feature
from .security import audit, current_user

router = APIRouter(tags=["feedback"])
BASE["features"].setdefault("ideas", False); META["ideas"] = ("core", "vibeloop2", "normal", [])
NS, VOTE, PER_DAY, DAY = "idea", "idea_vote", 5, 86_400_000
OPEN = ("open", "planned", "in_progress")      # still voted on
SAYS = {"open": "is open again", "planned": "is planned", "in_progress": "is being built", "done": "is live", "declined": "won't be built", "hidden": "isn't shown"}

def on(u: M.User = Depends(current_user), db: Session = Depends(get_db)) -> M.User:
    if not feature(db, u, "ideas"): raise HTTPException(404, "Not available")
    return u

def held(db: Session, iid: str) -> M.KV:
    r = db.get(M.KV, (NS, iid), with_for_update=True, populate_existing=True)
    if not r: raise HTTPException(404, "No such idea")
    return r

def cards(db: Session, u: M.User, rows: list[M.KV]) -> list[dict]:
    mine = set(db.scalars(select(M.KV.key).where(M.KV.ns == VOTE, M.KV.key.in_([f"{r.key}:{u.id}" for r in rows]))))
    return [{"id": r.key, **{k: r.value.get(k) for k in ("title", "body", "app", "status", "note", "at", "votes")}, "voted": f"{r.key}:{u.id}" in mine, "mine": r.value.get("by") == u.id} for r in rows]

class IdeaIn(BaseModel):
    title: str = Field(min_length=5, max_length=120); body: str = Field(default="", max_length=2000); app: Literal["glow", "hush", "both"] = "both"

@router.post("/ideas")
def add(b: IdeaIn, u: M.User = Depends(on), db: Session = Depends(get_db)):
    from .routes_trust import assert_not_restricted; assert_not_restricted(u); _clean(f"{b.title}\n{b.body}"); db.get(M.User, u.id, with_for_update=True)      # two at once: one after the other
    if (db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == NS, M.KV.value["by"].as_string() == u.id, kv_ms("at") > M.now_ms() - DAY)) or 0) >= PER_DAY: raise HTTPException(429, f"Up to {PER_DAY} ideas a day")
    r = M.KV(ns=NS, key="idea_" + secrets.token_hex(6), value={"by": u.id, "title": " ".join(b.title.split()), "body": b.body.strip(), "app": b.app, "status": "open", "note": "", "at": M.now_ms(), "votes": 0})
    db.add(r); db.commit(); return cards(db, u, [r])[0]

@router.get("/ideas")
def board(sort: Literal["top", "new"] = "top", status: Literal["open", "planned", "in_progress", "done", "declined"] | None = None, mine: bool = False,
          offset: int = Query(0, ge=0, le=5000), limit: int = Query(30, ge=1, le=50), u: M.User = Depends(on), db: Session = Depends(get_db)):
    """mine: also what isn't shown to others any more."""
    S = M.KV.value["status"].as_string(); w = [M.KV.ns == NS, M.KV.value["by"].as_string() == u.id if mine else S != "hidden"]
    if status: w.append(S == status)
    rows = db.scalars(select(M.KV).where(*w).order_by(kv_ms("votes" if sort == "top" else "at").desc(), M.KV.key).offset(offset).limit(limit + 1)).all()
    return {"items": cards(db, u, rows[:limit]), "next": offset + limit if len(rows) > limit else None}

@router.post("/ideas/{iid}/vote")
def vote(iid: str, u: M.User = Depends(on), db: Session = Depends(get_db)):
    """Once more takes it back."""
    r = held(db, iid)
    if r.value["status"] not in OPEN: raise HTTPException(409, "This idea isn't voted on any more")
    v = db.get(M.KV, (VOTE, f"{iid}:{u.id}")); db.delete(v) if v else db.add(M.KV(ns=VOTE, key=f"{iid}:{u.id}", value={}))
    r.value = {**r.value, "votes": max(0, r.value["votes"] + (-1 if v else 1))}; db.commit(); return cards(db, u, [r])[0]

@router.get("/admin/ideas")
def admin_list(offset: int = Query(0, ge=0), a: M.User = Depends(perm("support")), db: Session = Depends(get_db)):
    rows = db.scalars(select(M.KV).where(M.KV.ns == NS).order_by(kv_ms("votes").desc(), M.KV.key).offset(offset).limit(100)).all()
    who = dict(db.execute(select(M.User.id, M.User.handle).where(M.User.id.in_([r.value.get("by") for r in rows]))).all())
    return {"items": [{**c, "author": who.get(r.value.get("by"))} for c, r in zip(cards(db, a, rows), rows)]}

class StatusIn(BaseModel):
    status: Literal["open", "planned", "in_progress", "done", "declined", "hidden"]; note: str = Field(default="", max_length=500)

@router.post("/admin/ideas/{iid}/status")
def set_status(iid: str, b: StatusIn, a: M.User = Depends(perm("support")), db: Session = Depends(get_db)):
    r = held(db, iid); was = r.value["status"]; r.value = {**r.value, "status": b.status, "note": b.note.strip()}
    if was != b.status: db.add(M.Notice(user_id=r.value["by"], kind="system", title=f"Your idea {SAYS[b.status]}", body=(b.note.strip() or r.value["title"])[:200]))
    audit(db, a.handle, "idea.status", f"{iid} {b.status}"); db.commit(); return cards(db, a, [r])[0]

class MergeIn(BaseModel): into: str = Field(min_length=3, max_length=40)

@router.post("/admin/ideas/{iid}/merge")
def merge(iid: str, b: MergeIn, a: M.User = Depends(perm("support")), db: Session = Depends(get_db)):
    """The same idea twice: its votes move, one for each person, and it goes."""
    if iid == b.into: raise HTTPException(400, "Pick a different idea")
    rows = {i: held(db, i) for i in sorted((iid, b.into))}; src, dst = rows[iid], rows[b.into]      # one order for two merges at once
    voters = lambda i: {k.split(":", 1)[1] for k in db.scalars(select(M.KV.key).where(M.KV.ns == VOTE, M.KV.key.startswith(i + ":", autoescape=True)))}      # noqa: E731
    new = voters(iid) - voters(b.into); db.add_all([M.KV(ns=VOTE, key=f"{b.into}:{p}", value={}) for p in new])
    db.execute(delete(M.KV).where(M.KV.ns == VOTE, M.KV.key.startswith(iid + ":", autoescape=True)).execution_options(synchronize_session=False))
    dst.value = {**dst.value, "votes": dst.value["votes"] + len(new)}
    db.add(M.Notice(user_id=src.value["by"], kind="system", title="Your idea was combined with a similar one", body=dst.value["title"][:200]))
    db.delete(src); audit(db, a.handle, "idea.merge", f"{iid} into {b.into}"); db.commit(); return cards(db, a, [dst])[0]
