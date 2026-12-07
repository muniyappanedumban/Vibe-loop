"""R155 QueueLive and SafeCircle: OFF by default; real numbers only; a call for help goes to the chosen helpers and nobody else."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.conftest import login
from tests.test_loop_sessions import base
pytestmark = pytest.mark.usefixtures("dated")

@pytest.fixture()
def u1(client): return login(client, "u1@demo.vibeloop.app")
@pytest.fixture()
def u3(client): return login(client, "u3@demo.vibeloop.app")
LINE = {"title": "City clinic", "area": "Adyar", "most": 2}

def test_a_line_from_number_to_turn(client, riya, admin, u1, u3):
    assert client.post("/queues", headers=riya, json=LINE).status_code == 404
    base(client, admin, {"features": {"queueLive": True}})
    assert client.post("/queues", headers=u1, json=LINE).status_code == 403
    me = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db: db.add(M.KV(ns="pro_verify", key=me, value={"status": "verified"})); db.commit()
    qid = client.post("/queues", headers=riya, json=LINE).json()["id"]; take = lambda h: client.post(f"/queues/{qid}/ticket", headers=h)      # noqa: E731
    assert take(riya).status_code == 400 and take(u1).json()["my"] == {"number": 1, "status": "waiting", "ahead": 0}
    assert take(u3).json()["my"]["ahead"] == 1 and take(u3).json()["my"]["number"] == 2 and client.post(f"/queues/{qid}/next", headers=u1, json={}).status_code == 403
    r = client.post(f"/queues/{qid}/next", headers=riya, json={}).json(); assert (r["serving"], r["waiting"]) == (1, 1)
    assert client.get(f"/queues/{qid}", headers=u1).json()["my"]["status"] == "called"
    base(client, admin, {"features": {"queueLive": False}})
    assert client.delete(f"/queues/{qid}/ticket", headers=u3).status_code == 200 and client.get("/me/tickets", headers=u3).status_code == 404

def test_help_goes_to_the_chosen_helpers_only(client, riya, admin, u1, u3):
    assert client.post("/safe-circle", headers=riya, json={}).status_code == 404
    base(client, admin, {"features": {"safeCircle": True}})
    me = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db:
        from app.addons.routes_addons_b17 import B17HelpContacts, friend_ids
        for x in db.query(B17HelpContacts).filter_by(user_id=me): db.delete(x)
        db.commit(); fr = friend_ids(db, me)
    assert client.post("/safe-circle", headers=riya, json={}).status_code == 409      # nobody chosen: says so instead of pretending
    assert "u1" in fr and client.put("/addons/b17/silent/helpers", headers=riya, json={"ids": ["u1"]}).status_code == 200
    d = client.post("/safe-circle", headers=riya, json={"note": "Near the station"}).json(); c = d["mine"]["id"]
    assert "not an emergency service" in d["note"] and client.post("/safe-circle", headers=riya, json={}).json()["mine"]["id"] == c
    assert client.get("/safe-circle", headers=u3).json()["calls"] == [] and client.post(f"/safe-circle/{c}/answer", headers=u3, json={"status": "coming"}).status_code == 404
    assert client.get("/safe-circle", headers=u1).json()["calls"][0]["note"] == "Near the station" and client.post(f"/safe-circle/{c}/answer", headers=u1, json={"status": "coming"}).status_code == 200
    assert client.get("/safe-circle", headers=riya).json()["mine"]["people"][0]["status"] == "coming"
    base(client, admin, {"features": {"safeCircle": False}})
    assert client.post(f"/safe-circle/{c}/end", headers=riya).status_code == 200 and client.post(f"/safe-circle/{c}/answer", headers=u1, json={"status": "here"}).status_code == 404

def test_a_later_call_for_help_goes_out_again(client, riya, admin, u1):
    from app.addons.routes_addons_b17 import B17SilentCheck as Check
    from app.deadletter import DeadLetter
    base(client, admin, {"features": {"safeCircle": True}}); assert client.put("/addons/b17/silent/helpers", headers=riya, json={"ids": ["u1"]}).status_code == 200
    a = client.post("/safe-circle", headers=riya, json={"note": "At home"}).json()["mine"]["id"]; client.post(f"/safe-circle/{a}/answer", headers=u1, json={"status": "coming"})
    with SessionLocal() as db: db.get(Check, a).answered_at -= 700_000; db.commit()
    m = client.post("/safe-circle", headers=riya, json={}).json()["mine"]; assert m["id"] != a and m["note"] == "At home" and m["people"][0]["status"] == "coming"
    with SessionLocal() as db: assert db.query(DeadLetter).filter(DeadLetter.ref == f"help:{m['id']}:u1").count() == 1
    assert len(client.get("/safe-circle", headers=u1).json()["calls"]) == 1

def _again(client, riya, admin):
    """(old call, newer call)"""
    from app.addons.routes_addons_b17 import B17SilentCheck as Check
    base(client, admin, {"features": {"safeCircle": True}}); client.put("/addons/b17/silent/helpers", headers=riya, json={"ids": ["u1"]})
    a = client.post("/safe-circle", headers=riya, json={}).json()["mine"]["id"]
    with SessionLocal() as db: db.get(Check, a).answered_at -= 700_000; db.commit()
    return a, client.post("/safe-circle", headers=riya, json={}).json()["mine"]["id"]

def test_a_helper_answers_from_an_older_screen(client, riya, admin, u1):
    a, b = _again(client, riya, admin); assert a != b and client.post(f"/safe-circle/{a}/answer", headers=u1, json={"status": "coming"}).status_code == 200
    assert client.get("/safe-circle", headers=riya).json()["mine"]["people"][0]["status"] == "coming"

def test_ending_from_an_older_screen_ends_the_newer_call(client, riya, admin, u1):
    a, _ = _again(client, riya, admin); assert client.post(f"/safe-circle/{a}/end", headers=riya).status_code == 200
    assert client.get("/safe-circle", headers=riya).json()["mine"] is None and client.get("/safe-circle", headers=u1).json()["calls"] == []

def test_a_running_call_is_found_after_the_module_closed_and_bulk_off_leaves_it(client, riya, admin, u1, u3):
    _, b = _again(client, riya, admin)
    r = client.post("/admin/features/center/bulk", headers=admin, json={"ids": ["safeCircle"], "enabled": False, "reason": "quiet evening", "dryRun": True}).json(); assert r["skipped"] == ["safeCircle"]
    base(client, admin, {"features": {"safeCircle": False}})
    assert client.get("/safe-circle", headers=riya).json()["mine"]["id"] == b and len(client.get("/safe-circle", headers=u1).json()["calls"]) == 1 and client.get("/safe-circle", headers=u3).status_code == 404


def test_who_asks_for_help_learns_at_once_when_nobody_can_be_told(client, riya, admin, u1, monkeypatch):
    """No phone, or signed out everywhere: no alert reaches that helper, and the page says so with 112 instead of waiting for an answer."""
    from app.addons.routes_addons_b17 import B17SilentCheck as Check
    from app.deadletter import DeadLetter
    monkeypatch.setattr("app.push._submit", lambda *a: None)      # nothing is sent behind this test's back
    base(client, admin, {"features": {"safeCircle": True}}); assert client.put("/addons/b17/silent/helpers", headers=riya, json={"ids": ["u1"]}).status_code == 200
    def phone(on, **kw):
        with SessionLocal() as db:
            db.query(M.PushToken).filter_by(user_id="u1").delete()
            if on: db.add(M.PushToken(token="ExponentPushToken[help]", user_id="u1", platform="android", provider="expo", **kw))
            db.commit()
    page = lambda: client.get("/safe-circle", headers=riya).json()      # noqa: E731
    phone(True); assert page()["helpers"][0]["canReach"] is True
    phone(True, session_id="gone"); assert page()["helpers"][0]["canReach"] is False      # that sign-in has ended
    phone(False); assert page()["helpers"][0]["canReach"] is False
    m = client.post("/safe-circle", headers=riya, json={}).json()["mine"]
    assert (m["sent"], m["nobodyTold"], m["people"][0]["told"]) == (0, True, False)
    def letter(status):
        with SessionLocal() as db:
            for d in db.query(DeadLetter).filter(DeadLetter.ref == f"help:{m['id']}:u1"): d.status = status
            db.commit()
    def asked(ago):
        with SessionLocal() as db: db.get(Check, m["id"]).answered_at = M.now_ms() - ago; db.commit()
    phone(True); letter("open"); asked(0); assert page()["mine"]["nobodyTold"] is False      # on its way
    asked(60_000); assert page()["mine"]["nobodyTold"] is True                               # a minute, and it went out to nobody
    letter("done"); x = page()["mine"]; assert (x["sent"], x["nobodyTold"], x["people"][0]["told"]) == (1, False, True)
    phone(False)

