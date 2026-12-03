"""AD7: the moods people can give a Drop and filter the feed by. GET /app-config → moods: [names], in this order.

  GET /admin/moods → {items, first}      PUT /admin/moods {items, was, reason}     `was` = the list the page showed: 409 when somebody changed it since
A mood taken off the list can't be chosen any more; Drops that have it keep it."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm
from .security import audit

router = APIRouter(tags=["moods"])
FIRST = ["Happy", "Funny", "Inspiring", "Relaxing", "Emotional"]      # the app's own list: Studio.tsx and Social.tsx

def moods(db: Session) -> list[str]:
    r = db.get(M.KV, ("appcfg", "moods")); v = r.value.get("items") if r and isinstance(r.value, dict) else None
    return v if isinstance(v, list) and v and all(isinstance(x, str) for x in v) else list(FIRST)

class MoodsIn(BaseModel):
    items: list[str] = Field(min_length=2, max_length=20); was: list[str] = Field(max_length=20); reason: str = Field(min_length=3, max_length=300)

@router.get("/admin/moods")
def get_moods(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)): return {"items": moods(db), "first": FIRST}

@router.put("/admin/moods")
def put_moods(b: MoodsIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    if db.get_bind().dialect.name == "postgresql": db.execute(text("SELECT pg_advisory_xact_lock(hashtext('moods'))"))      # one save at a time
    db.expire_all(); now = moods(db); new = [" ".join(x.split()) for x in b.items]
    if b.was != now: raise HTTPException(409, "Somebody changed the list. Load it again")
    if any(not 2 <= len(x) <= 20 or not all(c.isalpha() or c in " -'" or "ऀ" <= c <= "ൿ" for c in x) for x in new): raise HTTPException(422, "A mood is 2 to 20 letters")
    if len({x.lower() for x in new}) != len(new): raise HTTPException(422, "Each mood once")
    db.merge(M.KV(ns="appcfg", key="moods", value={"items": new})); audit(db, a.handle, "moods.set", f"{', '.join(now)} → {', '.join(new)} ({b.reason})"[:900]); db.commit()
    return {"items": new, "first": FIRST}
