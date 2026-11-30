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
        assert isinstance(x["seq"], int) and y["seq"] > x["seq"] and [x["message"]["text"], y["message"]["text"]] == ["one", "two"]
    assert RT.ephemeral({"type": "typing"}) and RT.ephemeral({"type": "call.ice"}) and not RT.ephemeral({"type": "message.new"})


def test_reconnect_with_since_replays_the_missed_in_order(client, riya):
    a1 = u(client, "u1")
    with client.websocket_connect(f"/ws?token={tok(a1)}") as ws:
        h = recv_until(ws, "hello"); ep = h["epoch"]; send(client, riya, "seen"); last = recv_until(ws, "message.new")["seq"]
    for t in ("missed 1", "missed 2", "missed 3"): send(client, riya, t)      # offline: nobody is connected for u1
    with client.websocket_connect(f"/ws?token={tok(a1)}&since={ep}:{last}") as ws:
        h = ws.receive_json(); assert h["type"] == "hello" and h["replay"] is True and h["seq"] >= last + 3
        frames = []
        while len([f for f in frames if f["type"] == "message.new"]) < 3: frames.append(ws.receive_json())
        seqs = [f["seq"] for f in frames]; assert seqs == list(range(last + 1, last + 1 + len(seqs)))      # every missed lasting frame, none skipped, in order
        assert [f["message"]["text"] for f in frames if f["type"] == "message.new"] == ["missed 1", "missed 2", "missed 3"]
        send(client, riya, "live"); live = recv_until(ws, "message.new"); assert live["message"]["text"] == "live" and live["seq"] > seqs[-1]


def test_up_to_date_gets_nothing_and_a_hole_asks_for_a_resync(client, riya, monkeypatch):
    a1 = u(client, "u1")
    with client.websocket_connect(f"/ws?token={tok(a1)}") as ws:
        ep = recv_until(ws, "hello")["epoch"]; send(client, riya, "x"); last = recv_until(ws, "message.new")["seq"]
    with client.websocket_connect(f"/ws?token={tok(a1)}&since={ep}:{last}") as ws:
        h = ws.receive_json(); assert h["replay"] is True and h["seq"] == last
        ws.send_json({"type": "ping"}); assert ws.receive_json()["type"] == "pong"      # nothing was waiting before the pong
    monkeypatch.setattr(RT, "REPLAY_MAX", 2); RT.hub.bufs.pop("u1", None)            # a small buffer loses the oldest
    for i in range(4): send(client, riya, f"y{i}")
    with client.websocket_connect(f"/ws?token={tok(a1)}&since={ep}:{last}") as ws:
        h = ws.receive_json(); assert h["replay"] is False and ws.receive_json() == {"type": "resync", "seq": h["seq"]}
    with client.websocket_connect(f"/ws?token={tok(a1)}&since={ep}:999999999") as ws:      # a number from an earlier server life
        assert ws.receive_json()["replay"] is False and ws.receive_json()["type"] == "resync"


def test_old_frames_are_not_replayed(client, riya, monkeypatch):
    a1 = u(client, "u1")
    with client.websocket_connect(f"/ws?token={tok(a1)}") as ws:
        ep = recv_until(ws, "hello")["epoch"]; send(client, riya, "x"); last = recv_until(ws, "message.new")["seq"]
    send(client, riya, "old"); monkeypatch.setattr(RT, "REPLAY_MS", -1)        # everything is now too old
    with client.websocket_connect(f"/ws?token={tok(a1)}&since={ep}:{last}") as ws:
        assert ws.receive_json()["replay"] is False and ws.receive_json()["type"] == "resync"


def test_without_since_nothing_changes_for_the_current_app(client, riya):
    a1 = u(client, "u1")
    with client.websocket_connect(f"/ws?token={tok(a1)}") as ws:
        h = ws.receive_json(); assert h["type"] == "hello" and "replay" not in h and h["epoch"]


def test_a_since_from_another_numbering_asks_for_a_resync(client, riya):     # vibeloop3 R2: another process, or a restart
    a1 = u(client, "u1")
    with client.websocket_connect(f"/ws?token={tok(a1)}") as ws:
        ep = recv_until(ws, "hello")["epoch"]; send(client, riya, "x"); last = recv_until(ws, "message.new")["seq"]
    plain = [] if RT.REDIS_URL else [str(last)]                          # a plain number is trusted only with Redis (shared numbering)
    for since in (f"other:{last}", "junk", f"{ep}:-3", *plain):
        with client.websocket_connect(f"/ws?token={tok(a1)}&since={since}") as ws:
            h = ws.receive_json(); assert h["replay"] is False and ws.receive_json()["type"] == "resync", since
    from app.realtime import parse_since
    assert parse_since("", "e") is None and parse_since("e:5", "e") == 5 and parse_since("f:5", "e") == -1
    assert parse_since("5", "e") == (5 if RT.REDIS_URL else -1)
