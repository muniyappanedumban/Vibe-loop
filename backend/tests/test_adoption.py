"""#54 adoption dashboard: people per switch-gated feature, 7 and 30 days, small numbers hidden."""
from sqlalchemy import text
from app import pulse as P
from app.db import SessionLocal


def _fill(flag: str, n: int, day: str):
    with SessionLocal() as db:
        for i in range(n): db.execute(text("INSERT INTO feature_use (day, flag, user_id) VALUES (:d, :f, :u) ON CONFLICT DO NOTHING"), {"d": day, "f": flag, "u": f"u{i}"})
        db.commit()


def test_adoption_counts_people_hides_small_and_is_staff_only(client, admin, riya):
    assert client.get("/admin/pulse/adoption", headers=riya).status_code == 403
    now = P.M.now_ms(); today, old = P._day(now), P._day(now - 20 * P.DAY)
    _fill("rji", 25, today); _fill("rji", 5, old); _fill("makeSwipe", 3, today)
    d = client.get("/admin/pulse/adoption", headers=admin).json()
    by = {f["flag"]: f for f in d["features"]}
    assert by["rji"]["people7d"] == 25 and by["rji"]["people30d"] == 25          # the same 5 ids again on an older day: still people, not visits
    assert by["makeSwipe"]["people30d"] is None and by["makeSwipe"]["under"] == d["minShown"]   # 3 people: not shown
    assert "u0" not in str(d)


def test_feature_check_notes_use_once(client, riya):
    with SessionLocal() as db:
        from app import models as M
        from app.realtime import feature
        u = db.scalar(__import__("sqlalchemy").select(M.User).where(M.User.email == "riya@vibeloop.app"))
        P._SEEN.clear()
        on = [f for f, v in __import__("app.config_resolver", fromlist=["resolve"]).resolve(db, u)["features"].items() if v is True][0]
        assert feature(db, u, on) and feature(db, u, on); db.commit()
        n = db.execute(text("SELECT count(*) FROM feature_use WHERE flag = :f AND user_id = :u"), {"f": on, "u": u.id}).scalar()
        assert n == 1


def test_sweep_drops_old_days():
    _fill("rji", 2, "2020-01-01")
    with SessionLocal() as db: assert P.adoption_sweep(db) >= 2
