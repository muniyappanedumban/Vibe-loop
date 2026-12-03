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
    assert get(riya) == 403 and get(admin) == 200; cache.clear()

def test_numbers_only_when_enough_people_watched(client, monkeypatch):
    t = dt.datetime(2040, 1, 2, 12, tzinfo=dt.timezone.utc); monkeypatch.setattr(F, "M", SimpleNamespace(now_ms=lambda: int(t.timestamp() * 1000)))      # a day of its own: other tests' views aren't in it
    with SessionLocal() as db:
        db.add_all([M.User(id=f"fs{i}", email=f"fs{i}@x.example", handle=f"fs{i}", name="F", password_hash="x") for i in range(F.PEOPLE)])
        p = M.Post(author_id="usr_riya", kind="post", text="x"); db.add(p); db.flush(); pid = p.id
        add = lambda a, n: db.add_all([PV(id=900000 + i, post_id=pid, viewer_id=f"fs{i}", day="2040-01-02", watch_ms=4000, completed=i % 2 == 0, source="feed") for i in range(a, n)])   # noqa: E731
        try:
            add(0, F.PEOPLE - 1); db.commit(); r = F._stats(db, 1); assert r["enough"] is False and "views" not in r
            add(F.PEOPLE - 1, F.PEOPLE); db.commit(); r = F._stats(db, 1)
            assert (r["views"], r["viewers"], r["avgWatchSec"], r["completionRate"], r["bySource"]) == (F.PEOPLE, F.PEOPLE, 4.0, 0.5, {"feed": F.PEOPLE})
        finally:
            db.rollback(); db.query(PV).filter(PV.day == "2040-01-02").delete(); db.delete(db.get(M.Post, pid)); db.query(M.User).filter(M.User.id.in_([f"fs{i}" for i in range(F.PEOPLE)])).delete(); db.commit()
