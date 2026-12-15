"""Owner row 643: hours in which a person is shown as offline (features.ghostSchedule, OFF)."""
from datetime import datetime, timezone
import pytest
from app import models as M, realtime as RT
from app.db import SessionLocal
from app.v2common import ghost_now
from tests.sock_tools import recv, until, up_to_canary
from tests.test_v6 import set_features, tok, u

def hours(hidden: bool) -> dict:
    """Hours (India) that are running now, or that are far away."""
    h = (datetime.now(timezone.utc).hour * 60 + datetime.now(timezone.utc).minute + 330) // 60 % 24
    return {"start": (h - 2) % 24, "end": (h + 3) % 24} if hidden else {"start": (h + 8) % 24, "end": (h + 10) % 24}

def put(uid: str, **p):
    with SessionLocal() as db: x = db.get(M.User, uid); x.profile = {**(x.profile or {}), **p}; db.commit()

def seen(rws): return [e["online"] for e in up_to_canary(rws, "usr_riya") if e["type"] == "presence" and e["userId"] == "u1"]

def test_choosing_hours_needs_the_switch_and_taking_them_back_does_not(client, admin):
    a = u(client, "u1"); b = {"ghost_at": hours(True)}
    assert client.patch("/me/profile", json=b, headers=a).status_code == 403
    set_features(client, admin, ghostSchedule=True)
    assert client.patch("/me/profile", json={"ghost_at": {"start": 5, "end": 5}}, headers=a).status_code == 422
    assert client.patch("/me/profile", json=b, headers=a).json()["ghost_at"] == {**hours(True), "tz": 330}
    set_features(client, admin, ghostSchedule=False)
    with SessionLocal() as db: assert ghost_now(db.get(M.User, "u1"))          # what was chosen goes on hiding
    assert client.patch("/me/profile", json={"ghost_at": None}, headers=a).json()["ghost_at"] is None
    with SessionLocal() as db: assert not ghost_now(db.get(M.User, "u1"))

@pytest.mark.parametrize("hidden", [True, False])
def test_in_these_hours_nobody_sees_them_online_or_last_seen(client, riya, hidden):
    a = u(client, "u1"); put("u1", ghost_at={**hours(hidden), "tz": 330})
    with SessionLocal() as db: db.get(M.User, "u1").last_seen_at = 1000; db.commit()
    client.get("/me/profile", headers=a)
    with SessionLocal() as db: assert (db.get(M.User, "u1").last_seen_at == 1000) is hidden
    with client.websocket_connect(f"/ws?token={tok(riya)}") as rws:
        assert recv(rws)["type"] == "hello"
        with client.websocket_connect(f"/ws?token={tok(a)}") as ws: assert recv(ws)["type"] == "hello" and until(lambda: "u1" in RT.hub.said)
        assert until(lambda: "u1" not in RT.hub.said)
        assert seen(rws) == ([] if hidden else [True, False])

def test_hours_that_begin_and_end_while_connected(client, riya, monkeypatch):
    a = u(client, "u1"); put("u1", ghost_at={**hours(False), "tz": 330}); slot = [1]; monkeypatch.setattr(RT, "_slot", lambda: slot[0])
    with client.websocket_connect(f"/ws?token={tok(riya)}") as rws:
        assert recv(rws)["type"] == "hello"
        with client.websocket_connect(f"/ws?token={tok(a)}") as ws:
            assert recv(ws)["type"] == "hello" and until(lambda: RT.hub.said.get("u1") is False)
            for hidden in (True, False):
                put("u1", ghost_at={**hours(hidden), "tz": 330}); slot[0] += 1
                ws.send_json({"type": "ping"})
                assert until(lambda: RT.hub.said.get("u1") is hidden)
            assert seen(rws) == [True, False, True]

def test_changing_it_while_connected_shows_at_once(client, riya):
    a = u(client, "u1")
    with client.websocket_connect(f"/ws?token={tok(riya)}") as rws:
        assert recv(rws)["type"] == "hello"
        with client.websocket_connect(f"/ws?token={tok(a)}") as ws:
            assert recv(ws)["type"] == "hello" and until(lambda: RT.hub.said.get("u1") is False)
            for hidden in (True, False):
                assert client.patch("/me/profile", json={"ghost_hours": hidden}, headers=a).status_code == 200
                assert until(lambda: RT.hub.said.get("u1") is hidden)
            assert seen(rws) == [True, False, True]
            ws.send_json({"type": "ping"}); got = []
            while "pong" not in got: got.append(recv(ws)["type"]); assert len(got) < 20, got      # a presence frame may come first
            assert "hours" not in got          # "hours" is not for sockets
