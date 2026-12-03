"""FSI-9 part 2 (vlq #192) · Feed / interest / preference analytics for admins (owner spec §13). Aggregates only.

Reuses what exists instead of repeating it: DAU/WAU/MAU and retention stay in /admin/analytics/*, search volume, top
keywords, exact-match, zero-result and latency stay in /admin/search/stats. This adds, per module and optional state:

  GET /admin/fsi/analytics?module=glow|hush&days=7&state=TN      (analytics.read)
  GET /admin/fsi/analytics.csv?…                                   (analytics.read, audited)

  feed       views, unique viewers, watch time, completion rate, views by source (search → engagement = source "search"),
             repetition rate (viewer saw the same post on more than one day), diversity (distinct authors per viewer-day)
  prefs      Interested / Not interested / hidden / muted choices made in the window, by target type, and NI reasons
  interests  per catalogue interest: people who picked it, posts in the window, their views and completion rate
  compare    the same headline numbers for the other module, side by side (Hush vs Glow)
Never per person: counts only, and an interest picked by fewer than K_MIN people shows no pick count.
Not measured yet: feed impressions aren't logged, so recommendation CTR can't be computed honestly — the response says so."""
import csv
import io
from typing import Literal
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy import select, func, and_, Integer, cast
import secrets
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm

router = APIRouter()
ANA = perm("analytics")
DAY = 86_400_000
K_MIN = 20
ROWS = 32      # a day's feed impressions are spread over this many rows; impressions() adds them up


def count_impressions(db: Session, module: str, n: int, mode: str = "foryou"):
    """Aggregate feed impressions per UTC day, module and mode — numbers only, no person, no post ids. One atomic upsert."""
    if n <= 0: return
    from sqlalchemy import text
    key = f"{_day(M.now_ms())}:{module}:{mode}:{secrets.randbelow(ROWS)}"[:80]      # one row would make every feed request in the country wait for the one before
    try:
        with db.begin_nested():
            db.execute(text("""INSERT INTO kv (ns, key, value) VALUES ('feedImpressions', :k, CAST(:v AS JSON))
                               ON CONFLICT (ns, key) DO UPDATE SET value = CAST(json_build_object('n', COALESCE((kv.value->>'n')::bigint, 0) + :n) AS JSON)"""),
                       {"k": key, "v": f'{{"n": {int(n)}}}', "n": int(n)})
    except Exception:
        pass  # counting must never break the feed

def impressions(db: Session, module: str, since: int) -> int:
    first = _day(since)
    return sum(int((r.value or {}).get("n", 0)) for r in db.scalars(select(M.KV).where(M.KV.ns == "feedImpressions", M.KV.key >= first, M.KV.key.like(f"%:{module}:%")))
               if r.key[:10] >= first)

def _day(ms: int) -> str:
    import datetime as dt
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).strftime("%Y-%m-%d")

def _viewers(state: str | None):
    return select(M.User.id).where(M.User.state == state.upper()) if state else None

def feed(db: Session, since: int, state: str | None) -> dict:
    try:
        from .models_signals import PostView as PV
    except ImportError:
        return {"available": False}
    w = [PV.day >= _day(since)]
    if (v := _viewers(state)) is not None: w.append(PV.viewer_id.in_(v))
    views, viewers, watch, done = db.execute(select(func.count(), func.count(func.distinct(PV.viewer_id)), func.coalesce(func.sum(PV.watch_ms), 0),
                                                    func.coalesce(func.sum(cast(PV.completed, Integer)), 0)).where(*w)).one()
    by_src = dict(db.execute(select(PV.source, func.count()).where(*w).group_by(PV.source)).all())
    pairs = select(PV.viewer_id, PV.post_id, func.count(func.distinct(PV.day)).label("d")).where(*w).group_by(PV.viewer_id, PV.post_id).subquery()
    n_pairs, repeat = db.execute(select(func.count(), func.coalesce(func.sum(cast(pairs.c.d > 1, Integer)), 0)).select_from(pairs)).one()
    vd = select(PV.viewer_id, PV.day, func.count(func.distinct(M.Post.author_id)).label("a"), func.count().label("n")).join(M.Post, M.Post.id == PV.post_id) \
        .where(*w).group_by(PV.viewer_id, PV.day).subquery()
    div = db.scalar(select(func.avg(vd.c.a * 1.0 / vd.c.n)).select_from(vd))
    return {"available": True, "views": views, "uniqueViewers": viewers, "watchMinutes": round(watch / 60000, 1),
            "avgWatchSec": round(watch / views / 1000, 1) if views else None, "completionRate": round(done / views, 4) if views else None,
            "bySource": by_src, "fromSearch": by_src.get("search", 0),
            "repetitionRate": round(repeat / n_pairs, 4) if n_pairs else None,
            "diversity": round(float(div), 4) if div is not None else None,
            "diversityNote": "Distinct authors ÷ posts viewed, per viewer per day (1.0 = every post from a different author).",
            "impressions": (imp := impressions(db, "glow", since)), "ctr": round(by_src.get("feed", 0) / imp, 4) if imp else None,
            "ctrNote": "Recommendation CTR = posts opened from the feed ÷ posts the feed served (daily totals, no per-person data). Starts counting from this release."}

def prefs(db: Session, module: str, since: int, state: str | None) -> dict:
    from .content_prefs import ContentPref as CP
    w = [CP.module == module, CP.at >= since]
    if (v := _viewers(state)) is not None: w.append(CP.user_id.in_(v))
    rows = db.execute(select(CP.kind, CP.target_type, func.count()).where(*w).group_by(CP.kind, CP.target_type)).all()
    out: dict = {"interested": {}, "ni": {}, "hide": {}, "mute": {}}
    for k, t, n in rows: out[k][t] = n
    reasons = dict(db.execute(select(CP.reason, func.count()).where(*w, CP.kind == "ni", CP.reason != "").group_by(CP.reason)).all())
    return {**{k: {"total": sum(v.values()), "byType": v} for k, v in out.items()}, "notInterestedReasons": reasons}

def interests(db: Session, module: str, since: int, state: str | None) -> list[dict]:
    from .interests import Interest, UserInterest, ensure, name
    ensure(db)
    w = [UserInterest.module == module]
    if (v := _viewers(state)) is not None: w.append(UserInterest.user_id.in_(v))
    picks = dict(db.execute(select(UserInterest.interest_id, func.count()).where(*w).group_by(UserInterest.interest_id)).all())
    cat = db.scalars(select(Interest).where(Interest.merged_into.is_(None), Interest.module.in_((module, "both"))).order_by(Interest.order)).all()
    posts, views, done = {}, {}, {}
    if module == "glow":
        names = {name(i).lower(): i.id for i in cat}
        for it, n in db.execute(select(func.lower(M.Post.interest), func.count()).where(M.Post.at >= since).group_by(func.lower(M.Post.interest))).all():
            if it in names: posts[names[it]] = n
        try:
            from .models_signals import PostView as PV
            pw = [PV.day >= _day(since)]
            if (v := _viewers(state)) is not None: pw.append(PV.viewer_id.in_(v))
            for it, n, d in db.execute(select(func.lower(M.Post.interest), func.count(), func.coalesce(func.sum(cast(PV.completed, Integer)), 0))
                                       .join(M.Post, M.Post.id == PV.post_id).where(*pw).group_by(func.lower(M.Post.interest))).all():
                if it in names: views[names[it]], done[names[it]] = n, d
        except ImportError:
            pass
    out = []
    for i in cat:
        p = picks.get(i.id, 0)
        out.append({"id": i.id, "name": name(i), "active": i.active, "people": p if p >= K_MIN else None, "fewPeople": 0 < p < K_MIN,
                    "posts": posts.get(i.id, 0), "views": views.get(i.id, 0),
                    "completionRate": round(done[i.id] / views[i.id], 4) if views.get(i.id) else None})
    return out

def headline(db: Session, module: str, since: int, state: str | None) -> dict:
    from .interests import UserInterest
    pr = prefs(db, module, since, state)
    w = [UserInterest.module == module]
    if (v := _viewers(state)) is not None: w.append(UserInterest.user_id.in_(v))
    return {"peopleWithInterests": db.scalar(select(func.count(func.distinct(UserInterest.user_id))).where(*w)) or 0,
            "notInterested": pr["ni"]["total"], "hidden": pr["hide"]["total"], "muted": pr["mute"]["total"], "interested": pr["interested"]["total"]}

def report(db: Session, module: str, days: int, state: str | None) -> dict:
    since = M.now_ms() - days * DAY; other = "hush" if module == "glow" else "glow"
    return {"module": module, "days": days, "state": state.upper() if state else None,
            "feed": feed(db, since, state) if module == "glow" else {"available": False, "note": "Hush has no ranked feed"},
            "prefs": prefs(db, module, since, state), "interests": interests(db, module, since, state),
            "compare": {module: headline(db, module, since, state), other: headline(db, other, since, state)},
            "elsewhere": {"activeUsers": "/admin/analytics/active", "retention": "/admin/analytics/retention", "search": f"/admin/search/stats?module={module}&days={days}"},
            "privacy": f"Aggregates only. Interests picked by fewer than {K_MIN} people don't show a count."}

Q = dict(module=Query("glow", pattern="^(glow|hush)$"), days=Query(7, ge=1, le=90), state=Query(None, pattern=r"^[A-Za-z]{2,4}$"))

@router.get("/admin/fsi/analytics")
def get_report(module: str = Q["module"], days: int = Q["days"], state: str | None = Q["state"], a: M.User = Depends(ANA), db: Session = Depends(get_db)):
    r = report(db, module, days, state); db.commit(); return r

@router.get("/admin/fsi/analytics.csv")
def get_csv(module: str = Q["module"], days: int = Q["days"], state: str | None = Q["state"], a: M.User = Depends(ANA), db: Session = Depends(get_db)):
    r = report(db, module, days, state)
    f = io.StringIO(); w = csv.writer(f)
    w.writerow(["module", r["module"], "days", r["days"], "state", r["state"] or "all"]); w.writerow([])
    for k, v in (r["feed"] or {}).items():
        if not isinstance(v, (dict, list)) and not k.endswith("Note"): w.writerow([f"feed.{k}", v])
    for k, v in r["feed"].get("bySource", {}).items(): w.writerow([f"feed.source.{k}", v])
    for kind in ("interested", "ni", "hide", "mute"):
        for t, n in r["prefs"][kind]["byType"].items(): w.writerow([f"prefs.{kind}.{t}", n])
    w.writerow([]); w.writerow(["interest", "people", "posts", "views", "completion_rate"])
    for i in r["interests"]: w.writerow([i["name"], i["people"] if i["people"] is not None else ("<%d" % K_MIN if i["fewPeople"] else 0), i["posts"], i["views"], i["completionRate"]])
    audit(db, a.handle, "fsi.analytics_export", f"{module} {days}d {state or 'all'}"); db.commit()
    return Response(f.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="feed-analytics-{module}-{days}d.csv"'})
