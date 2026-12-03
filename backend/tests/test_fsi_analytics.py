"""FSI-9 part 2: feed / preference / interest analytics — aggregates only, per module, state filter, CSV, RBAC."""
from app.db import SessionLocal
from app import models as M
from app.models_signals import PostView
from tests.conftest import login


def _post(uid, interest="Food"):
    with SessionLocal() as db:
        p = M.Post(id=M.nid("p"), author_id=uid, kind="thought", text="x", interest=interest, mood="Happy", tags=[], at=M.now_ms(), audience="public")
        db.add(p); db.commit(); return p.id

def _view(pid, uid, day, done=False, source="feed"):
    with SessionLocal() as db:
        db.add(PostView(post_id=pid, viewer_id=uid, day=day, watch_ms=30000, completed=done, source=source, first_at=M.now_ms(), last_at=M.now_ms())); db.commit()


def test_feed_numbers_and_privacy(client, admin, riya):
    a, b = _post("u4"), _post("u5", "Travel")
    import datetime as dt
    today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"); yday = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=1)).strftime("%Y-%m-%d")
    _view(a, "usr_riya", today, done=True); _view(b, "usr_riya", today, source="search"); _view(a, "usr_riya", yday)
    client.post("/me/content-prefs", headers=riya, json={"kind": "ni", "targetType": "topic", "target": "Cricket", "reason": "not_relevant"})
    client.post("/me/content-prefs", headers=riya, json={"module": "hush", "kind": "mute", "targetType": "keyword", "target": "exam"})
    client.put("/me/interests", headers=riya, json={"interests": ["Food"]})
    assert client.get("/admin/fsi/analytics", headers=riya).status_code == 403
    r = client.get("/admin/fsi/analytics?days=7", headers=admin).json()
    f = r["feed"]
    assert f["views"] == 3 and f["uniqueViewers"] == 1 and f["fromSearch"] == 1 and f["completionRate"] == round(1 / 3, 4)
    assert f["repetitionRate"] == 0.5 and f["impressions"] == 0 and f["ctr"] is None
    client.get("/feed/v2?mode=fresh", headers=riya); client.get("/feed/v2", headers=riya)
    f2 = client.get("/admin/fsi/analytics?days=7", headers=admin).json()["feed"]
    assert f2["impressions"] > 0 and f2["ctr"] == round(f2["bySource"].get("feed", 0) / f2["impressions"], 4)
    assert r["prefs"]["ni"]["byType"] == {"topic": 1} and r["prefs"]["notInterestedReasons"] == {"not_relevant": 1}
    food = next(i for i in r["interests"] if i["id"] == "food")
    assert food["people"] is None and food["fewPeople"] and food["posts"] >= 1 and food["views"] >= 2  # 1 person: no count shown
    assert r["compare"]["hush"]["muted"] == 1 and r["compare"]["glow"]["notInterested"] == 1
    assert "riya" not in str(r) and "usr_riya" not in str(r)
    h = client.get("/admin/fsi/analytics?module=hush", headers=admin).json()
    assert h["feed"]["available"] is False and h["prefs"]["mute"]["byType"] == {"keyword": 1}


def test_state_filter_and_csv(client, admin):
    with SessionLocal() as db: db.get(M.User, "u4").state = "TN"; db.get(M.User, "usr_riya").state = "KA"; db.commit()
    import datetime as dt
    today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    p = _post("u5"); _view(p, "u4", today); _view(p, "usr_riya", today)
    assert client.get("/admin/fsi/analytics?state=TN", headers=admin).json()["feed"]["views"] == 1
    c = client.get("/admin/fsi/analytics.csv", headers=admin)
    assert c.status_code == 200 and c.headers["content-type"].startswith("text/csv") and "feed.views" in c.text and "interest,people" in c.text
    assert client.get("/admin/fsi/analytics.csv", headers=login(client, "u4@demo.vibeloop.app")).status_code == 403
