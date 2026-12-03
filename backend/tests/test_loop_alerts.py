"""R155 "tell me about new ones": OFF by itself, only in the area somebody asked for, not again within 3 hours, and never to who can't see the item."""
import pytest
from sqlalchemy import select
from app import loop_alerts as A, models as M
from app.db import SessionLocal
from tests.conftest import login
from tests.test_loop_posts import body
from tests.test_loop_sessions import base, rule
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
    client.post("/loop-posts", headers=riya, json=body()); n = client.get("/admin/loop-modules/stats", headers=admin).json()
    assert n["loopMarket"]["glow"] == {"people": 1, "today": 1, "made": 1, "active": 1, "waiting": 0, "done": 0, "ended": 0, "reports": 0} and "safeCircle" not in n
    assert client.get("/admin/loop-modules/stats", headers=u1).status_code == 403
