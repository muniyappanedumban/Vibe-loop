"""Festival savings goal (owner yes 21 Dec, idea 4 via vibeloop4; features.festivalSavings OFF, per person and per state).
A tracker only: the person writes a goal (a festival and an amount) and what they have put aside in their OWN bank. LoopVib holds,
moves and checks no money; every number is the person's own word and only they see it. Kept in KV savings/<user id>.

  GET  /me/savings-goals
  POST /me/savings-goals            {name, festival?, target, by?}     up to 10 goals
  PUT  /me/savings-goals/{gid}      {saved}                            what they say they have put aside so far
  DELETE /me/savings-goals/{gid}"""
import secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .realtime import feature
from .security import current_user

router = APIRouter(tags=["savings-goal"])
BASE["features"].setdefault("festivalSavings", False); META["festivalSavings"] = ("core", "vibeloop4", "normal", [])
NS, MOST = "savings", 10


def _on(db: Session, u: M.User) -> None:
    if feature(db, u, "festivalSavings") is not True: raise HTTPException(404, "Not available")


def _out(items: list) -> dict:
    return {"items": [{**g, "left": max(0, g["target"] - g["saved"]), "pct": min(100, g["saved"] * 100 // g["target"])} for g in items],
            "note": "Your own record. The money stays in your bank; LoopVib does not hold or check it."}


@router.get("/me/savings-goals")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); r = db.get(M.KV, (NS, u.id))
    return _out(((r.value if r else None) or {}).get("items", []))


class GoalIn(BaseModel):
    name: str = Field(min_length=2, max_length=60); festival: str = Field("", max_length=60)
    target: int = Field(ge=100, le=100_000_000); by: str = Field("", pattern=r"^(\d{4}-\d{2}-\d{2})?$")      # paise; an optional date


@router.post("/me/savings-goals")
def add(b: GoalIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); r = kv_lock(db, NS, u.id, {"items": []}); items = list((r.value or {}).get("items", []))
    if len(items) >= MOST: raise HTTPException(400, f"Up to {MOST} goals")
    items.append({"id": "sg_" + secrets.token_hex(5), "name": b.name.strip(), "festival": b.festival.strip(), "target": b.target, "by": b.by, "saved": 0, "at": M.now_ms()})
    r.value = {"items": items}; db.commit()
    return _out(items)


class SavedIn(BaseModel): saved: int = Field(ge=0, le=100_000_000)


@router.put("/me/savings-goals/{gid}")
def saved(gid: str, b: SavedIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); r = kv_lock(db, NS, u.id, {"items": []}); items = [dict(g) for g in (r.value or {}).get("items", [])]
    g = next((x for x in items if x["id"] == gid), None)
    if not g: raise HTTPException(404, "Not found")
    g["saved"] = b.saved; r.value = {"items": items}; db.commit()
    return _out(items)


@router.delete("/me/savings-goals/{gid}")
def remove(gid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); r = kv_lock(db, NS, u.id, {"items": []}); items = [g for g in (r.value or {}).get("items", []) if g["id"] != gid]
    r.value = {"items": items}; db.commit()
    return _out(items)
