"""Item 34: how much each part of the app is used, by day and by state. Counted once, the day after, by one background loop: the page only reads the result.
Numbers only: no names, no content, and a state with few people is never shown by itself (small_groups).
  GET /admin/analytics/modules?days"""
import logging
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session
from . import activity as A, models as M
from .db import SessionLocal, get_db
from .perms import perm
from .small_groups import folded

router = APIRouter(tags=["analytics"])
NS, BACK, KEEP = "module_day", 30, 400
# key: (part of the app, words, who did it, when, anything else)
WHAT = {"posts": ("Glow", "Drops posted", M.Post.author_id, M.Post.at, ()),
        "live": ("Glow", "Live broadcasts", M.LiveEvent.author_id, M.LiveEvent.started_at, ()),
        "messages": ("Hush", "Messages sent", M.ChatMsg.sender, M.ChatMsg.at, (M.ChatMsg.kind != "system",)),
        "moods": ("Hush", "Moods shared", M.Status.user_id, M.Status.at, ()),
        "calls": ("Hush", "Calls started", M.Call.caller_id, M.Call.started_at, ()),
        "games": ("Games", "Games started", M.GameSession.created_by, M.GameSession.at, ()),
        "orders": ("Money", "Paid orders", M.Order.user_id, M.Order.at, (M.Order.status == "paid", M.Order.test_mode.is_(False)))}


def count(db: Session, day: str) -> dict:
    a, b = A.day_start_ms(day), A.day_start_ms(A.day_add(day, 1)); out = {}
    for k, (_, _, who, at, more) in WHAT.items():
        w = (at >= a, at < b, *more)
        n, people = db.execute(select(func.count(), func.count(func.distinct(who))).where(*w)).one()
        states = dict(db.execute(select(M.User.state, func.count(func.distinct(who))).join(M.User, M.User.id == who).where(*w).group_by(M.User.state)).all()) if people else {}
        out[k] = {"n": n, "people": people, "states": folded({s or "unknown": c for s, c in states.items()})}
    return out

def run(stop=None) -> int:
    """Every finished day of the last 30 that isn't counted yet, the newest first."""
    with SessionLocal() as db:
        have = set(db.scalars(select(M.KV.key).where(M.KV.ns == NS))); t = A.today(); done = 0
        for d in (A.day_add(t, -i) for i in range(1, BACK + 1)):
            if d in have: continue
            if stop and stop.is_set(): break
            try:
                if db.get_bind().dialect.name == "postgresql": db.execute(text("SET LOCAL statement_timeout = '10min'"))
                db.merge(M.KV(ns=NS, key=d, value=count(db, d))); db.commit(); done += 1
            except Exception: db.rollback(); logging.getLogger("vibeloop").exception("module numbers of %s", d)      # one bad day never holds the others up
        for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key < A.day_add(t, -KEEP))): db.delete(r)
        db.commit(); return done

def loop(stop):
    while not stop.wait(3600):
        try: run(stop)
        except Exception: logging.getLogger("vibeloop").exception("module numbers")


@router.get("/admin/analytics/modules")
def modules(days: int = Query(30, ge=1, le=180), a: M.User = Depends(perm("analytics.read")), db: Session = Depends(get_db)):
    t = A.today(); first = A.day_add(t, -days)
    rows = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key >= A.day_add(first, -days)))}
    now = [(d, v) for d, v in sorted(rows.items()) if d >= first]; before = [v for d, v in rows.items() if d < first]; items = []
    for k, (part, words, *_) in WHAT.items():
        day = [(d, v[k]) for d, v in now if k in v]; old = [v[k] for v in before if k in v]; last = day[-1][1] if day else {}
        items.append({"key": k, "part": part, "name": words, "total": sum(v["n"] for _, v in day), "before": sum(v["n"] for v in old) if len(old) == days else None,
                      "peoplePerDay": round(sum(v["people"] for _, v in day) / len(day), 1) if day else None, "series": [{"day": d, "n": v["n"], "people": v["people"]} for d, v in day],
                      "states": last.get("states", {})})
    return {"days": days, "counted": len(now), "lastDay": now[-1][0] if now else None, "items": items,
            "note": "Counted the day after, in Indian time. What was deleted before then isn't in it. States are the last counted day's people, and only where there are enough of them."}
