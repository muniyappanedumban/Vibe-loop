from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M
from tests.test_v6 import u, tok, recv_until
from tests.test_hush_enforce import set_hush


def test_switch_off_by_default(client, riya):
    assert BASE["features"]["callLinks"] is False
    assert client.post("/calls/links", headers=riya, json={}).status_code == 404


def test_call_link_lets_a_stranger_ring(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "callLinks", True)
    owner = u(client, "u5"); set_hush("u5", whoCanCall="friends")
    db = SessionLocal(); assert db.get(M.Friend, ("usr_riya", "u5")) is None; db.close()
    with client.websocket_connect(f"/ws?token={tok(riya)}") as rws:
        recv_until(rws, "hello")
        rws.send_json({"type": "call.invite", "callId": "call_cl1", "to": "u5", "media": "audio", "sdp": "v=0"})
        assert recv_until(rws, "error")["code"] == "call_not_allowed"
        assert client.post("/calls/links", headers=owner, json={"media": "audio", "hours": 2}).status_code == 400
        L = client.post("/calls/links", headers=owner, json={"media": "audio", "hours": 1, "uses": 1}).json()
        assert L["url"].startswith("vibeloop://open/CallLinkOpen?t=") and client.get("/calls/links", headers=owner).json()["items"][0]["endsWith"] == L["token"][-4:]
        assert client.get(f"/calls/links/{L['token']}/preview", headers=owner).status_code == 404   # not to yourself
        assert client.get(f"/calls/links/{L['token']}/preview", headers=riya).json()["owner"]["id"] == "u5"
        assert client.post(f"/calls/links/{L['token']}/redeem", headers=riya).json()["calleeId"] == "u5"
        assert client.post(f"/calls/links/{L['token']}/redeem", headers=riya).status_code == 404     # 1 use only
        rws.send_json({"type": "call.invite", "callId": "call_cl2", "to": "u5", "media": "audio", "sdp": "v=0"})
        assert recv_until(rws, "call.ringing")["callId"] == "call_cl2"
        set_hush("u5", whoCanCall="nobody")                                                          # nobody still wins
        rws.send_json({"type": "call.invite", "callId": "call_cl3", "to": "u5", "media": "audio", "sdp": "v=0"})
        assert recv_until(rws, "error")["code"] == "call_not_allowed"
    L2 = client.post("/calls/links", headers=owner, json={"media": "video", "hours": 24, "uses": 5}).json()
    assert client.delete(f"/calls/links/{L2['id']}", headers=owner).json() == {"ok": True}
    assert client.get(f"/calls/links/{L2['token']}/preview", headers=riya).status_code == 404
