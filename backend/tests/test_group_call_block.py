"""Blocked pair in one group call (vibeloop5 row, 1 Dec): neither is rung by, sees, hears, reads or is told about the other.
Nobody is removed from the call or the group by a block. Signals between them were already dropped (group_calls.py)."""
from tests.test_v6 import u, tok, recv_until  # noqa: F401


def _ws(client, h): return client.websocket_connect(f"/ws?token={tok(h)}")


def _ids(st): return {p["id"] for p in st["participants"]}


def test_a_blocked_pair_never_meet_inside_a_group_call(client, riya):
    a1, a4 = u(client, "u1"), u(client, "u4")
    assert client.post("/edges/block/u1", headers=riya, json={"on": True}).status_code in (200, 204)       # riya blocks u1; both stay in cv_weekend
    with _ws(client, riya) as r, _ws(client, a1) as w1, _ws(client, a4) as w4:
        r.send_json({"type": "call.group.start", "convId": "cv_weekend", "media": "audio"}); cid = recv_until(r, "call.group.state")["callId"]
        assert recv_until(w4, "call.group.ring")["callId"] == cid                       # others are rung
        w1.send_json({"type": "call.group.join", "callId": cid})                        # u1 was not rung, but may still join from the banner
        assert _ids(recv_until(w1, "call.group.state")) == {"u1"}                       # riya is not shown to u1
        w4.send_json({"type": "call.group.join", "callId": cid})
        assert _ids(recv_until(w4, "call.group.state")) == {"usr_riya", "u1", "u4"}     # a third person sees everyone
        assert recv_until(r, "call.group.joined")["user"]["id"] == "u4"                 # riya was told about u4, never about u1
        w1.send_json({"type": "call.group.chat", "callId": cid, "text": "hello all"})
        assert recv_until(w4, "call.group.chat")["text"] == "hello all"                 # u4 reads it …
        r.send_json({"type": "call.group.chat", "callId": cid, "text": "riya here"})
        assert recv_until(r, "call.group.chat.sent")["text"] == "riya here"
        assert recv_until(w4, "call.group.chat")["text"] == "riya here"
        assert client.get("/calls/group/active?convId=cv_weekend", headers=a1).json()["call"]["participants"] and \
            "usr_riya" not in {p["id"] for p in client.get("/calls/group/active?convId=cv_weekend", headers=a1).json()["call"]["participants"]}
        w1.send_json({"type": "call.group.leave", "callId": cid}); recv_until(w1, "call.group.left")
        assert recv_until(w4, "call.group.left")["userId"] == "u1"
        r.send_json({"type": "call.group.leave", "callId": cid}); recv_until(r, "call.group.left")
        w4.send_json({"type": "call.group.leave", "callId": cid}); recv_until(w4, "call.group.left")


def test_seen_by_is_the_rule():
    from app.group_calls import _seen_by
    from app.db import SessionLocal
    with SessionLocal() as db:
        assert _seen_by(db, "nobody_x", ["nobody_x", "nobody_y"]) == ["nobody_y"]
