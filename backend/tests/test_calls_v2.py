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
        rws.send_json({"type": "call.state", "callId": "call_v2b", "state": {"reconnecting": True, "sharing": 1}}); assert recv_until(ws, "call.state")["state"] == {"reconnecting": True, "sharing": True}


def test_a_phone_woken_by_the_notification_gets_the_ring(client, riya):
    a1 = u(client, "u1")
    with client.websocket_connect(f"/ws?token={tok(riya)}") as rws:
        recv_until(rws, "hello"); rws.send_json({"type": "call.invite", "callId": "call_wake", "to": "u1", "media": "video", "sdp": "v=0"}); recv_until(rws, "call.ringing")
        with client.websocket_connect(f"/ws?token={tok(a1)}") as ws:      # opened after the ring
            recv_until(ws, "hello")
            ws.send_json({"type": "call.again", "callId": "call_wake", "sdp": "x"}); assert recv_until(ws, "error")["code"] == "bad_state"      # only the caller offers
            ws.send_json({"type": "call.wake", "callId": "call_wake"}); assert recv_until(rws, "call.wake")["callId"] == "call_wake"
            rws.send_json({"type": "call.again", "callId": "call_wake", "sdp": "v=1"}); ev = recv_until(ws, "call.invite"); assert (ev["sdp"], ev["media"], ev["from"]["id"]) == ("v=1", "video", "usr_riya")
            ws.send_json({"type": "call.answer", "callId": "call_wake", "sdp": "ans"}); recv_until(rws, "call.answer")
            ws.send_json({"type": "call.wake", "callId": "call_wake"}); assert recv_until(ws, "error")["code"] == "bad_state"
            rws.send_json({"type": "call.end", "callId": "call_wake"})


def test_hold_follows_its_switch_and_can_always_be_let_go(client, riya, admin):
    a1 = u(client, "u1")
    for on in (False, True):
        set_features(client, admin, callsV2=True, callHold=on); cid = f"call_hold{int(on)}"
        with client.websocket_connect(f"/ws?token={tok(riya)}") as rws, client.websocket_connect(f"/ws?token={tok(a1)}") as ws:
            _answered(rws, ws, cid)
            ws.send_json({"type": "call.answer", "callId": cid, "sdp": "ans"}); recv_until(rws, "call.answer")
            rws.send_json({"type": "call.state", "callId": cid, "state": {"held": True}})
            if on: assert recv_until(ws, "call.state")["state"] == {"held": True}
            else: assert recv_until(rws, "error")["code"] == "disabled"
            rws.send_json({"type": "call.state", "callId": cid, "state": {"held": False}}); assert recv_until(ws, "call.state")["state"] == {"held": False}
            ws.send_json({"type": "call.state", "callId": cid, "state": {"ask": True}}); assert recv_until(rws, "call.state")["state"] == {"ask": True}      # "are you still on hold?", after a lost connection
            rws.send_json({"type": "call.end", "callId": cid}); recv_until(ws, "call.end")


def test_admin_switches_calls_per_app_account_type_and_plan(client, riya, admin, monkeypatch):
    """R132 screen 54: ordinary config layers; a call that is on can always be hung up."""
    from app import config, models as M
    from app.cache import cache
    from app.calls import may_start
    from app.db import SessionLocal
    from app.config_resolver import forget_plan
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    def layer(key, on):
        r = client.put(f"/admin/config/{key}", headers=admin, json={"features": {"calls": on}}); assert r.status_code == 200, r.text
        cache.clear()
    def ok(uid="usr_riya", **m):
        with SessionLocal() as db: return may_start(db, db.get(M.User, uid), m, "calls")
    assert ok() and ok(app="glow")
    layer("mode:glow", False); assert ok() and ok(app="hush") and not ok(app="glow"); layer("mode:glow", True)
    layer("acct:professional", False); assert ok()
    with SessionLocal() as db: db.merge(M.KV(ns="acct_mode", key="u1", value={"mode": "professional"})); db.commit()
    assert not ok("u1", app="hush") and ok()
    a1 = u(client, "u1")
    with client.websocket_connect(f"/ws?token={tok(riya)}") as rws, client.websocket_connect(f"/ws?token={tok(a1)}") as ws:
        recv_until(rws, "hello"); recv_until(ws, "hello")
        rws.send_json({"type": "call.invite", "callId": "call_off1", "to": "u1", "media": "audio", "sdp": "v=0"}); assert recv_until(rws, "error")["code"] == "call_not_allowed"
        layer("acct:professional", True)
        rws.send_json({"type": "call.invite", "callId": "call_off2", "to": "u1", "media": "audio", "sdp": "v=0"}); recv_until(rws, "call.ringing"); recv_until(ws, "call.invite")
        layer("acct:professional", False)
        ws.send_json({"type": "call.reject", "callId": "call_off2"}); assert recv_until(rws, "call.reject")["status"] == "rejected"
    layer("acct:professional", True); layer("plan:pro_c", False)
    with SessionLocal() as db:
        db.add(M.Subscription(user_id="usr_riya", plan_id="pro_c", status="active", renews_at=M.now_ms() + 86_400_000, order_id="t_calls")); db.commit(); forget_plan("usr_riya")
    assert not ok()
    assert client.put("/admin/config/acct:other", headers=admin, json={"features": {"calls": False}}).status_code == 400
