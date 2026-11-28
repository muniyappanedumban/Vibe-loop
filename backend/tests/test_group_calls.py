"""Group calls (mesh) in Hush groups: start/ring, join + state, signalling only between participants, full, leave/end."""
from tests.test_v6 import u, tok, recv_until  # noqa: F401
from app.db import SessionLocal
from app import models as M


def _ws(client, h): return client.websocket_connect(f"/ws?token={tok(h)}")


def test_start_ring_join_signal_leave(client, riya):
    a1, a4 = u(client, "u1"), u(client, "u4")
    with _ws(client, riya) as r, _ws(client, a1) as w1, _ws(client, a4) as w4:
        r.send_json({"type": "call.group.start", "convId": "cv_weekend", "media": "audio"})
        st = recv_until(r, "call.group.state"); cid = st["callId"]
        assert [p["id"] for p in st["participants"]] == ["usr_riya"]
        ring = recv_until(w1, "call.group.ring"); assert ring["callId"] == cid and ring["convId"] == "cv_weekend"
        w1.send_json({"type": "call.group.join", "callId": cid})
        st1 = recv_until(w1, "call.group.state"); assert {p["id"] for p in st1["participants"]} == {"usr_riya", "u1"}
        assert recv_until(r, "call.group.joined")["user"]["id"] == "u1"
        # joiner offers to existing participant; relayed with sender id
        w1.send_json({"type": "call.group.signal", "callId": cid, "to": "usr_riya", "kind": "offer", "sdp": {"type": "offer", "sdp": "v=0"}})
        sig = recv_until(r, "call.group.signal"); assert sig["from"] == "u1" and sig["kind"] == "offer"
        # u4 got the ring but has not joined: can't signal, and can't be signalled
        w4.send_json({"type": "call.group.signal", "callId": cid, "to": "usr_riya", "kind": "ice", "candidate": {}})
        assert recv_until(w4, "error")["code"] == "bad_state"
        r.send_json({"type": "call.group.signal", "callId": cid, "to": "u4", "kind": "ice", "candidate": {}})
        assert recv_until(r, "error")["code"] == "not_found"
        # active banner
        assert client.get("/calls/group/active?convId=cv_weekend", headers=a4).json()["call"]["callId"] == cid
        # everyone leaves → ended
        w1.send_json({"type": "call.group.leave", "callId": cid}); recv_until(w1, "call.group.left")
        r.send_json({"type": "call.group.leave", "callId": cid}); recv_until(r, "call.group.left")
        assert recv_until(w4, "call.group.ended")["callId"] == cid
    assert client.get("/calls/group/active?convId=cv_weekend", headers=riya).json()["call"] is None


def test_non_members_and_one_to_one_rejected(client, riya):
    a3 = u(client, "u3")                                     # not in cv_weekend
    with _ws(client, riya) as r, _ws(client, a3) as w3:
        r.send_json({"type": "call.group.start", "convId": "cv_u1", "media": "audio"})            # 1:1 conv is not a group
        assert recv_until(r, "error")["code"] == "not_found"
        r.send_json({"type": "call.group.start", "convId": "cv_weekend", "media": "video"}); cid = recv_until(r, "call.group.state")["callId"]
        w3.send_json({"type": "call.group.join", "callId": cid})
        assert recv_until(w3, "error")["code"] == "not_found"
    assert client.get("/calls/group/active?convId=cv_weekend", headers=a3).status_code == 404


def test_full_call_and_switch_off(client, riya, admin):
    client.put("/admin/config/base", headers=admin, json={"limits": {"groupCallMax": 2}})
    a1, a4 = u(client, "u1"), u(client, "u4")
    with _ws(client, riya) as r, _ws(client, a1) as w1, _ws(client, a4) as w4:
        r.send_json({"type": "call.group.start", "convId": "cv_weekend", "media": "audio"}); cid = recv_until(r, "call.group.state")["callId"]
        w1.send_json({"type": "call.group.join", "callId": cid}); recv_until(w1, "call.group.state")
        w4.send_json({"type": "call.group.join", "callId": cid}); assert recv_until(w4, "error")["code"] == "call_full"
    client.put("/admin/config/base", headers=admin, json={"features": {"groupCalls": False}})
    with _ws(client, riya) as r:
        r.send_json({"type": "call.group.start", "convId": "cv_weekend", "media": "audio"})
        assert recv_until(r, "error")["code"] == "disabled"
    s = client.get("/admin/calls/group", headers=admin).json()
    assert s["started24h"] >= 1 and "participants" not in str(s)


def test_hand_raise_and_call_chat(client, riya):
    """HGV2-18: raised hand travels with status; in-call chat reaches participants only and isn't stored."""
    a1, a4 = u(client, "u1"), u(client, "u4")
    with _ws(client, riya) as r, _ws(client, a1) as w1, _ws(client, a4) as w4:
        r.send_json({"type": "call.group.start", "convId": "cv_weekend", "media": "audio"}); cid = recv_until(r, "call.group.state")["callId"]
        w1.send_json({"type": "call.group.join", "callId": cid}); recv_until(w1, "call.group.state")
        w1.send_json({"type": "call.group.status", "callId": cid, "state": {"hand": True, "other": 1}})
        st = recv_until(r, "call.group.status"); assert st["state"] == {"hand": True} and st["by"] == "u1"
        w1.send_json({"type": "call.group.chat", "callId": cid, "text": "can you hear me?"})
        assert recv_until(w1, "call.group.chat.sent")["text"] == "can you hear me?"
        msg = recv_until(r, "call.group.chat"); assert msg["text"] == "can you hear me?" and msg["from"]["id"] == "u1"
        w4.send_json({"type": "call.group.chat", "callId": cid, "text": "sneaky"})   # rung but not in the call
        assert recv_until(w4, "error")["code"] == "bad_state"
        for w in (w1, r): w.send_json({"type": "call.group.leave", "callId": cid}); recv_until(w, "call.group.left")
