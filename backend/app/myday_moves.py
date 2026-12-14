"""My Day: workouts and yoga texts (contract 5 in .coord/DAILY_LIFE_14DEC.md; switches myDayWorkouts and myDayYoga, OFF, registered in my_day.py).
Same road as recipes: our own words, hidden until a named person (a trainer, a yoga teacher) has checked them AND staff showed them; any edit
takes the check away. What a person did is never sent here: it stays on their phone.

  GET  /myday/moves/{workouts|yoga} · GET /myday/moves/{kind}/{slug}
  GET/PUT/DELETE /admin/myday/moves/{kind}[/{slug}] · POST …/check · POST …/publish · POST /admin/myday/moves/{kind}/drafts (adds ours, waiting for a check)"""
import json
from pathlib import Path
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .kvutil import kv_lock
from .my_day import CLAIM, SLUG, CheckIn, PublishIn, checked_only, need
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["my-day"])
CONTENT = perm("content")
Kind = Literal["workouts", "yoga"]
NS = {"workouts": "myday_workout", "yoga": "myday_yoga"}
LEVELS = ("easy", "medium", "hard")
DRAFTS = Path(__file__).parent / "data" / "myday_moves.json"


class Step(BaseModel):
    name: str = Field(min_length=2, max_length=60); how: str = Field(min_length=4, max_length=300); seconds: int = Field(ge=10, le=900)

class MoveIn(BaseModel):
    title: str = Field(min_length=2, max_length=80); level: Literal["easy", "medium", "hard"]; seated: bool = False
    care: str = Field(min_length=10, max_length=300)       # who should leave this out, or ask a doctor first: always there
    steps: list[Step] = Field(min_length=1, max_length=30)


def _all(db: Session, kind: str) -> list[dict]:
    rows = (r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS[kind])) if isinstance(r.value, dict) and r.value.get("slug"))
    return sorted(rows, key=lambda x: (LEVELS.index(x["level"]), x["title"].lower()))

def _shown(x: dict, full: bool) -> dict:
    out = {k: x[k] for k in ("slug", "title", "level", "seated", "care")} | {"minutes": max(1, round(sum(s["seconds"] for s in x["steps"]) / 60)), "parts": len(x["steps"]),
          "checkedBy": {"name": x["checkedBy"]["name"], "role": x["checkedBy"].get("role", "")}}
    return out | ({"steps": x["steps"]} if full else {})


@router.get("/myday/moves/{kind}")
def moves(kind: Kind, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, kind)
    return {"items": [_shown(x, False) for x in checked_only(_all(db, kind))]}

@router.get("/myday/moves/{kind}/{slug}")
def one(kind: Kind, slug: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, kind)
    r = db.get(M.KV, (NS[kind], slug)) if SLUG.match(slug) else None
    if not r or not checked_only([r.value]): raise HTTPException(404, "Not found")
    return _shown(r.value, True)


@router.get("/admin/myday/moves/{kind}")
def admin_list(kind: Kind, a: M.User = Depends(CONTENT), db: Session = Depends(get_db)): return {"items": _all(db, kind), "levels": LEVELS}

@router.put("/admin/myday/moves/{kind}/{slug}")
def put(kind: Kind, slug: str, b: MoveIn, a: M.User = Depends(CONTENT), db: Session = Depends(get_db)):
    if not SLUG.match(slug): raise HTTPException(400, "The short name: small letters, numbers and dashes, 3 to 60 long")
    if m := CLAIM.search(" ".join([b.title, *(f"{s.name} {s.how}" for s in b.steps)])): raise HTTPException(400, f"This may not make a health claim (“{m.group(0)}”). Say how to do it")
    r = kv_lock(db, NS[kind], slug); old = dict(r.value or {})
    r.value = {**b.model_dump(), "slug": slug, "author": old.get("author") or a.handle, "editedBy": a.handle, "updatedAt": M.now_ms(), "checkedBy": None, "published": bool(old.get("published"))}
    audit(db, a.handle, f"myday.{kind}.save", slug); db.commit()
    return r.value

@router.post("/admin/myday/moves/{kind}/drafts")
def add_drafts(kind: Kind, a: M.User = Depends(CONTENT), db: Session = Depends(get_db)):
    """Our own first texts. Only those that aren't there yet, and hidden like any other until checked."""
    n = 0
    for x in json.loads(DRAFTS.read_text("utf-8"))[kind]:
        slug = x["slug"]; b = MoveIn(**{k: v for k, v in x.items() if k != "slug"}); r = kv_lock(db, NS[kind], slug)
        if (r.value or {}).get("slug"): continue
        r.value = {**b.model_dump(), "slug": slug, "author": "LoopVib", "editedBy": "LoopVib", "updatedAt": M.now_ms(), "checkedBy": None, "published": False}; n += 1
    audit(db, a.handle, f"myday.{kind}.drafts", str(n)); db.commit()
    return {"added": n}

def _row(db: Session, kind: str, slug: str) -> M.KV:
    r = db.get(M.KV, (NS[kind], slug), with_for_update=True)
    if not r or not (r.value or {}).get("slug"): raise HTTPException(404, "Not found")
    return r

@router.post("/admin/myday/moves/{kind}/{slug}/check")
def check(kind: Kind, slug: str, b: CheckIn, a: M.User = Depends(CONTENT), db: Session = Depends(get_db)):
    r = _row(db, kind, slug)
    if r.value.get("editedBy") == a.handle: raise HTTPException(409, "Somebody other than the person who last changed it must record the check")
    r.value = {**r.value, "checkedBy": {"name": b.name.strip(), "role": b.role.strip(), "by": a.handle, "at": M.now_ms()}}
    audit(db, a.handle, f"myday.{kind}.check", f"{slug} by {b.name.strip()} ({b.role.strip()})"[:300]); db.commit()
    return r.value

@router.post("/admin/myday/moves/{kind}/{slug}/publish")
def publish(kind: Kind, slug: str, b: PublishIn, a: M.User = Depends(CONTENT), db: Session = Depends(get_db)):
    r = _row(db, kind, slug)
    if b.on and not (r.value.get("checkedBy") or {}).get("name"): raise HTTPException(409, "A named person must check it first")
    r.value = {**r.value, "published": b.on}; audit(db, a.handle, f"myday.{kind}.publish", f"{slug} {b.on}"); db.commit()
    return r.value

@router.delete("/admin/myday/moves/{kind}/{slug}")
def delete(kind: Kind, slug: str, a: M.User = Depends(CONTENT), db: Session = Depends(get_db)):
    r = _row(db, kind, slug)
    if r.value.get("published"): raise HTTPException(409, "Take it off first, then delete")
    db.delete(r); audit(db, a.handle, f"myday.{kind}.delete", slug); db.commit()
    return {"deleted": slug}
