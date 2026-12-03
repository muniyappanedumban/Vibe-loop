"""Saved searches (ONE LIST 923): a person pins a search (words or #tag, Glow or Hush) to run again later. Kept in the
person's own `social` JSON (no new table, no migration), at most MAX per module, newest first. Admin switch
features.savedSearches (default OFF, like every new feature). Only the owner ever reads or changes their list."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import InvalidRequestError
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user
from .routes_search2 import norm

router = APIRouter(tags=["search"])
MAX = 20

def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "savedSearches"): raise HTTPException(403, "Saved searches are turned off")

def _all(u: M.User) -> dict:
    """Junk-safe read (test_user_json): only well-formed {q: str, at: int} items of known modules survive."""
    v = (u.social or {}).get("savedSearches") if isinstance(u.social, dict) else None
    if not isinstance(v, dict): return {}
    ok = lambda x: isinstance(x, dict) and isinstance(x.get("q"), str) and isinstance(x.get("at"), int) and not isinstance(x.get("at"), bool)
    return {m: [x for x in v[m] if ok(x)][:MAX] for m in ("glow", "hush") if isinstance(v.get(m), list)}

def _fresh_social(db: Session, u: M.User):
    """SS1: users.social is one JSON written whole. Lock the row and read it anew before changing savedSearches, so a
    privacy/feedDial/adPrefs change made meanwhile (another phone) is never put back."""
    db.flush()
    try: db.refresh(u, attribute_names=["social"], with_for_update={"key_share": True})
    except InvalidRequestError: db.rollback(); raise HTTPException(401, "This account has been deleted")

def _write(db: Session, u: M.User, allm: dict):
    from .private_account import fresh; fresh(db, u)   # social is one JSON: the rest of it read anew under the lock, so an older copy puts nothing back (profile_lock)
    u.social = {**(u.social if isinstance(u.social, dict) else {}), "savedSearches": allm}; db.commit()

class SaveIn(BaseModel):
    q: str = Field(min_length=1, max_length=60)
    module: Literal["glow", "hush"] = "glow"

@router.get("/me/saved-searches")
def list_saved(module: Literal["glow", "hush"] = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); return {"items": _all(u).get(module, []), "max": MAX}

@router.post("/me/saved-searches")
def save(b: SaveIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); q = norm(b.q)
    if not q: raise HTTPException(400, "Empty search")
    _fresh_social(db, u); allm = _all(u); cur = [x for x in allm.get(b.module, []) if x.get("q") != q]  # saving again moves it to the top
    if len(cur) >= MAX: raise HTTPException(409, f"You can save up to {MAX} searches")
    allm = {**allm, b.module: [{"q": q, "at": M.now_ms()}, *cur]}
    _write(db, u, allm)
    return {"items": allm[b.module], "max": MAX}

@router.delete("/me/saved-searches")
def remove(q: str = Query(..., min_length=1, max_length=60), module: Literal["glow", "hush"] = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); nq = norm(q); _fresh_social(db, u); allm = _all(u)
    allm = {**allm, module: [x for x in allm.get(module, []) if x.get("q") != nq]}
    _write(db, u, allm)
    return {"items": allm[module], "max": MAX}
