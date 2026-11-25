"""Calls v2: ICE-restart renegotiation (call.reoffer / call.reanswer) and in-call status (call.state)."""
from tests.test_v5 import set_features
from tests.test_v6 import u, tok, recv_until


def _answered(rws, ws, cid):
    recv_until(rws, "hello"); recv_until(ws, "hello")
    rws.send_json({"type": "call.invite", "callId": cid, "to": "u1", "media": "video", "sdp": "v=0"}); recv_until(rws, "call.ringing"); recv_until(ws, "call.invite")


def test_reoffer_reanswer_and_state(client, riya, admin):
    a1 = u(client, "u1")
    with client.websocket_connect(f"/ws?token={tok(riya)}") as rws, client.websocket_connect(f"/ws?token={tok(a1)}") as ws:
        _answered(rws, ws, "call_v2a")
        # not live yet → renegotiation refused
        rws.send_json({"type": "call.reoffer", "callId": "call_v2a", "sdp": {"type": "offer", "sdp": "x"}}); assert recv_until(rws, "error")["code"] == "bad_state"
        ws.send_json({"type": "call.answer", "callId": "call_v2a", "sdp": "ans"}); recv_until(rws, "call.answer"); recv_until(ws, "call.answer")
        rws.send_json({"type": "call.reoffer", "callId": "call_v2a", "sdp": {"type": "offer", "sdp": "restart"}})
        assert recv_until(ws, "call.reoffer")["sdp"]["sdp"] == "restart"
        ws.send_json({"type": "call.reanswer", "callId": "call_v2a", "sdp": {"type": "answer", "sdp": "ok"}})
        assert recv_until(rws, "call.reanswer")["sdp"]["sdp"] == "ok"
        ws.send_json({"type": "call.state", "callId": "call_v2a", "state": {"muted": 1, "camOff": False, "evil": "x"}})
        assert recv_until(rws, "call.state")["state"] == {"muted": True, "camOff": False}
        rws.send_json({"type": "call.reoffer", "callId": "call_v2a"}); assert recv_until(rws, "error")["code"] == "bad_request"
    # admin switch off → renegotiation refused, status still relayed
    set_features(client, admin, callsV2=False)
    with client.websocket_connect(f"/ws?token={tok(riya)}") as rws, client.websocket_connect(f"/ws?token={tok(a1)}") as ws:
        _answered(rws, ws, "call_v2b")
        ws.send_json({"type": "call.answer", "callId": "call_v2b", "sdp": "ans"}); recv_until(rws, "call.answer")
        rws.send_json({"type": "call.reoffer", "callId": "call_v2b", "sdp": "x"}); assert recv_until(rws, "error")["code"] == "disabled"
        rws.send_json({"type": "call.state", "callId": "call_v2b", "state": {"reconnecting": True}}); assert recv_until(ws, "call.state")["state"] == {"reconnecting": True}
