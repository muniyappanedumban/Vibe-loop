"""Blocked pair in one group call (vibeloop5 row, 1 Dec): neither is rung by, sees, hears, reads or is told about the other.
Nobody is removed from the call or the group by a block. Signals between them were already dropped (group_calls.py)."""
from tests.test_v6 import u, tok, recv_until  # noqa: F401


def _ws(client, h): return client.websocket_connect(f"/ws?token={tok(h)}")


def _ids(st): return {p["id"] for p in st["participants"]}


SEEN: dict[int, list] = {}
def rx(ws, typ, n=12):
    """recv_until that keeps every frame it reads, so the test can also say what a socket did NOT get."""
    for _ in range(n):
        e = ws.receive_json(); SEEN.setdefault(id(ws), []).append(e)
        if e["type"] == typ: return e
    raise AssertionError(f"no {typ}")
def drain(ws): return SEEN.get(id(ws), [])


def test_a_blocked_pair_never_meet_inside_a_group_call(client, riya):
    a1, a4 = u(client, "u1"), u(client, "u4")
    assert client.post("/edges/block/u1", headers=riya, json={"on": True}).status_code in (200, 204)       # riya blocks u1; both stay in cv_weekend
    with _ws(client, riya) as r, _ws(client, a1) as w1, _ws(client, a4) as w4:
        r.send_json({"type": "call.group.start", "convId": "cv_weekend", "media": "audio"}); cid = rx(r, "call.group.state")["callId"]
        assert rx(w4, "call.group.ring")["callId"] == cid                       # others are rung
        w1.send_json({"type": "call.group.join", "callId": cid})                        # u1 was not rung, but may still join from the banner
        assert _ids(rx(w1, "call.group.state")) == {"u1"}                       # riya is not shown to u1
        w4.send_json({"type": "call.group.join", "callId": cid})
        assert _ids(rx(w4, "call.group.state")) == {"usr_riya", "u1", "u4"}     # a third person sees everyone
        assert rx(r, "call.group.joined")["user"]["id"] == "u4"                 # riya was told about u4, never about u1
        w1.send_json({"type": "call.group.chat", "callId": cid, "text": "hello all"})
        assert rx(w4, "call.group.chat")["text"] == "hello all"                 # u4 reads it …
        r.send_json({"type": "call.group.chat", "callId": cid, "text": "riya here"})
        assert rx(r, "call.group.chat.sent")["text"] == "riya here"
        assert rx(w4, "call.group.chat")["text"] == "riya here"
        assert client.get("/calls/group/active?convId=cv_weekend", headers=a1).json()["call"]["participants"] and \
            "usr_riya" not in {p["id"] for p in client.get("/calls/group/active?convId=cv_weekend", headers=a1).json()["call"]["participants"]}
        w1.send_json({"type": "call.group.leave", "callId": cid}); rx(w1, "call.group.left")
        assert rx(w4, "call.group.left")["userId"] == "u1"
        r.send_json({"type": "call.group.leave", "callId": cid}); rx(r, "call.group.left")
        w4.send_json({"type": "call.group.leave", "callId": cid}); rx(w4, "call.group.left")
        # the negatives: what each of the pair received from the other, over the whole call
        seen_u1 = drain(w1); seen_r = drain(r)
        assert not [m for m in seen_u1 if m.get("type") == "call.group.ring"]                                   # u1 was never rung by riya
        assert not [m for m in seen_u1 if m.get("type") in ("call.group.joined", "call.group.chat", "call.group.left") and "usr_riya" in (m.get("userId"), (m.get("user") or {}).get("id"), (m.get("from") or {}).get("id"))]
        assert not [m for m in seen_r if m.get("type") in ("call.group.joined", "call.group.chat", "call.group.left") and "u1" in (m.get("userId"), (m.get("user") or {}).get("id"), (m.get("from") or {}).get("id"))]


def test_blocked_with_is_one_rule_both_ways(client, riya):
    from app.v2common import blocked_with, blocked_between
    from app.db import SessionLocal
    client.post("/edges/block/u1", headers=riya, json={"on": True})
    with SessionLocal() as db:
        assert blocked_with(db, "usr_riya", ["u1", "u4", "usr_riya"]) == {"u1"} and blocked_with(db, "u1", ["usr_riya", "u4"]) == {"usr_riya"}
        assert all(blocked_between(db, "usr_riya", i) == (i in blocked_with(db, "usr_riya", ["u1", "u4"])) for i in ("u1", "u4"))
