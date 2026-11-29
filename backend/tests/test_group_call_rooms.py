"""#298 group-call rooms: lobby, host remove, per-person permissions, screen share only when allowed, SFU tokens."""
import base64, json
from tests.test_v6 import u, tok, recv_until  # noqa: F401
from tests.test_v5 import set_features
from app import routes_integrations, routes_live

FAKE = {"url": "wss://sfu.test", "apiKey": "k", "apiSecret": "s" * 32}


def _ws(client, h): return client.websocket_connect(f"/ws?token={tok(h)}")
def _claims(t): p = t.split(".")[1]; return json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)))


def _sfu(monkeypatch):
    real = routes_integrations.get_config
    monkeypatch.setattr(routes_integrations, "get_config", lambda db, n: dict(FAKE) if n == "livekit" else real(db, n))
    kicked = []
    monkeypatch.setattr(routes_live, "remove_participant", lambda cfg, room, ident: kicked.append((room, ident)) or True)
    return kicked


def test_switch_off_by_default_keeps_old_behaviour(client, riya):
    a1 = u(client, "u1")
    with _ws(client, riya) as r, _ws(client, a1) as w1:
        r.send_json({"type": "call.group.start", "convId": "cv_weekend", "media": "video"}); cid = recv_until(r, "call.group.state")["callId"]
        assert client.get(f"/calls/group/{cid}/room", headers=riya).status_code == 403
        w1.send_json({"type": "call.group.join", "callId": cid}); assert len(recv_until(w1, "call.group.state")["participants"]) == 2
        assert client.get("/calls/group/active?convId=cv_weekend", headers=riya).json()["max"] <= 6
        for w in (w1, r): w.send_json({"type": "call.group.leave", "callId": cid}); recv_until(w, "call.group.left")


def test_lobby_remove_perms_and_tokens(client, riya, admin, monkeypatch):
    set_features(client, admin, groupCallRooms=True)
    kicked = _sfu(monkeypatch)
    a1, a4 = u(client, "u1"), u(client, "u4")
    with _ws(client, riya) as r, _ws(client, a1) as w1, _ws(client, a4) as w4:
        r.send_json({"type": "call.group.start", "convId": "cv_weekend", "media": "video"}); cid = recv_until(r, "call.group.state")["callId"]
        assert client.put(f"/calls/group/{cid}/lobby", json={"on": True}, headers=a1).status_code == 403  # not host
        assert client.put(f"/calls/group/{cid}/lobby", json={"on": True}, headers=riya).json()["lobby"] is True
        # waiting person: no join, no token
        w1.send_json({"type": "call.group.join", "callId": cid})
        assert recv_until(w1, "call.group.lobby")["status"] == "waiting"
        assert recv_until(r, "call.group.waiting")["user"]["id"] == "u1"
        assert client.post(f"/calls/group/{cid}/token", headers=a1).status_code == 403
        assert client.get(f"/calls/group/{cid}/room", headers=riya).json()["waiting"] == ["u1"]
        # admit → join → token without screen share
        client.post(f"/calls/group/{cid}/admit/u1", headers=riya); recv_until(w1, "call.group.admitted")
        w1.send_json({"type": "call.group.join", "callId": cid}); recv_until(w1, "call.group.state")
        t = client.post(f"/calls/group/{cid}/token", headers=a1).json()
        assert set(t["sources"]) == {"microphone", "camera"}
        assert set(_claims(t["token"])["video"]["canPublishSources"]) == {"microphone", "camera"}
        # host allows screen share; turns camera off
        client.put(f"/calls/group/{cid}/perms/u1", json={"screen": True, "cam": False}, headers=riya)
        assert recv_until(w1, "call.group.perms")["perms"] == {"mic": True, "cam": False, "screen": True}
        assert ("gcall_" + cid, "u1") in kicked                       # re-joins with the narrower token
        t = client.post(f"/calls/group/{cid}/token", headers=a1).json()
        assert set(t["sources"]) == {"microphone", "screen_share", "screen_share_audio"}
        # remove → kicked and can't come back
        kicked.clear()
        client.post(f"/calls/group/{cid}/remove/u1", headers=riya)
        recv_until(w1, "call.group.removed"); assert recv_until(r, "call.group.left")["userId"] == "u1"
        assert kicked == [("gcall_" + cid, "u1")]
        w1.send_json({"type": "call.group.join", "callId": cid}); assert recv_until(w1, "error")["code"] == "removed"
        assert client.post(f"/calls/group/{cid}/token", headers=a1).status_code == 403
        assert client.post(f"/calls/group/{cid}/remove/usr_riya", headers=a4).status_code == 403
        r.send_json({"type": "call.group.leave", "callId": cid}); recv_until(r, "call.group.left")
    set_features(client, admin, groupCallRooms=False)


def test_mesh_up_to_six_sfu_needs_server(client, riya, admin):
    set_features(client, admin, groupCallRooms=True)
    with _ws(client, riya) as r:
        r.send_json({"type": "call.group.start", "convId": "cv_weekend", "media": "audio"}); cid = recv_until(r, "call.group.state")["callId"]
        room = client.get(f"/calls/group/{cid}/room", headers=riya).json(); assert room["mode"] == "mesh"
        assert client.get("/calls/group/active?convId=cv_weekend", headers=riya).json()["max"] <= 6   # no SFU set up
        assert client.post(f"/calls/group/{cid}/token", headers=riya).status_code == 503
        r.send_json({"type": "call.group.leave", "callId": cid}); recv_until(r, "call.group.left")
    set_features(client, admin, groupCallRooms=False)


def test_seventh_person_moves_call_to_sfu(client, riya, admin, monkeypatch):
    set_features(client, admin, groupCallRooms=True)
    _sfu(monkeypatch)
    from app import group_call_rooms as G, group_calls as GC
    from app.db import SessionLocal
    from app.models_group_calls import GroupCall
    with _ws(client, riya) as r:
        r.send_json({"type": "call.group.start", "convId": "cv_weekend", "media": "video"}); cid = recv_until(r, "call.group.state")["callId"]
        assert client.get(f"/calls/group/{cid}/room", headers=riya).json()["mode"] == "mesh"
        db = SessionLocal(); c = db.get(GroupCall, cid); u = db.get(GC.M.User, "usr_riya")
        G.after_join(db, c, u, ["usr_riya", "a", "b", "c", "d", "e"])            # 6: stays mesh
        assert not G.state(db, cid).get("sfu")
        G.after_join(db, c, u, ["usr_riya", "a", "b", "c", "d", "e", "f"])       # 7: moves to the SFU, sticky
        assert recv_until(r, "call.group.mode")["mode"] == "sfu"
        db.close()
        assert client.get(f"/calls/group/{cid}/room", headers=riya).json()["mode"] == "sfu"
        r.send_json({"type": "call.group.leave", "callId": cid}); recv_until(r, "call.group.left")
    set_features(client, admin, groupCallRooms=False)
