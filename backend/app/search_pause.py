"""Search history can be paused, and staff see what many people look for (R114 port of search_ux.py, 7a0fdc288, on the search history there is: no new table).
PUT /me/search-prefs {historyPaused} (features.searchPause, OFF: 404): while paused nothing new is written down; what is there stays until it is cleared. A pause that was set holds, and can be ended, also
when the switch goes OFF again. GET /admin/search/top (features.searchTop, OFF: 404): Glow only, and only words that PEOPLE or more different people have in their history. Nothing that could point at one person: no @, no long numbers,
no name, handle or short ID of an account that isn't verified, also not inside a longer search. The list is kept for ten minutes.
BEFORE IT GOES ON: the list can still hold a name that matches no account (a first name, a nickname, somebody who isn't on VibeLoop)."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .cache import cache
from .config_resolver import BASE, resolve
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import current_user

router = APIRouter(tags=["search"])
BASE["features"].setdefault("searchPause", False); META["searchPause"] = ("social", "vibeloop2", "normal", [])
BASE["features"].setdefault("searchTop", False); META["searchTop"] = ("social", "vibeloop2", "normal", [])
PEOPLE = 50

def paused(u: M.User) -> bool: return ((u.settings or {}).get("search") or {}).get("historyPaused") is True

class PrefsIn(BaseModel): historyPaused: bool

@router.get("/me/search-prefs")
def get_prefs(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    return {"on": feature(db, u, "searchPause") is True, "historyPaused": paused(u)}

@router.put("/me/search-prefs")
def put_prefs(b: PrefsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh_settings
    from .realtime import feature
    if b.historyPaused and not feature(db, u, "searchPause"): raise HTTPException(404, "Not found")
    fresh_settings(db, u); s = u.settings or {}
    u.settings = {**s, "search": {**(s.get("search") or {}), "historyPaused": b.historyPaused}}; db.commit(); return {"historyPaused": b.historyPaused}

def phrases(q: str) -> set[str]:
    """Every run of words in it: a name is found also inside a longer search ("priya sharma class 10")."""
    w = q.split(); return {" ".join(w[i:j]) for i in range(len(w)) for j in range(i + 1, len(w) + 1)}

def _top(db: Session, days: int) -> list[dict]:
    from .routes_search2 import SearchHistory as H
    n = func.count(H.user_id); rows = db.execute(select(H.q, n).where(H.module == "glow", H.at >= M.now_ms() - days * 86_400_000).group_by(H.q).having(n >= PEOPLE).order_by(n.desc(), H.q).limit(300)).all()
    rows = [(q, c) for q, c in rows if "@" not in q and sum(x.isdigit() for x in q) < 5]
    words = sorted(set().union(*(phrases(q) for q, _ in rows))); private: set[str] = set(); U = M.User
    for i in range(0, len(words), 500):      # names, handles and short IDs of accounts that aren't verified
        part = words[i:i + 500]
        for c, vals in ((U.name, part), (U.handle, part + ["@" + x for x in part]), (U.short_id, part)):
            private |= {str(x).lstrip("@") for x in db.scalars(select(func.lower(c)).where(func.lower(c).in_(vals), U.verified.is_not(True)))}
    return [{"q": q, "people": c} for q, c in rows if not phrases(q) & private][:100]

@router.get("/admin/search/top")
def top(days: int = Query(7, ge=1, le=90), a: M.User = Depends(perm("analytics")), db: Session = Depends(get_db)):
    if resolve(db, None)["features"].get("searchTop") is not True: raise HTTPException(404, "Not found")
    return {"days": days, "atLeast": PEOPLE, "note": "A word can still be the name of somebody who has no account here.", "items": cache.get_or_set(f"search_top:{days}", 600, lambda: _top(db, days))}
