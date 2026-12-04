"""R155 "tell me about new ones": OFF by itself, only in the area somebody asked for, not again within 3 hours, and never to who can't see the item."""
import pytest
from sqlalchemy import select
from app import loop_alerts as A, models as M
from app.db import SessionLocal
from tests.conftest import login
from tests.test_loop_posts import body
from tests.test_loop_sessions import base, fresh_stats, rule
pytestmark = pytest.mark.usefixtures("dated")

@pytest.fixture()
def u1(client): return login(client, "u1@demo.vibeloop.app")
@pytest.fixture()
def u3(client): return login(client, "u3@demo.vibeloop.app")

def heard(uid):
    with SessionLocal() as db: A.tidy(db)
    with SessionLocal() as db: return len(list(db.scalars(select(M.Notice).where(M.Notice.user_id == uid, M.Notice.title == "New in LoopMarket"))))

def test_who_asked_hears_about_new_ones_in_their_area(client, riya, admin, u1, u3):
    rule(client, admin, "loopMarket", "anyHost", "noReview", "kind_books")
    assert client.put("/loop-alerts/loopMarket", headers=u1, json={}).status_code == 404      # the module is on, alerts aren't
    rule(client, admin, "loopMarket", "anyHost", "noReview", "kind_books", "alerts")
    assert client.put("/loop-alerts/loopMarket", headers=u1, json={"area": " adyar "}).json() == {"alerts": True, "alert": "adyar"}
    assert client.put("/loop-alerts/loopMarket", headers=u3, json={"area": "Velachery"}).status_code == 200
    assert client.get("/loop-posts/options?module=loopMarket", headers=u1).json()["alert"] == "adyar"
    assert client.post("/loop-posts", headers=riya, json=body()).status_code == 200
    assert heard("u1") == 1 and heard("u3") == 0 and heard("usr_riya") == 0 and heard("u1") == 1      # told once
    client.post("/loop-posts", headers=riya, json=body(title="Chemistry books")); assert heard("u1") == 1      # again only after 3 hours
    with SessionLocal() as db: db.get(A.LoopAlert, ("u1", "loopMarket")).last_at = 0; db.commit()
    client.post("/loop-posts", headers=riya, json=body(title="History books")); assert heard("u1") == 2
    base(client, admin, {"features": {"loopMarket": False}})      # switched off: stopping still works
    assert client.delete("/loop-alerts/loopMarket", headers=u1).status_code == 200
    with SessionLocal() as db: assert db.get(A.LoopAlert, ("u1", "loopMarket")) is None

def test_a_post_waiting_for_approval_or_by_somebody_blocked_tells_nobody(client, riya, admin, u1):
    rule(client, admin, "loopMarket", "anyHost", "kind_books", "alerts"); client.put("/loop-alerts/loopMarket", headers=u1, json={})
    pid = client.post("/loop-posts", headers=riya, json=body()).json()["id"]; assert heard("u1") == 0
    with SessionLocal() as db: db.add(M.Edge(user_id="u1", target="usr_riya", kind="block")); db.commit()
    client.post(f"/admin/loop-posts/{pid}", headers=admin, json={"action": "approve", "reason": "fine to show"}); assert heard("u1") == 0

def test_the_numbers_are_counts_and_for_staff_only(client, riya, admin, u1):
    rule(client, admin, "loopMarket", "anyHost", "noReview", "kind_books")
    client.post("/loop-posts", headers=riya, json=body()); n = fresh_stats(client, admin).json()
    assert n["loopMarket"]["glow"] == {"people": 1, "today": 1, "made": 1, "active": 1, "waiting": 0, "done": 0, "ended": 0, "reports": 0} and "safeCircle" not in n
    assert client.get("/admin/loop-modules/stats", headers=u1).status_code == 403

def test_people_may_vouch_once_both_say_it_is_done(client, riya, admin, u1, u3):
    from app.routes_reviews import helped
    rule(client, admin, "loopMarket", "anyHost", "noReview", "kind_books")
    pid = client.post("/loop-posts", headers=riya, json=body()).json()["id"]; url = f"/loop-posts/{pid}"
    def h(b):
        with SessionLocal() as db: return helped(db, "usr_riya", b), helped(db, b, "usr_riya")
    client.post(f"{url}/reply", headers=u1, json={"text": "I'd like them"}); client.post(f"{url}/reply", headers=u3, json={"text": "Me too"})
    client.post(f"{url}/choose", headers=riya, json={"userId": "u1"}); assert h("u1") == (False, False)
    client.post(f"{url}/confirm", headers=u1); assert client.post(f"{url}/complete", headers=riya).json()["status"] == "done"
    assert h("u1") == (True, True) and h("u3") == (False, False)

def test_a_clock_job_that_fails_tells_nobody_and_the_next_one_runs(client, monkeypatch):
    from app import push, realtime
    from app.loop_sessions import commit_then_tell as done
    from app.routes_hiring import each
    sent, ran = [], []
    monkeypatch.setattr(push, "queue", lambda *a, **k: sent.append(a)); monkeypatch.setattr(realtime, "publish", lambda *a, **k: sent.append(a))
    def bad(db): db.info.setdefault("ls_out", []).append(("u1", "Hello", "", {"id": "x"}, "open", "LoopPost", "loopMarket")); raise RuntimeError("x")
    def good(db): ran.append(1); done(db)
    with SessionLocal() as db: each(db, bad, good)
    assert ran == [1] and sent == []
