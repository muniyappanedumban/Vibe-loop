"""My Style (owner yes 14 Dec 2026), OFF (myStyle), adults only: good colours, a week's dress plan, hair ideas and sizes from a person's own photo.
The phone reads the photo and works everything out (mobile lib/styleCore.ts). The photo, skin group, face shape, height and weight never come here and
there is no mark for looks. This file gives only the staff's words: what to wear by season, by kind of place and by state, which months are hot, rainy,
cold or pleasant in each state, and which parts of the page show. Free ones a day, price and plans are the Design maker's rules (maker.py, tool "style")."""
import json
from pathlib import Path
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .adult import need_adult
from .db import get_db
from .geo_india import STATES
from .maker import _need, status
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["maker"])
WRITE = perm("config")      # named here so the static guard check sees it (test_staff_access)
START = json.loads((Path(__file__).parent / "data" / "style_texts.json").read_text())
PARTS = ("photo", "recolour", "sizes", "hair", "week", "season", "local")      # what the admin can hide one by one
STATE_NAMES = {c: n for c, n, *_ in STATES}
SEASON = {"h": "hot", "r": "rainy", "c": "cold", "m": "mild"}

def settings(db: Session) -> dict:
    """The staff's words over the first ones. A missing or broken part falls back."""
    r = db.get(M.KV, ("settings", "myStyle")); v = r.value if r is not None and isinstance(r.value, dict) else {}
    part = lambda k: v[k] if isinstance(v.get(k), dict) else {}
    return {"parts": {k: part("parts").get(k) is not False for k in PARTS},
            "seasons": {k: {**x, **part("seasons").get(k, {})} for k, x in START["seasons"].items()}, "places": {k: {**x, **part("places").get(k, {})} for k, x in START["places"].items()},
            "weekly": {"on": part("weekly").get("on") is not False, "day": part("weekly").get("day", 0), "hour": part("weekly").get("hour", 8)},
            "months": {**START["months"], **part("months")}, "local": {**START["local"], **part("local")}}

def season_of(s: dict, state: str, month: int) -> str: return SEASON[(s["months"].get(state) or s["months"]["IN"])[month - 1]]

def advice(db: Session, state: str, month: int, place: str = "daily") -> dict | None:
    """What to wear in a state, month and kind of place, in the staff's words. RAJI may answer from this; None when there is nothing to say."""
    s = settings(db)
    if place not in s["places"] or not 1 <= month <= 12 or not s["parts"]["season"]: return None
    k = season_of(s, state, month); a, p = s["seasons"][k], s["places"][place]; dress = s["local"].get(state) if s["parts"]["local"] else None
    return {"season": a["name"], "place": p["name"], "clothes": f'{a["wear"]} {p["wear"]}', "shoes": a["shoes"], "watch": p["watch"], "carry": a["carry"], "safety": p["safety"], "local": dress}

@router.get("/style")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "style"); need_adult(u, "My Style is for people of 18 or more"); return {"status": status(db, u, "style", M.now_ms()), "state": (u.profile or {}).get("state"), **settings(db)}

Line = Field(default="", max_length=220)
class SeasonIn(BaseModel): name: str = Field(min_length=2, max_length=30); wear: str = Line; shoes: str = Line; carry: str = Line
class PlaceIn(BaseModel): name: str = Field(min_length=2, max_length=30); wear: str = Line; watch: str = Line; safety: str = Line
class LocalIn(BaseModel): men: str = Line; women: str = Line
class WeeklyIn(BaseModel): on: bool = True; day: int = Field(0, ge=0, le=6); hour: int = Field(8, ge=6, le=21)      # day 0 is Monday; never at night
class StyleIn(BaseModel):
    weekly: WeeklyIn | None = None
    parts: dict[Literal["photo", "recolour", "sizes", "hair", "week", "season", "local"], bool] = Field(default_factory=dict)
    seasons: dict[Literal["hot", "rainy", "cold", "mild"], SeasonIn] = Field(default_factory=dict)
    places: dict[Literal["daily", "hill", "beach", "temple", "forest", "city", "wedding"], PlaceIn] = Field(default_factory=dict)
    months: dict[str, str] = Field(default_factory=dict, max_length=60); local: dict[str, LocalIn] = Field(default_factory=dict, max_length=60)

def _view(db: Session) -> dict: return {**settings(db), "states": [{"code": "IN", "name": "All India"}] + [{"code": c, "name": n} for c, n in sorted(STATE_NAMES.items(), key=lambda x: x[1])]}

@router.get("/admin/style")
def admin_get(a: M.User = Depends(WRITE), db: Session = Depends(get_db)): return _view(db)

@router.put("/admin/style")
def admin_put(b: StyleIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Only the parts sent change."""
    if any(k != "IN" and k not in STATE_NAMES for k in b.months) or any(k not in STATE_NAMES for k in b.local): raise HTTPException(422, "Unknown state")
    if any(len(m) != 12 or set(m) - set(SEASON) for m in b.months.values()): raise HTTPException(422, "Each state needs one season for each of the 12 months")
    from .kvutil import kv_lock
    r = kv_lock(db, "settings", "myStyle", {}); old = r.value if isinstance(r.value, dict) else {}; new = b.model_dump(exclude_none=True)
    r.value = {**old, **{k: {**(old.get(k) or {}), **new[k]} for k in new}}; audit(db, a.handle, "maker.style", ", ".join(f"{k}: {', '.join(new[k])}" for k in new if new[k])[:300] or "nothing"); db.commit(); return _view(db)
