"""L673: switch a live voice call to video (features.callVideoUpgrade, OFF; needs callsV2 for the renegotiation)."""
from tests.test_v5 import set_features
from tests.test_v6 import u, tok, recv_until


def _live(client, rws, ws, cid):
    recv_until(rws, "hello"); recv_until(ws, "hello")
    rws.send_json({"type": "call.invite", "callId": cid, "to": "u1", "media": "audio", "sdp": "v=0"}); recv_until(rws, "call.ringing"); recv_until(ws, "call.invite")
    ws.send_json({"type": "call.answer", "callId": cid, "sdp": "ans"}); recv_until(rws, "call.answer"); recv_until(ws, "call.answer")


def test_off_by_default_the_video_ask_is_refused(client, riya, admin):
    a1 = u(client, "u1"); set_features(client, admin, callsV2=True)
    with client.websocket_connect(f"/ws?token={tok(riya)}") as rws, client.websocket_connect(f"/ws?token={tok(a1)}") as ws:
        _live(client, rws, ws, "call_up0")
        rws.send_json({"type": "call.state", "callId": "call_up0", "state": {"video": True}}); assert recv_until(rws, "error")["code"] == "disabled"
        rws.send_json({"type": "call.end", "callId": "call_up0"}); recv_until(ws, "call.end")


def test_on_the_other_side_is_told_and_the_call_log_says_video(client, riya, admin):
    a1 = u(client, "u1"); set_features(client, admin, callsV2=True, callVideoUpgrade=True)
    try:
        with client.websocket_connect(f"/ws?token={tok(riya)}") as rws, client.websocket_connect(f"/ws?token={tok(a1)}") as ws:
            _live(client, rws, ws, "call_up1")
            rws.send_json({"type": "call.reoffer", "callId": "call_up1", "sdp": {"type": "offer", "sdp": "with-video"}})
            assert recv_until(ws, "call.reoffer")["sdp"]["sdp"] == "with-video"            # the same renegotiation path as a network restart
            rws.send_json({"type": "call.state", "callId": "call_up1", "state": {"video": True}})
            assert recv_until(ws, "call.state")["state"] == {"video": True}
            rws.send_json({"type": "call.end", "callId": "call_up1"}); recv_until(ws, "call.end")
        from app import models as M
        from app.db import SessionLocal
        with SessionLocal() as db: assert db.get(M.Call, "call_up1").media == "video"
    finally:
        set_features(client, admin, callVideoUpgrade=False)
