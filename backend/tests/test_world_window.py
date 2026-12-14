"""L484 World Window (features.worldWindow, OFF): another state's public Drops for a state the person picks; the feed's own checks per viewer."""
from app import models as M
from app.db import SessionLocal
from app.models_signals import PostView
from tests.test_trust_safety import cfg
from tests.conftest import login

def views(pid: str, state: str, n: int = 3):
    with SessionLocal() as db:
        p = db.get(M.Post, pid); ids = [x.id for x in db.query(M.User).filter(M.User.id != p.author_id).order_by(M.User.id).limit(n)]
        for x in ids: db.get(M.User, x).state = state
        now = M.now_ms()
        import datetime as dt
        day = dt.datetime.fromtimestamp(now / 1000, dt.timezone.utc).date().isoformat()
        for x in ids: db.add(PostView(post_id=pid, viewer_id=x, day=day, last_at=now, watch_ms=1000))
        db.commit(); return p.author_id

def test_off_by_default(client, riya):
    assert client.get("/trends/window?state=KA", headers=riya).status_code == 404

def test_only_a_listed_state(client, admin, riya):
    cfg(client, admin, {"features": {"worldWindow": True}})
    assert client.get("/trends/window?state=ZZ", headers=riya).status_code == 400

def test_another_states_drops_through_the_feeds_checks(client, admin, riya):
    cfg(client, admin, {"features": {"worldWindow": True}})
    with SessionLocal() as db:
        p = db.query(M.Post).filter(M.Post.hidden == False, M.Post.audience == "public", M.Post.publish_at.is_(None), M.Post.author_id != "usr_riya").first(); pid, author = p.id, p.author_id  # noqa: E712
    views(pid, "KA", 4)
    r = client.get("/trends/window?state=KA&hours=48", headers=riya); assert r.status_code == 200, r.text
    assert pid in [x["id"] for x in r.json()["posts"]] and r.json()["state"] == "KA"
    with SessionLocal() as db: db.add(M.Edge(user_id="usr_riya", kind="block", target=author)); db.commit()
    assert pid not in [x["id"] for x in client.get("/trends/window?state=KA&hours=48", headers=riya).json()["posts"]]      # a block hides it
