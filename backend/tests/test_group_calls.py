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


def test_removed_from_the_group_is_out_of_its_live_call(client, riya):
    """Audit B/15: their app is told, the others drop the connection, nothing is relayed to them, and they can't come back in."""
    a1, a4 = u(client, "u1"), u(client, "u4")
    with SessionLocal() as db: c = db.get(M.Conv, "cv_weekend"); members, state, by = list(c.members), dict(c.state or {}), c.created_by
    with SessionLocal() as db:
        c = db.get(M.Conv, "cv_weekend"); c.state = {**(c.state or {}), "_g": {"owner": "usr_riya", "admins": []}}; db.commit()
    try:
        with _ws(client, riya) as r, _ws(client, a1) as w1, _ws(client, a4) as w4:
            r.send_json({"type": "call.group.start", "convId": "cv_weekend", "media": "audio"}); cid = recv_until(r, "call.group.state")["callId"]
            for w in (w1, w4): w.send_json({"type": "call.group.join", "callId": cid}); recv_until(w, "call.group.state")
            gone = client.delete("/conv/cv_weekend/members/u1", headers=riya); assert gone.status_code == 200
            assert recv_until(w1, "call.group.removed")["callId"] == cid
            assert recv_until(w4, "call.group.left")["userId"] == "u1"
            r.send_json({"type": "call.group.signal", "callId": cid, "to": "u1", "kind": "ice", "candidate": {}}); assert recv_until(r, "error")["code"] == "not_found"
            w1.send_json({"type": "call.group.join", "callId": cid}); assert recv_until(w1, "error")["code"] == "not_found"
            assert {p["id"] for p in client.get("/calls/group/active?convId=cv_weekend", headers=riya).json()["call"]["participants"]} == {"usr_riya", "u4"}
            assert client.post("/conv/cv_weekend/leave", headers=a4).status_code == 200; assert recv_until(r, "call.group.left")["userId"] == "u4"      # leaving the group too
            r.send_json({"type": "call.group.leave", "callId": cid}); recv_until(r, "call.group.left")
    finally:
        with SessionLocal() as db: c = db.get(M.Conv, "cv_weekend"); c.members, c.state, c.created_by = members, state, by; db.commit()


def test_a_call_left_over_from_a_closed_app_does_not_swallow_the_next_one(client, riya):
    """The app closed in the middle of a call and is open again: the person counted as still in it, so a new call rang nobody (seen in the walk, 16 Dec)."""
    from app.group_calls import GRACE_MS, GroupCall
    start = {"type": "call.group.start", "convId": "cv_weekend", "media": "audio"}
    with _ws(client, riya) as r, _ws(client, u(client, "u1")) as w1:
        r.send_json(start); old = recv_until(r, "call.group.state")["callId"]; assert recv_until(w1, "call.group.ring")["callId"] == old
        r.send_json(start); assert recv_until(r, "call.group.exists")["callId"] == old      # a double press is the same call
        with SessionLocal() as db: c = db.get(GroupCall, old); c.participants = [{**p, "joinedAt": p["joinedAt"] - GRACE_MS - 1000} for p in c.participants]; db.commit()
        r.send_json(start); new = recv_until(r, "call.group.state")["callId"]; assert new != old and recv_until(w1, "call.group.ended")["callId"] == old and recv_until(w1, "call.group.ring")["callId"] == new
        w1.send_json({"type": "call.group.join", "callId": new}); recv_until(w1, "call.group.state")
        with SessionLocal() as db: c = db.get(GroupCall, new); c.participants = [{**p, "joinedAt": p["joinedAt"] - GRACE_MS - 1000} for p in c.participants]; db.commit()
        r.send_json(start); assert recv_until(r, "call.group.exists")["callId"] == new      # somebody else is in it: it goes on
        for w in (w1, r): w.send_json({"type": "call.group.leave", "callId": new}); recv_until(w, "call.group.left")


def test_where_people_stand_goes_only_to_the_call_and_only_with_the_switch(client, riya, monkeypatch):
    """Hangout (features.hangout, OFF): a place on the floor is two numbers from 0 to 100; anything else is dropped."""
    from app.config_resolver import BASE
    assert BASE["features"]["hangout"] is False
    with _ws(client, riya) as r, _ws(client, u(client, "u1")) as w1:
        r.send_json({"type": "call.group.start", "convId": "cv_weekend", "media": "audio"}); cid = recv_until(r, "call.group.state")["callId"]
        w1.send_json({"type": "call.group.join", "callId": cid}); recv_until(w1, "call.group.state")
        def told(at):
            r.send_json({"type": "call.group.status", "callId": cid, "state": {"muted": True, "at": at}}); return recv_until(w1, "call.group.status")["state"]
        assert told([20, 60]) == {"muted": True}
        monkeypatch.setitem(BASE["features"], "hangout", True)
        assert told([20, 60.4]) == {"muted": True, "at": [20, 60]}
        for bad in ([20], [20, "x"], "20,60", [True, 5], [20, 1e9], [-1, 5], [float("inf"), 5], {"x": 1}): assert told(bad) == {"muted": True}, bad
        r.send_json({"type": "call.group.leave", "callId": cid}); w1.send_json({"type": "call.group.leave", "callId": cid}); recv_until(w1, "call.group.left")


def test_open_calls_of_my_own_groups(client, riya, monkeypatch):
    from app.config_resolver import BASE
    a1, a3 = u(client, "u1"), u(client, "u3")                # u3 is not in cv_weekend
    look = lambda h: client.get("/calls/group/open", headers=h)
    assert look(a1).status_code == 404
    monkeypatch.setitem(BASE["features"], "hangout", True)
    with _ws(client, riya) as r:
        r.send_json({"type": "call.group.start", "convId": "cv_weekend", "media": "audio"}); cid = recv_until(r, "call.group.state")["callId"]
        got = look(a1).json()["calls"]; assert [c["callId"] for c in got] == [cid] and got[0]["title"] and [p["id"] for p in got[0]["participants"]] == ["usr_riya"]
        assert look(riya).json()["calls"] == [] == look(a3).json()["calls"]      # already in it; not in the group
        r.send_json({"type": "call.group.leave", "callId": cid}); recv_until(r, "call.group.left")
    assert look(a1).json()["calls"] == []


def test_group_calls_in_the_call_list(client, riya, monkeypatch):
    from app.config_resolver import BASE
    from app.models_conv_members import ConvMember
    a1, a4, a3 = u(client, "u1"), u(client, "u4"), u(client, "u3")                # u3 is not in cv_weekend
    log = lambda h, cid: next((c for c in client.get("/calls/group/mine", headers=h).json()["calls"] if c["id"] == cid), None)
    monkeypatch.setitem(BASE["features"], "groupCallLog", False); assert client.get("/calls/group/mine", headers=riya).status_code == 404
    monkeypatch.setitem(BASE["features"], "groupCallLog", True)
    with SessionLocal() as db:
        for i in ("u1", "u4"):
            m = db.get(ConvMember, ("cv_weekend", i)) or ConvMember(conv_id="cv_weekend", user_id=i); m.joined_at = 1; db.add(m)
        db.commit()
    with _ws(client, riya) as r, _ws(client, a1) as w1:
        r.send_json({"type": "call.group.start", "convId": "cv_weekend", "media": "video"}); cid = recv_until(r, "call.group.state")["callId"]
        w1.send_json({"type": "call.group.join", "callId": cid}); recv_until(w1, "call.group.state")
        for w in (w1, r): w.send_json({"type": "call.group.leave", "callId": cid}); recv_until(w, "call.group.left")
        r.send_json({"type": "call.group.start", "convId": "cv_weekend", "media": "audio"}); alone = recv_until(r, "call.group.state")["callId"]
        r.send_json({"type": "call.group.leave", "callId": alone}); recv_until(r, "call.group.left")
    mine, theirs, missed = log(riya, cid), log(a1, cid), log(a4, cid)
    assert (mine["direction"], mine["status"], mine["media"]) == ("out", "ended", "video") and mine["endedAt"] >= mine["answeredAt"] and mine["title"]
    assert (theirs["direction"], theirs["status"]) == ("in", "ended") and (missed["status"], missed["answeredAt"]) == ("missed", None)
    assert log(riya, alone)["status"] == "missed"                                  # nobody came
    assert log(a3, cid) is None                                                    # not in the group
    with SessionLocal() as db: db.get(ConvMember, ("cv_weekend", "u4")).joined_at = M.now_ms() + 60_000; db.commit()
    assert log(a4, cid) is None                                                    # came into the group after that call
