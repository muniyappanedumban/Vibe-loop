"""Photo Maker themes (owner yes 14 Dec 2026), OFF (photoMaker). The phone makes every picture from the person's own photo; the photo never comes here.
Free ones a day, price and plans are the Design maker's rules (maker.py, tool "photo"). This file holds only what staff choose: which themes show, their order
and names, and a list of ready quotes the staff wrote themselves."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .maker import _need, status
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["maker"])
WRITE = perm("config")      # named here so the static guard check sees it (test_staff_access)
THEMES = {"comic": "Comic", "sketchbook": "Sketchbook", "sketch": "Pencil sketch", "coloursketch": "Colour sketch", "paint": "Painting", "film": "Film still", "quote": "Quote", "poster": "Poster",
          "festival": "Festival card", "birthday": "Birthday card", "number": "Birthday number", "photo": "Photo with words"}      # the app draws these (mobile lib/photoLooks.ts); a test checks both lists match

def themes(db: Session) -> list[dict]:
    """Every theme in the staff's order. A new one the staff haven't seen yet goes last and shows."""
    r = db.get(M.KV, ("settings", "photoThemes")); v = r.value if r is not None and isinstance(r.value, dict) else {}
    rows = [x for x in v.get("themes") or [] if isinstance(x, dict) and x.get("key") in THEMES]; have = {x["key"] for x in rows}
    return [{"key": x["key"], "name": x.get("name") or THEMES[x["key"]], "on": x.get("on") is not False} for x in rows] + [{"key": k, "name": n, "on": True} for k, n in THEMES.items() if k not in have]

def quotes(db: Session) -> list[str]:
    r = db.get(M.KV, ("settings", "photoThemes")); v = r.value if r is not None and isinstance(r.value, dict) else {}; return [q for q in v.get("quotes") or [] if isinstance(q, str)]

@router.get("/maker/photo")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    _need(db, u, "photo"); return {"video": feature(db, u, "photoVideo"), "status": status(db, u, "photo", M.now_ms()), "themes": [{"key": t["key"], "name": t["name"]} for t in themes(db) if t["on"] and (t["key"] != "number" or feature(db, u, "birthdayNumber") is True)], "quotes": quotes(db)}

class ThemeIn(BaseModel): key: str = Field(max_length=20); name: str = Field(min_length=2, max_length=30); on: bool = True
class PhotoIn(BaseModel): themes: list[ThemeIn] = Field(max_length=40); quotes: list[str] = Field(default_factory=list, max_length=100)

def _view(db: Session) -> dict: return {"themes": themes(db), "quotes": quotes(db)}

@router.get("/admin/maker/photo")
def admin_get(a: M.User = Depends(WRITE), db: Session = Depends(get_db)): return _view(db)

@router.put("/admin/maker/photo")
def admin_put(b: PhotoIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    if any(t.key not in THEMES for t in b.themes) or len({t.key for t in b.themes}) != len(b.themes): raise HTTPException(422, "Unknown or repeated theme")
    q = [x for x in dict.fromkeys(" ".join(q.split()) for q in b.quotes) if x]
    if any(len(x) > 90 for x in q): raise HTTPException(422, "A quote can have up to 90 letters")
    db.merge(M.KV(ns="settings", key="photoThemes", value={"themes": [t.model_dump() for t in b.themes], "quotes": q})); audit(db, a.handle, "maker.photo", f"{sum(t.on for t in b.themes)} themes shown, {len(q)} quotes"); db.commit(); return _view(db)
