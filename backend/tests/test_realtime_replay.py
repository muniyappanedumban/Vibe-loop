"""ONE LIST 138: after a reconnect a socket gets what it missed, in order, then live frames; a gap older than the buffer
says {"type": "resync"}; moment-only frames (typing, presence, calls) carry no seq and are never replayed."""
from app import realtime as RT
from tests.test_v6 import u, tok, recv_until


def send(client, h, text): return client.post("/conv/cv_u1/messages", headers=h, json={"text": text}).json()


def test_lasting_frames_carry_an_increasing_seq_and_moment_ones_none(client, riya):
    a1 = u(client, "u1")
    with client.websocket_connect(f"/ws?token={tok(a1)}") as ws:
        recv_until(ws, "hello"); send(client, riya, "one"); send(client, riya, "two")
        x, y = recv_until(ws, "message.new"), recv_until(ws, "message.new")
        assert isinstance(x["seq"], int) and y["seq"] == x["seq"] + 1 and [x["message"]["text"], y["message"]["text"]] == ["one", "two"]
    assert RT.ephemeral({"type": "typing"}) and RT.ephemeral({"type": "call.ice"}) and not RT.ephemeral({"type": "message.new"})


def test_reconnect_with_since_replays_the_missed_in_order(client, riya):
    a1 = u(client, "u1")
    with client.websocket_connect(f"/ws?token={tok(a1)}") as ws:
        h = recv_until(ws, "hello"); send(client, riya, "seen"); last = recv_until(ws, "message.new")["seq"]
    for t in ("missed 1", "missed 2", "missed 3"): send(client, riya, t)      # offline: nobody is connected for u1
    with client.websocket_connect(f"/ws?token={tok(a1)}&since={last}") as ws:
        h = ws.receive_json(); assert h["type"] == "hello" and h["replay"] is True and h["seq"] >= last + 3
        got = [recv_until(ws, "message.new") for _ in range(3)]
        assert [g["message"]["text"] for g in got] == ["missed 1", "missed 2", "missed 3"] and [g["seq"] for g in got] == [last + 1, last + 2, last + 3]
        send(client, riya, "live"); live = recv_until(ws, "message.new"); assert live["message"]["text"] == "live" and live["seq"] == last + 4


def test_up_to_date_gets_nothing_and_a_hole_asks_for_a_resync(client, riya, monkeypatch):
    a1 = u(client, "u1")
    with client.websocket_connect(f"/ws?token={tok(a1)}") as ws:
        recv_until(ws, "hello"); send(client, riya, "x"); last = recv_until(ws, "message.new")["seq"]
    with client.websocket_connect(f"/ws?token={tok(a1)}&since={last}") as ws:
        h = ws.receive_json(); assert h["replay"] is True and h["seq"] == last
        ws.send_json({"type": "ping"}); assert ws.receive_json()["type"] == "pong"      # nothing was waiting before the pong
    monkeypatch.setattr(RT, "REPLAY_MAX", 2); RT.hub.bufs.pop("u1", None)            # a small buffer loses the oldest
    for i in range(4): send(client, riya, f"y{i}")
    with client.websocket_connect(f"/ws?token={tok(a1)}&since={last}") as ws:
        h = ws.receive_json(); assert h["replay"] is False and ws.receive_json() == {"type": "resync", "seq": h["seq"]}
    with client.websocket_connect(f"/ws?token={tok(a1)}&since=999999999") as ws:      # a number from an earlier server life
        assert ws.receive_json()["replay"] is False and ws.receive_json()["type"] == "resync"


def test_old_frames_are_not_replayed(client, riya, monkeypatch):
    a1 = u(client, "u1")
    with client.websocket_connect(f"/ws?token={tok(a1)}") as ws:
        recv_until(ws, "hello"); send(client, riya, "x"); last = recv_until(ws, "message.new")["seq"]
    send(client, riya, "old"); monkeypatch.setattr(RT, "REPLAY_MS", -1)        # everything is now too old
    with client.websocket_connect(f"/ws?token={tok(a1)}&since={last}") as ws:
        assert ws.receive_json()["replay"] is False and ws.receive_json()["type"] == "resync"


def test_without_since_nothing_changes_for_the_current_app(client, riya):
    a1 = u(client, "u1")
    with client.websocket_connect(f"/ws?token={tok(a1)}") as ws:
        h = ws.receive_json(); assert h["type"] == "hello" and "replay" not in h
