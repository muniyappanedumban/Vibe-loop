"""ZAP signed-in pass: three 500s that must be 4xx (or idempotent)."""
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M, routes_topics


def test_long_interest_name_is_400(client, riya):
    r = client.put("/me/interests", headers=riya, json={"module": "glow", "interests": ["x" * 41]})
    assert r.status_code == 400


def test_long_post_id_view_is_404(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "watchEvents", True)
    r = client.post("/posts/" + "p" * 41 + "/view", headers=riya, json={"watchMs": 10})
    assert r.status_code == 404


def test_follow_race_is_idempotent(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "topicFollow", True)
    assert client.post("/topics/racetag/follow", headers=riya).status_code == 200
    uid = client.get("/me", headers=riya).json()["id"]
    db = SessionLocal()
    try:
        u = db.get(M.User, uid); real = db.get
        monkeypatch.setattr(db, "get", lambda m, k, **kw: None if m is M.Edge else real(m, k, **kw))  # the other request has not committed yet
        assert routes_topics.follow_topic("racetag", u, db) == {"topic": "racetag", "following": True}
    finally: db.close()
