"""FSI-6 · Search experience (spec §8 §9 §13): history controls, private mode, saved searches, trending searches,
search feedback, and the search log behind admin quality numbers.

User (per module):
  GET/PUT /me/search-prefs            {historyPaused, personalized}  — pause history; turn search-based personalization off
  GET/POST/DELETE /me/saved-searches  up to 20 {q, type, filters} per module
  GET /search/trending?module=        most-searched queries (last 24 h, by ≥3 different people, restricted words never)
  POST /search/feedback               {q, module, kind: wrong|missing|offensive|other, note}
Admin (analytics perm): GET /admin/search/stats?module=&days=  volume, zero-result rate, exact-match rate, p50/p95
  latency, top and zero-result queries; GET /admin/search/feedback.
Privacy: the log holds the normalised query, a per-day hash of the person (to count distinct searchers, not to identify
them), result counts and latency — never in private mode, and nothing for restricted words. Kept 90 days."""
import datetime as dt
import hashlib
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, Text, select, func
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .security import current_user, audit
from .perms import perm
from .config import JWT_SECRET

router = APIRouter()
ANA = perm("analytics")
KEEP_DAYS = 90


class SearchLog(Base):
    __tablename__ = "search_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    module: Mapped[str] = mapped_column(String(5), index=True); q: Mapped[str] = mapped_column(String(60), index=True)
    who: Mapped[str] = mapped_column(String(16)); results: Mapped[int] = mapped_column(Integer, default=0)
    exact: Mapped[int] = mapped_column(Integer, default=0); ms: Mapped[int] = mapped_column(Integer, default=0)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms, index=True)

class SearchFeedback(Base):
    __tablename__ = "search_feedback"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(40), index=True); module: Mapped[str] = mapped_column(String(5))
    q: Mapped[str] = mapped_column(String(60)); kind: Mapped[str] = mapped_column(String(10)); note: Mapped[str] = mapped_column(Text, default="")
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms, index=True)


def _who(uid: str) -> str:
    day = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    return hashlib.sha256(f"{JWT_SECRET}:search:{day}:{uid}".encode()).hexdigest()[:16]

def log(db: Session, u: M.User, out: dict, module: str, ms: int, private: bool):
    if private or out.get("restricted"): return
    db.add(SearchLog(module=module, q=out["normalized"], who=_who(u.id), results=len(out["results"]) + len(out["related"]),
                     exact=int(any(x["match"] == "exact" for x in out["results"])), ms=ms))

def prefs(u: M.User) -> dict:
    p = ((u.settings or {}).get("search") or {})
    return {"historyPaused": bool(p.get("historyPaused", False)), "personalized": bool(p.get("personalized", True))}

class PrefsIn(BaseModel): historyPaused: bool | None = None; personalized: bool | None = None

@router.get("/me/search-prefs")
def get_prefs(u: M.User = Depends(current_user)): return prefs(u)

@router.put("/me/search-prefs")
def put_prefs(b: PrefsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh_settings; fresh_settings(db, u)   # settings are one JSON written whole: read them anew first
    p = {**prefs(u), **b.model_dump(exclude_none=True)}
    u.settings = {**(u.settings or {}), "search": p}; db.commit(); return p

class SavedIn(BaseModel):
    module: Literal["glow", "hush"] = "glow"; q: str = Field(min_length=1, max_length=60)
    type: Literal["all", "people", "posts", "tags", "hoods", "loops"] = "all"; filters: dict = Field(default_factory=dict)

def _saved(u: M.User) -> list: return list(((u.settings or {}).get("savedSearches") or []))

@router.get("/me/saved-searches")
def list_saved(module: Literal["glow", "hush"] = "glow", u: M.User = Depends(current_user)):
    return [s for s in _saved(u) if s["module"] == module]

@router.post("/me/saved-searches")
def add_saved(b: SavedIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    allowed = {"verified", "following", "state", "since", "kind", "category", "sort"}
    if set(b.filters) - allowed: raise HTTPException(400, f"filters: {', '.join(sorted(allowed))}")
    from .private_account import fresh_settings; fresh_settings(db, u)   # settings are one JSON written whole: read them anew first
    cur = _saved(u)
    if sum(1 for s in cur if s["module"] == b.module) >= 20: raise HTTPException(400, "Up to 20 saved searches")
    item = {"id": M.nid("ss"), **b.model_dump(), "at": M.now_ms()}
    u.settings = {**(u.settings or {}), "savedSearches": cur + [item]}; db.commit(); return item

@router.delete("/me/saved-searches/{sid}")
def del_saved(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh_settings; fresh_settings(db, u)   # settings are one JSON written whole: read them anew first
    cur = _saved(u); new = [s for s in cur if s["id"] != sid]
    if len(new) == len(cur): raise HTTPException(404, "Not found")
    u.settings = {**(u.settings or {}), "savedSearches": new}; db.commit(); return {"ok": True}

@router.get("/search/trending")
def trending(module: Literal["glow", "hush"] = "glow", limit: int = Query(10, ge=1, le=30), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .search_v3 import restricted
    bad = restricted(db, module); since = M.now_ms() - 86_400_000
    rows = db.execute(select(SearchLog.q, func.count(func.distinct(SearchLog.who)).label("n")).where(SearchLog.module == module, SearchLog.at >= since, SearchLog.results > 0)
                      .group_by(SearchLog.q).having(func.count(func.distinct(SearchLog.who)) >= 3).order_by(func.count(func.distinct(SearchLog.who)).desc()).limit(limit * 2)).all()
    return [{"q": q, "people": n} for q, n in rows if not any(w in q for w in bad)][:limit]

class FeedbackIn(BaseModel):
    module: Literal["glow", "hush"] = "glow"; q: str = Field(min_length=1, max_length=60)
    kind: Literal["wrong", "missing", "offensive", "other"]; note: str = Field(default="", max_length=500)

@router.post("/search/feedback")
def feedback(b: FeedbackIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .ratelimit import enforce_write, client_ip  # noqa: F401
    n = db.scalar(select(func.count()).select_from(SearchFeedback).where(SearchFeedback.user_id == u.id, SearchFeedback.at >= M.now_ms() - 86_400_000)) or 0
    if n >= 20: raise HTTPException(429, "Thanks — that's plenty of feedback for today")
    from .search_v3 import n3
    db.add(SearchFeedback(user_id=u.id, module=b.module, q=n3(b.q), kind=b.kind, note=b.note.strip())); db.commit(); return {"ok": True}

@router.get("/admin/search/stats")
def stats(module: Literal["glow", "hush"] = "glow", days: int = Query(7, ge=1, le=90), a: M.User = Depends(ANA), db: Session = Depends(get_db)):
    since = M.now_ms() - days * 86_400_000; w = (SearchLog.module == module) & (SearchLog.at >= since)
    total = db.scalar(select(func.count()).select_from(SearchLog).where(w)) or 0
    zero = db.scalar(select(func.count()).select_from(SearchLog).where(w, SearchLog.results == 0)) or 0
    exact = db.scalar(select(func.count()).select_from(SearchLog).where(w, SearchLog.exact == 1)) or 0
    ms = sorted(db.scalars(select(SearchLog.ms).where(w).order_by(SearchLog.at.desc()).limit(5000)))
    pct = lambda p: ms[min(len(ms) - 1, int(p * len(ms)))] if ms else None  # noqa: E731
    top = db.execute(select(SearchLog.q, func.count()).where(w).group_by(SearchLog.q).order_by(func.count().desc()).limit(20)).all()
    zq = db.execute(select(SearchLog.q, func.count()).where(w, SearchLog.results == 0).group_by(SearchLog.q).order_by(func.count().desc()).limit(20)).all()
    return {"module": module, "days": days, "searches": total, "zeroResultRate": round(zero / total, 4) if total else None,
            "exactMatchRate": round(exact / total, 4) if total else None, "latencyMs": {"p50": pct(0.5), "p95": pct(0.95)},
            "top": [{"q": q, "n": n} for q, n in top], "zeroResultQueries": [{"q": q, "n": n} for q, n in zq],
            "note": "Aggregates only; private-mode searches and restricted words are never logged."}

@router.get("/admin/search/feedback")
def list_feedback(module: Literal["glow", "hush"] = "glow", a: M.User = Depends(ANA), db: Session = Depends(get_db)):
    rows = db.scalars(select(SearchFeedback).where(SearchFeedback.module == module).order_by(SearchFeedback.at.desc()).limit(200))
    return [{"q": r.q, "kind": r.kind, "note": r.note, "at": r.at} for r in rows]

def purge_old(db: Session) -> int:
    n = db.query(SearchLog).filter(SearchLog.at < M.now_ms() - KEEP_DAYS * 86_400_000).delete(synchronize_session=False); return n
