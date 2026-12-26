"""FSI-6 · Search experience (spec §8 §9 §13): history controls, private mode, trending searches,
search feedback, and the search log behind admin quality numbers.

User (per module):
  GET/PUT /me/search-prefs            {historyPaused, personalized}  — pause history; turn search-based personalization off
  GET /search/trending?module=        most-searched queries (last 24 h, by 50 or more different people; restricted words and private names never)
  POST /search/feedback               {q, module, kind: wrong|missing|offensive|other, note}
Admin (analytics perm): GET /admin/search/stats?module=&days=  volume, zero-result rate, exact-match rate, p50/p95
  latency, top and zero-result queries; GET /admin/search/feedback.
Privacy: the log holds the normalised query, a per-day hash of the person (to count distinct searchers, not to identify
them), result counts and latency — never in private mode, and nothing for restricted words. Kept 90 days."""
import datetime as dt
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, Text, select, func
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .security import current_user
from .perms import perm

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
    from .hmac_keys import mac
    return mac("search.day", f"{day}:{uid}".encode(), 16)      # R162: its own key, not the sign-in secret (the day's ids change once at the switch)

def log(db: Session, u: M.User, out: dict, module: str, ms: int, private: bool):
    if not out.get("restricted"): log_one(db, u, out["normalized"], module, len(out["results"]) + len(out["related"]), any(x["match"] == "exact" for x in out["results"]), ms, private)

TYPING = 15_000      # the app searches while somebody types: "sh" and "sho" just before "shoes" are the same search, not two more

def log_one(db: Session, u: M.User, q: str, module: str, results: int, exact: bool, ms: int, private: bool):
    from .adult import is_minor
    if private or is_minor(u): return      # L1500: an under-18's searches are not logged, not even under the day's pseudonym
    who, now = _who(u.id), M.now_ms()
    db.query(SearchLog).filter(SearchLog.at >= now - TYPING, SearchLog.who == who, SearchLog.module == module, SearchLog.q != q, func.left(q, func.length(SearchLog.q)) == SearchLog.q).delete(synchronize_session=False)
    db.add(SearchLog(module=module, q=q[:60], who=who, results=results, exact=int(exact), ms=ms))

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

@router.get("/search/trending")
def trending(module: Literal["glow", "hush"] = "glow", limit: int = Query(10, ge=1, le=30), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What many people look for today. Everybody sees it, so it has the rule of the staff list (search_pause): PEOPLE or more different people, and no private person's name."""
    from . import search_pause as P
    from .search_v3 import restricted
    bad = restricted(db, module); since = M.now_ms() - 86_400_000; n = func.count(func.distinct(SearchLog.who))
    rows = db.execute(select(SearchLog.q, n).where(SearchLog.module == module, SearchLog.at >= since, SearchLog.results > 0).group_by(SearchLog.q).having(n >= P.PEOPLE).order_by(n.desc(), SearchLog.q).limit(limit * 4)).all()
    return [{"q": q, "people": c} for q, c in P.no_names(db, rows) if not any(w in q for w in bad)][:limit]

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

def _keep_days(db) -> int:
    from .glow_limits import lim
    return lim(db, None, "searchHistoryKeepDays")

def purge_old(db: Session) -> int:
    n = db.query(SearchLog).filter(SearchLog.at < M.now_ms() - _keep_days(db) * 86_400_000).delete(synchronize_session=False); return n
