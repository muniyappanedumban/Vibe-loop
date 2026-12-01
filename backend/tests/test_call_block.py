"""A block during a 1:1 call ends it for both and stops every later frame; hanging up still works."""
import pytest
from tests.test_v6 import u, tok, recv_until
from app import models as M
from app.db import SessionLocal


def _status(cid):
    with SessionLocal() as db: return db.get(M.Call, cid).status


def _quiet(ws):
    """Nothing was relayed: the next thing this socket sees is the answer to its own ping."""
    ws.send_json({"type": "ping"}); seen = []
    for _ in range(20):
        e = ws.receive_json()
        if e["type"] == "pong": return [x for x in seen if x.startswith("call.")]
        seen.append(e["type"])
    raise AssertionError("no pong")


def _ring(rws, ws, cid):
    recv_until(rws, "hello"); recv_until(ws, "hello")
    rws.send_json({"type": "call.invite", "callId": cid, "to": "u1", "media": "audio", "sdp": "v=0"}); recv_until(rws, "call.ringing"); recv_until(ws, "call.invite")


@pytest.mark.parametrize("blocker", ["riya", "u1"])
@pytest.mark.parametrize("answered", [True, False])
def test_block_ends_the_call_and_refuses_later_frames(client, riya, blocker, answered):
    a1 = u(client, "u1"); cid = f"call_blk_{blocker}_{int(answered)}"
    with client.websocket_connect(f"/ws?token={tok(riya)}") as rws, client.websocket_connect(f"/ws?token={tok(a1)}") as ws:
        _ring(rws, ws, cid)
        if answered:
            ws.send_json({"type": "call.answer", "callId": cid, "sdp": "a"}); recv_until(rws, "call.answer"); recv_until(ws, "call.answer")
        h, target = (riya, "u1") if blocker == "riya" else (a1, "usr_riya")
        with SessionLocal() as db: before = db.query(M.Notice).filter(M.Notice.kind == "call").count()
        assert client.post(f"/edges/block/{target}", headers=h).json()["on"] is True
        assert "by" not in recv_until(rws, "call.end"); recv_until(ws, "call.end")
        assert _status(cid) == "ended"
        for me, other in ((rws, ws), (ws, rws)):
            for f in ({"type": "call.ice", "candidate": "x"}, {"type": "call.answer", "sdp": "x"}, {"type": "call.reoffer", "sdp": "x"},
                      {"type": "call.reanswer", "sdp": "x"}, {"type": "call.state", "state": {"muted": True}}):
                me.send_json({**f, "callId": cid}); assert recv_until(me, "error")["ref"] == f["type"]
            me.send_json({"type": "call.end", "callId": cid}); assert recv_until(me, "call.end")["status"] == "ended"
            assert _quiet(other) == []
        with SessionLocal() as db: assert db.query(M.Notice).filter(M.Notice.kind == "call").count() == before   # no missed-call notice


def test_a_frame_after_a_block_the_endpoint_missed_still_ends_it(client, riya):
    a1 = u(client, "u1")
    with client.websocket_connect(f"/ws?token={tok(riya)}") as rws, client.websocket_connect(f"/ws?token={tok(a1)}") as ws:
        _ring(rws, ws, "call_blk_direct")
        with SessionLocal() as db: db.add(M.Edge(user_id="u1", kind="block", target="usr_riya")); db.commit()
        rws.send_json({"type": "call.ice", "callId": "call_blk_direct", "candidate": "x"})
        recv_until(ws, "call.end"); assert _status("call_blk_direct") == "ended" and "call.ice" not in _quiet(ws)


def test_unblocking_does_not_revive_the_call_and_others_are_untouched(client, riya):
    with SessionLocal() as db:
        db.add_all([M.Call(id="call_blk_x", caller_id="usr_riya", callee_id="u1", media="audio", status="answered"),
                    M.Call(id="call_blk_y", caller_id="usr_riya", callee_id="u2", media="audio", status="answered")]); db.commit()
    client.post("/edges/block/u1", headers=riya); client.post("/edges/block/u1", headers=riya)
    assert _status("call_blk_x") == "ended" and _status("call_blk_y") == "answered"


def test_a_failure_while_ending_calls_never_undoes_the_block(client, riya, monkeypatch):
    from app import calls
    def boom(*a): raise RuntimeError("x")
    monkeypatch.setattr(calls, "end_between", boom)
    assert client.post("/edges/block/u1", headers=riya).json()["on"] is True
    with SessionLocal() as db: assert db.get(M.Edge, ("usr_riya", "block", "u1"))


def test_after_unblocking_the_old_call_stays_dead(client, riya):
    a1 = u(client, "u1")
    with client.websocket_connect(f"/ws?token={tok(riya)}") as rws, client.websocket_connect(f"/ws?token={tok(a1)}") as ws:
        _ring(rws, ws, "call_blk_old")
        client.post("/edges/block/u1", headers=riya); recv_until(rws, "call.end"); recv_until(ws, "call.end")
        client.post("/edges/block/u1", headers=riya)
        rws.send_json({"type": "call.ice", "callId": "call_blk_old", "candidate": "x"})
        rws.send_json({"type": "ping"}); recv_until(rws, "pong"); assert _quiet(ws) == []
        ws.send_json({"type": "call.answer", "callId": "call_blk_old", "sdp": "a"}); assert recv_until(ws, "error")["code"] == "bad_state"
