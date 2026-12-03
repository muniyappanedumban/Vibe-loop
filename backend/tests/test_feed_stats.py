"""Feed numbers for staff: off by default, and never about a few people."""
import datetime as dt
from types import SimpleNamespace
from app import config_resolver as R, feed_stats as F, models as M
from app.cache import cache
from app.db import SessionLocal
from app.models_signals import PostView as PV

def test_off_by_default_and_only_for_staff(client, riya, admin, monkeypatch):
    get = lambda h: client.get("/admin/analytics/feed", headers=h).status_code   # noqa: E731
    assert get(admin) == 404; monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(R.BASE["features"], "feedStats", True); cache.clear()
    assert get(riya) == 403 and get(admin) == 200 and client.get("/admin/analytics/feed?days=6", headers=admin).status_code == 422; cache.clear()

def test_a_small_source_is_never_shown_nor_worked_out(client, monkeypatch):
    t = dt.datetime(2040, 1, 9, 20, tzinfo=dt.timezone.utc); monkeypatch.setattr(F, "M", SimpleNamespace(now_ms=lambda: int(t.timestamp() * 1000)))      # 01:30 on the 10th in India; a time of its own: other tests' views aren't in it
    ids = [f"fs{i}" for i in range(80)]; n = iter(range(900000, 990000))
    with SessionLocal() as db:
        db.add_all([M.User(id=i, email=f"{i}@x.example", handle=i, name="F", password_hash="x") for i in ids]); p = M.Post(author_id="usr_riya", kind="post", text="x"); db.add(p); db.flush(); pid = p.id
        add = lambda a, b, src, day="2040-01-09": db.add_all([PV(id=next(n), post_id=pid, viewer_id=ids[i], day=day, watch_ms=4000, completed=i % 2 == 0, source=src) for i in range(a, b)])   # noqa: E731
        try:
            add(0, 49, "feed"); db.commit(); r = F._stats(db, 7); assert r["enough"] is False and "views" not in r and r["before"] == "2040-01-10" and r["from"] == "2040-01-03"
            add(49, 70, "feed"); add(70, 73, "search"); add(0, 60, "profile", "2040-01-08"); add(0, 80, "feed", "2040-01-10"); add(0, 80, "feed", "2040-01-02"); db.commit()      # the last two: today, and a day too early
            r = F._stats(db, 7); assert r["bySource"] == {"feed": 70} and (r["views"], r["viewers"], r["avgWatchSec"], r["completionPercent"]) == (70, 70, 4, 50)      # search is too small, and profile goes with it
        finally:
            db.rollback(); db.query(PV).filter(PV.day >= "2040").delete(); db.delete(db.get(M.Post, pid)); db.query(M.User).filter(M.User.id.in_(ids)).delete(); db.commit()
