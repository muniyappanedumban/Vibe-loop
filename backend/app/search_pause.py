"""Search history can be paused, and staff see what many people look for (R114 port of search_ux.py, 7a0fdc288, on the search history there is: no new table).
PUT /me/search-prefs {historyPaused} (features.searchPause, OFF: 404): while paused nothing new is written down; what is there stays until it is cleared. A pause that was set holds, and can be ended, also
when the switch goes OFF again. GET /admin/search/top: Glow only, and only words that PEOPLE or more different people have in their history: what one person looks for is never shown to staff."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import current_user

router = APIRouter(tags=["search"])
BASE["features"].setdefault("searchPause", False); META["searchPause"] = ("social", "vibeloop2", "normal", [])
PEOPLE = 20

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

@router.get("/admin/search/top")
def top(days: int = Query(7, ge=1, le=90), a: M.User = Depends(perm("analytics")), db: Session = Depends(get_db)):
    from .routes_search2 import SearchHistory as H
    n = func.count(H.user_id); rows = db.execute(select(H.q, n).where(H.module == "glow", H.at >= M.now_ms() - days * 86_400_000).group_by(H.q).having(n >= PEOPLE).order_by(n.desc(), H.q).limit(100)).all()
    return {"days": days, "atLeast": PEOPLE, "items": [{"q": q, "people": c} for q, c in rows]}
