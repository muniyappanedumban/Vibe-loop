"""V2 F003 LoopTrail (glow.trails → features.loopTrails) and F011 Skill Journey (glow.skills → features.skillJourney),
one model: an ordered list of the owner's public Drops (kind trail | skill), with per-viewer resume and completion
(vlq #349). Skill journeys track progress only — never a certificate or accreditation (owner row F011).

  POST /trails {kind, title, about, category?, items:[postId], visibility: public|unlisted}   owner's own public Drops
  PUT  /trails/{id}  DELETE /trails/{id} (archived; progress kept)
  GET  /trails?kind=&ownerId=        GET /trails/{id}   (items + my progress: position, done, completed)
  POST /trails/{id}/progress {postId, position?}       mark a step seen; completes when the rule is met
  GET  /me/trails?kind=               what I started (resume list)
Admin (config): limits in KV glow/trails {maxItems, minItems, completeRule: all|percent, percent, skillCategories}.
OFF → new trails and new progress are refused; existing progress is kept (owner rows F003/F011).
"""
from typing import Literal
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, Index, JSON, select
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .security import current_user, audit
from .perms import perm

router = APIRouter(tags=["glow-trails"])
STAFF = perm("config")
FLAG = {"trail": "loopTrails", "skill": "skillJourney"}
DEFAULTS = {"minItems": 2, "maxItems": 30, "completeRule": "all", "percent": 80,
            "skillCategories": ["Cooking", "Coding", "Music", "Language", "Fitness", "Art", "Finance", "Photography"]}


class GlowTrail(Base):
    __tablename__ = "glow_trails"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("trl"))
    kind: Mapped[str] = mapped_column(String(6)); owner_id: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(80)); about: Mapped[str] = mapped_column(String(300), default=""); category: Mapped[str] = mapped_column(String(30), default="")
    items: Mapped[list] = mapped_column(JSON, default=list); visibility: Mapped[str] = mapped_column(String(8), default="public")
    status: Mapped[str] = mapped_column(String(8), default="live")  # live | archived
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    __table_args__ = (Index("ix_glow_trails_owner", "owner_id", "kind"),)   # = migration e7f9b1d3c5a8

class GlowTrailProgress(Base):
    __tablename__ = "glow_trail_progress"
    trail_id: Mapped[str] = mapped_column(String(40), primary_key=True); user_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    done: Mapped[list] = mapped_column(JSON, default=list); position: Mapped[int] = mapped_column(Integer, default=0)
    completed_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


def limits(db: Session) -> dict:
    r = db.get(M.KV, ("glow", "trails")); return {**DEFAULTS, **((r.value if r else None) or {})}

def _on(db: Session, u: M.User, kind: str):
    from .realtime import feature
    if kind not in FLAG: raise HTTPException(404, "Not found")
    if not (feature(db, u, "loopTrails") if kind == "trail" else feature(db, u, "skillJourney")):  # literals: test_switches_closed reads them (FLAG maps the same)
        raise HTTPException(403, "Not enabled")

def _is_on(db: Session, u: M.User, kind: str) -> bool:
    try: _on(db, u, kind); return True
    except HTTPException: return False

def _complete(lim: dict, done: int, total: int) -> bool:
    if not total: return False
    return done >= total if lim["completeRule"] == "all" else done * 100 >= total * int(lim["percent"])

_NOPE = object()
def tj(db: Session, t: GlowTrail, me: M.User, full: bool = False, prog: dict | None = None) -> dict:
    o = db.get(M.User, t.owner_id); pr = prog.get(t.id) if prog is not None else db.get(GlowTrailProgress, (t.id, me.id))
    d = {"id": t.id, "kind": t.kind, "title": t.title, "about": t.about, "category": t.category, "visibility": t.visibility, "status": t.status,
         "count": len(t.items), "owner": {"id": o.id, "handle": o.handle, "name": o.name} if o else None, "mine": t.owner_id == me.id,
         "progress": {"position": pr.position, "done": len(pr.done), "completed": pr.completed_at is not None} if pr else None,
         "note": "Progress only — not a certificate" if t.kind == "skill" else None}
    if full:
        from .glow_visible import Viewer
        from .serial import posts_json
        V = Viewer(db, me); ps = [p for p in (db.get(M.Post, i) for i in t.items) if V.post(p)]
        d["items"] = posts_json(db, ps, me); d["doneIds"] = pr.done if pr else []
    return d


class TrailIn(BaseModel):
    kind: Literal["trail", "skill"]; title: str = Field(default="", max_length=80); about: str = Field(default="", max_length=300)
    category: str = Field(default="", max_length=30); items: list[str] = Field(max_length=200); visibility: Literal["public", "unlisted"] = "public"

def _check(db: Session, u: M.User, b: TrailIn) -> list[str]:
    lim = limits(db); ids = list(dict.fromkeys(b.items))
    if not lim["minItems"] <= len(ids) <= lim["maxItems"]: raise HTTPException(400, f"A {b.kind} has {lim['minItems']}–{lim['maxItems']} Drops")
    for i in ids:
        p = db.get(M.Post, i)
        if not p or p.author_id != u.id or p.hidden or p.audience != "public": raise HTTPException(400, "Use your own public Drops")
    if b.kind == "skill" and b.category not in lim["skillCategories"]: raise HTTPException(400, f"Pick a category: {', '.join(lim['skillCategories'])}")
    return ids

@router.post("/trails")
def create(b: TrailIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, b.kind); ids = _check(db, u, b)
    t = GlowTrail(kind=b.kind, owner_id=u.id, title=b.title.strip() or ("My skill journey" if b.kind == "skill" else "My trail"), about=b.about.strip(), category=b.category, items=ids, visibility=b.visibility)
    db.add(t); db.commit(); return tj(db, t, u, True)

def _trail(db: Session, tid: str, u: M.User) -> GlowTrail:
    t = db.get(GlowTrail, tid)
    if not t or (t.status == "archived" and t.owner_id != u.id and not db.get(GlowTrailProgress, (tid, u.id))): raise HTTPException(404, "Not found")
    from .glow_visible import Viewer
    if not Viewer(db, u).person(t.owner_id): raise HTTPException(404, "Not found")
    return t

@router.put("/trails/{tid}")
def edit(tid: str, b: TrailIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t = _trail(db, tid, u)
    if t.owner_id != u.id: raise HTTPException(403, "Not yours")
    _on(db, u, t.kind); t.items = _check(db, u, b); t.title, t.about, t.category, t.visibility = b.title.strip() or t.title, b.about.strip(), b.category, b.visibility
    db.commit(); return tj(db, t, u, True)

@router.delete("/trails/{tid}")
def archive(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t = _trail(db, tid, u)
    if t.owner_id != u.id: raise HTTPException(403, "Not yours")
    t.status = "archived"; db.commit(); return {"ok": True}

@router.get("/trails")
def list_trails(kind: Literal["trail", "skill"], ownerId: str | None = Query(None, max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    q = select(GlowTrail).where(GlowTrail.kind == kind, GlowTrail.status == "live")
    from .glow_visible import Viewer
    V = Viewer(db, u); q = q.where(V.authors(GlowTrail.owner_id))
    if ownerId: q = q.where(GlowTrail.owner_id == ownerId)
    if not _is_on(db, u, kind): ownerId = u.id; q = q.where(GlowTrail.owner_id == u.id)     # OFF: only the owner keeps read
    if ownerId != u.id: q = q.where(GlowTrail.visibility == "public")   # unlisted: by its link only
    rows = list(db.scalars(q.order_by(GlowTrail.at.desc()).limit(100)))
    V.warm([t.owner_id for t in rows])
    prog = {p.trail_id: p for p in db.scalars(select(GlowTrailProgress).where(GlowTrailProgress.trail_id.in_([t.id for t in rows] or [""]), GlowTrailProgress.user_id == u.id))}
    return [tj(db, t, u, prog=prog) for t in rows if V.person(t.owner_id)]

@router.get("/trails/{tid}")
def get_trail(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t = _trail(db, tid, u)
    if t.owner_id != u.id: _on(db, u, t.kind)          # OFF: only the owner keeps read
    return tj(db, t, u, True)

class StepIn(BaseModel): postId: str = Field(max_length=40); position: int | None = Field(default=None, ge=0, le=500)

@router.post("/trails/{tid}/progress")
def progress(tid: str, b: StepIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t = _trail(db, tid, u); _on(db, u, t.kind)
    if b.postId not in t.items: raise HTTPException(400, "That Drop isn't in this trail")
    pr = db.get(GlowTrailProgress, (t.id, u.id)) or GlowTrailProgress(trail_id=t.id, user_id=u.id, done=[])
    if pr not in db: db.add(pr)
    if b.postId not in pr.done: pr.done = [*pr.done, b.postId]
    pr.position = b.position if b.position is not None else t.items.index(b.postId); pr.at = M.now_ms()
    if pr.completed_at is None and _complete(limits(db), len(set(pr.done) & set(t.items)), len(t.items)): pr.completed_at = M.now_ms()
    db.commit(); return tj(db, t, u)

@router.get("/me/trails")
def mine(kind: Literal["trail", "skill"] | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(GlowTrailProgress).where(GlowTrailProgress.user_id == u.id).order_by(GlowTrailProgress.at.desc()).limit(100)).all()
    from .glow_visible import Viewer
    out, V = [], Viewer(db, u)
    ts = {t.id: t for t in db.scalars(select(GlowTrail).where(GlowTrail.id.in_([pr.trail_id for pr in rows] or [""])))}   # one query, not one per row
    V.warm([t.owner_id for t in ts.values()])
    for pr in rows:            # your own progress stays yours to see with the switch OFF (it is your data; the trail's steps stay closed)
        t = ts.get(pr.trail_id)
        if t and (not kind or t.kind == kind) and V.person(t.owner_id): out.append(tj(db, t, u, prog={pr.trail_id: pr}))
    return out

@router.get("/admin/glow/trails")
def admin_get(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return limits(db)

@router.put("/admin/glow/trails")
def admin_put(b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    cur = {**limits(db), **b}
    if set(b) - set(DEFAULTS): raise HTTPException(400, f"Settings: {', '.join(DEFAULTS)}")
    if not (1 <= int(cur["minItems"]) <= int(cur["maxItems"]) <= 200) or cur["completeRule"] not in ("all", "percent") or not 10 <= int(cur["percent"]) <= 100:
        raise HTTPException(400, "1 ≤ minItems ≤ maxItems ≤ 200; completeRule all|percent; percent 10–100")
    if not isinstance(cur["skillCategories"], list) or not 1 <= len(cur["skillCategories"]) <= 40 or any(not isinstance(x, str) or not 1 <= len(x) <= 30 for x in cur["skillCategories"]):
        raise HTTPException(400, "skillCategories: 1–40 names")
    db.merge(M.KV(ns="glow", key="trails", value=cur)); audit(db, a.handle, "glow.trails", str(cur)[:300]); db.commit(); return cur
