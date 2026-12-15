"""Messages to one person, emoji by kind of call, and the caller's name and effects switches (call_extras.py)."""
from tests.test_v6 import u, tok, recv_until
from tests.test_calls_v2 import set_features


def _ws(client, h): return client.websocket_connect(f"/ws?token={tok(h)}")

def _group(client, riya, r, w1, w4):
    r.send_json({"type": "call.group.start", "convId": "cv_weekend", "media": "audio"}); cid = recv_until(r, "call.group.state")["callId"]
    for w in (w1, w4): w.send_json({"type": "call.group.join", "callId": cid}); recv_until(w, "call.group.state")
    return cid


def test_off_by_default(client, riya):
    assert client.get("/app-config", headers=riya).json()["callExtras"] is None
    with _ws(client, riya) as r, _ws(client, u(client, "u1")) as w1, _ws(client, u(client, "u4")) as w4:
        cid = _group(client, riya, r, w1, w4)
        for m in ({"type": "call.group.chat", "to": "u1", "text": "hi"}, {"type": "call.group.react", "emoji": "❤️"}, {"type": "call.group.feel", "feel": "work"}):
            r.send_json({**m, "callId": cid}); assert recv_until(r, "error")["code"] == "disabled"
        r.send_json({"type": "call.group.chat", "callId": cid, "text": "to all"}); assert "to" not in recv_until(w1, "call.group.chat")      # as before


def test_one_person_emoji_and_feel(client, riya, admin):
    set_features(client, admin, callDirectChat=True, callEmoji=True)
    x = client.get("/app-config", headers=riya).json()["callExtras"]; assert x["chat"] is True and x["emoji"]["class"] == ["✋"] and x["sayName"] is False
    a4 = u(client, "u4")
    with _ws(client, riya) as r, _ws(client, u(client, "u1")) as w1, _ws(client, a4) as w4:
        cid = _group(client, riya, r, w1, w4)
        r.send_json({"type": "call.group.chat", "callId": cid, "to": "u1", "text": "only you"}); got = recv_until(w1, "call.group.chat")
        assert got["text"] == "only you" and got["to"] == "u1"
        r.send_json({"type": "call.group.chat", "callId": cid, "text": "all"}); assert recv_until(w4, "call.group.chat")["text"] == "all"      # u4 never saw the first
        r.send_json({"type": "call.group.chat", "callId": cid, "to": "u3", "text": "x"}); assert recv_until(r, "error")["code"] == "not_found"
        w1.send_json({"type": "call.group.react", "callId": cid, "emoji": "❤️"}); assert recv_until(r, "call.group.react")["by"] == "u1"
        w1.send_json({"type": "call.group.feel", "callId": cid, "feel": "class"}); assert recv_until(w1, "error")["code"] == "forbidden"
        r.send_json({"type": "call.group.feel", "callId": cid, "feel": "class"}); assert recv_until(w1, "call.group.feel")["feel"] == "class"
        w1.send_json({"type": "call.group.react", "callId": cid, "emoji": "❤️"}); assert recv_until(w1, "error")["code"] == "bad_request"
        w1.send_json({"type": "call.group.join", "callId": cid}); assert recv_until(w1, "call.group.state")["feel"] == "class"
        assert client.patch("/me/hush-settings", headers=a4, json={"callChat": False}).status_code == 200
        r.send_json({"type": "call.group.chat", "callId": cid, "to": "u4", "text": "x"}); assert recv_until(r, "error")["code"] == "not_taking"
    client.patch("/me/hush-settings", headers=a4, json={"callChat": True})


def test_two_people(client, riya, admin):
    set_features(client, admin, callDirectChat=True, callEmoji=True)
    with _ws(client, riya) as r, _ws(client, u(client, "u1")) as w1:
        r.send_json({"type": "call.invite", "callId": "call_extra1", "to": "u1", "media": "audio", "sdp": "v=0"}); recv_until(w1, "call.invite")
        r.send_json({"type": "call.chat", "callId": "call_extra1", "text": "early"}); assert recv_until(r, "error")["code"] == "bad_state"
        w1.send_json({"type": "call.answer", "callId": "call_extra1", "sdp": "v=0"}); recv_until(r, "call.answer")
        r.send_json({"type": "call.chat", "callId": "call_extra1", "text": "hello"}); assert recv_until(w1, "call.chat")["text"] == "hello"
        w1.send_json({"type": "call.react", "callId": "call_extra1", "feel": "work", "emoji": "👍"}); assert recv_until(r, "call.react")["emoji"] == "👍"
        r.send_json({"type": "call.end", "callId": "call_extra1"})


def test_admin_emoji(client, riya, admin):
    now = client.get("/admin/calls/emoji", headers=admin).json()["emoji"]; new = {**now, "work": ["👍"]}; put = lambda e, was=now: client.put("/admin/calls/emoji", headers=admin, json={"emoji": e, "was": was, "reason": "test choice"})
    assert client.get("/admin/calls/emoji", headers=riya).status_code == 403
    assert put({**now, "work": ["buy now"]}).status_code == 400 and put({**now, "work": ["👍", "👍"]}).status_code == 400
    assert put(new).json()["emoji"]["work"] == ["👍"] and put(new).status_code == 409
    assert put(now, new).status_code == 200
