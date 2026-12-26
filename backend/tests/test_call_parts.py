"""Call parts (15 Dec): a second caller, remind me, tell me when free. All OFF until the admin turns them on; each person's own switch counts too."""
from app import call_parts as P, models as M
from app.db import SessionLocal
from tests.test_v5 import set_features
from tests.test_v6 import u, tok, recv_until


def _ring(a, b, cid):
    a.send_json({"type": "call.invite", "callId": cid, "to": "u1", "media": "audio", "sdp": "v=0"}); recv_until(a, "call.ringing"); recv_until(b, "call.invite")

def _notices(uid, words):
    with SessionLocal() as db: return [n.title for n in db.query(M.Notice).filter(M.Notice.user_id == uid, M.Notice.kind == "call") if words in n.title]

def _off(client, who, part, v=False): assert client.patch("/me/hush-settings", headers=who, json={"callParts": {part: v}}).status_code == 200


def test_everything_is_off_and_refused(client, riya):
    from app.config_resolver import BASE
    assert all(BASE["features"][k] is False for k in P.PARTS); a1 = u(client, "u1")
    with client.websocket_connect(f"/ws?token={tok(riya)}") as rws, client.websocket_connect(f"/ws?token={tok(a1)}") as ws:
        recv_until(rws, "hello"); recv_until(ws, "hello"); _ring(rws, ws, "cp_off")
        ws.send_json({"type": "call.waiting", "callId": "cp_off"}); assert recv_until(ws, "error")["code"] == "disabled"
        ws.send_json({"type": "call.reject", "callId": "cp_off"}); recv_until(rws, "call.reject")
    assert client.post("/calls/cp_off/tell-free", headers=riya).status_code == 404
    assert client.post("/calls/cp_off/remind", headers=a1, json={"min": 10}).status_code == 404


def test_the_second_caller_is_told_only_that_the_person_speaks(client, riya, admin):
    set_features(client, admin, callWaiting=True, callHold=False, callsV2=True); a1 = u(client, "u1")
    with client.websocket_connect(f"/ws?token={tok(riya)}") as rws, client.websocket_connect(f"/ws?token={tok(a1)}") as ws:
        recv_until(rws, "hello"); recv_until(ws, "hello"); _ring(rws, ws, "cp_wait")
        rws.send_json({"type": "call.waiting", "callId": "cp_wait"}); assert recv_until(rws, "error")["code"] == "bad_state"      # only the one who is rung
        ws.send_json({"type": "call.waiting", "callId": "cp_wait", "with": "Meena"}); ev = recv_until(rws, "call.waiting"); ev.pop("seq", None); assert ev == {"type": "call.waiting", "callId": "cp_wait"}
        _off(client, a1, "callWaiting"); ws.send_json({"type": "call.waiting", "callId": "cp_wait"}); assert recv_until(ws, "error")["code"] == "disabled"      # their own switch
        _off(client, a1, "callWaiting", True); ws.send_json({"type": "call.answer", "callId": "cp_wait", "sdp": "a"}); recv_until(rws, "call.answer")
        ws.send_json({"type": "call.state", "callId": "cp_wait", "state": {"held": True}}); assert recv_until(rws, "call.state")["state"] == {"held": True}      # "hold and answer" needs a hold
        ws.send_json({"type": "call.end", "callId": "cp_wait"}); recv_until(rws, "call.end")


def test_told_once_when_free_and_never_past_hidden_presence(client, riya, admin):
    set_features(client, admin, callNoAnswer=True); a1 = u(client, "u1"); n0 = len(_notices("usr_riya", "is free now"))
    with client.websocket_connect(f"/ws?token={tok(riya)}") as rws, client.websocket_connect(f"/ws?token={tok(a1)}") as ws:
        recv_until(rws, "hello"); recv_until(ws, "hello"); _ring(rws, ws, "cp_free")
        ws.send_json({"type": "call.reject", "callId": "cp_free"}); recv_until(rws, "call.reject")
        assert client.post("/calls/cp_free/tell-free", headers=a1).status_code == 404      # not the caller
        _off(client, a1, "callNoAnswer"); assert client.post("/calls/cp_free/tell-free", headers=riya).status_code == 409
        _off(client, a1, "callNoAnswer", True); assert client.post("/calls/cp_free/tell-free", headers=riya).status_code == 200
        assert client.request("DELETE", "/calls/cp_free/tell-free", headers=riya).status_code == 200
        with SessionLocal() as db: assert db.get(M.KV, (P.NS, "free:u1")) is None
        assert client.post("/calls/cp_free/tell-free", headers=riya).status_code == 200
        _ring(rws, ws, "cp_free2"); ws.send_json({"type": "call.answer", "callId": "cp_free2", "sdp": "a"}); recv_until(rws, "call.answer")
        with SessionLocal() as db: assert P.free_now(db, "u1") == 0      # still speaking
        assert client.post("/calls/cp_free2/tell-free", headers=riya).status_code == 409      # that one was answered
        ws.send_json({"type": "call.end", "callId": "cp_free2"}); recv_until(ws, "call.end"); ws.send_json({"type": "ping"}); recv_until(ws, "pong")
        assert len(_notices("usr_riya", "is free now")) == n0 + 1
        with SessionLocal() as db: assert P.free_now(db, "u1") == 0
        assert client.post("/calls/cp_free/tell-free", headers=riya).status_code == 200      # asked, then the person hides: nobody is told
        _off(client, a1, "callNoAnswer")
        with SessionLocal() as db: assert P.free_now(db, "u1") == 0 and db.get(M.KV, (P.NS, "free:u1")) is None
    _off(client, a1, "callNoAnswer", True); assert len(_notices("usr_riya", "is free now")) == n0 + 1


def test_reminded_to_call_back_once(client, riya, admin):
    set_features(client, admin, callQuickReply=True); a1 = u(client, "u1")
    with client.websocket_connect(f"/ws?token={tok(riya)}") as rws, client.websocket_connect(f"/ws?token={tok(a1)}") as ws:
        recv_until(rws, "hello"); recv_until(ws, "hello"); _ring(rws, ws, "cp_rem")
        ws.send_json({"type": "call.reject", "callId": "cp_rem"}); recv_until(rws, "call.reject")
    assert client.post("/calls/cp_rem/remind", headers=riya, json={"min": 10}).status_code == 404
    assert client.post("/calls/cp_rem/remind", headers=a1, json={"min": 11}).status_code == 422
    client.post("/calls/cp_rem/remind", headers=a1, json={"min": 60}); at = client.post("/calls/cp_rem/remind", headers=a1, json={"min": 10}).json()["at"]
    with SessionLocal() as db:
        n0 = len(_notices("u1", " back")); ran = [P.run(db, at - 1), P.run(db, at), P.run(db, at + 3_600_000)]; assert ran == [0, 1, 0]
    assert len(_notices("u1", " back")) == n0 + 1


def test_a_third_person_comes_into_the_call(client, riya, admin):
    a1, a4 = u(client, "u1"), u(client, "u4"); set_features(client, admin, groupCalls=True, groupCallRooms=True, callAddPeople=False)
    with client.websocket_connect(f"/ws?token={tok(riya)}") as rws, client.websocket_connect(f"/ws?token={tok(a1)}") as ws, client.websocket_connect(f"/ws?token={tok(a4)}") as zws:
        for w in (rws, ws, zws): recv_until(w, "hello")
        _ring(rws, ws, "cp_add"); add = lambda who, i: client.post("/calls/cp_add/add", headers=who, json={"id": i})
        ws.send_json({"type": "call.answer", "callId": "cp_add", "sdp": "a"}); recv_until(rws, "call.answer"); r0 = add(riya, "u4"); assert r0.status_code == 404
        set_features(client, admin, callAddPeople=True); codes = [add(a4, "u4").status_code, add(riya, "u1").status_code, add(riya, "u2").status_code]; assert codes == [404, 400, 400]      # not in the call; in it already; not a friend
        r = add(riya, "u4"); assert r.status_code == 200, r.text
        g = r.json(); assert recv_until(ws, "call.grow")["callId"] == g["callId"] and recv_until(rws, "call.grow")["added"] and recv_until(zws, "call.group.ring")["callId"] == g["callId"]
        r1 = add(riya, "u4"); assert r1.status_code == 404      # that call is over
        ws.send_json({"type": "call.group.join", "callId": g["callId"]}); assert {p["id"] for p in recv_until(ws, "call.group.state")["participants"]} == {"usr_riya", "u1"}
        base = f"/calls/group/{g['callId']}"; assert client.put(f"{base}/lock", headers=a1, json={"on": True}).status_code == 403 and client.put(f"{base}/lock", headers=riya, json={"on": True}).json()["locked"] is True
        zws.send_json({"type": "call.group.join", "callId": g["callId"]}); assert recv_until(zws, "error")["code"] == "locked"
        assert client.post(f"{base}/ring", headers=riya, json={"id": "u4"}).status_code == 409      # locked: nobody is rung into a call they can't join
        client.put(f"{base}/lock", headers=riya, json={"on": False}); assert client.post(f"{base}/ring", headers=riya, json={"id": "u4"}).json() == {"ok": True, "asked": False}; recv_until(zws, "call.group.ring")
        assert client.post(f"{base}/ring", headers=riya, json={"id": "u1"}).status_code == 409 and client.post(f"{base}/ring", headers=riya, json={"id": "u6"}).status_code == 400
        zws.send_json({"type": "call.group.join", "callId": g["callId"]}); recv_until(zws, "call.group.state")
        assert client.post(f"{base}/mute-all", headers=riya).json()["people"] == 2; recv_until(ws, "call.group.mute"); recv_until(zws, "call.group.mute")
        for w in (rws, ws, zws): w.send_json({"type": "call.group.leave", "callId": g["callId"]})
        _ring(rws, ws, "cp_add2"); ws.send_json({"type": "call.answer", "callId": "cp_add2", "sdp": "a"}); recv_until(rws, "call.answer")
        again = client.post("/calls/cp_add2/add", headers=riya, json={"id": "u4"}).json(); assert again["convId"] == g["convId"] and again["callId"] != g["callId"]      # the same three: the same group


def test_call_board_lines_between_the_two(client, riya, admin):
    """Next phase 30 callBoard (OFF): both people on an answered call share lines; a third person and an unanswered call get nothing."""
    a1, a4 = u(client, "u1"), u(client, "u4")
    ids = {"riya": client.get("/me", headers=riya).json()["id"], "u1": client.get("/me", headers=a1).json()["id"]}
    with SessionLocal() as db:
        db.add(M.Call(id="cb_1", caller_id=ids["riya"], callee_id=ids["u1"], media="video", status="answered")); db.commit()
    line = {"color": "#112233", "width": 0.01, "points": [[0.1, 0.1], [0.5, 0.5]]}
    assert client.post("/calls/cb_1/board", headers=riya, json={"strokes": [line]}).status_code == 404          # switch off
    set_features(client, admin, callBoard=True)
    assert client.post("/calls/cb_1/board", headers=riya, json={"strokes": [line]}).json()["count"] == 1
    assert client.get("/calls/cb_1/board", headers=a4).status_code == 404                                      # not in the call
    got = client.get("/calls/cb_1/board", headers=a1).json(); assert len(got["lines"]) == 1 and got["lines"][0]["color"] == "#112233"
    assert client.get(f"/calls/cb_1/board?after={got['lines'][0]['at']}", headers=a1).json()["lines"] == []
    assert client.post("/calls/cb_1/board", headers=a1, json={"clear": True}).json()["count"] == 0
    with SessionLocal() as db: db.get(M.Call, "cb_1").status = "ringing"; db.commit()
    assert client.post("/calls/cb_1/board", headers=riya, json={"strokes": [line]}).status_code == 409

def test_call_agenda_caller_writes_both_read(client, riya, admin):
    """vl6 preview idea 11 callAgenda (OFF): the caller writes up to three points; both people read them; nobody else does."""
    a1, a4 = u(client, "u1"), u(client, "u4")
    ids = {"riya": client.get("/me", headers=riya).json()["id"], "u1": client.get("/me", headers=a1).json()["id"]}
    with SessionLocal() as db:
        db.add(M.Call(id="ca_1", caller_id=ids["riya"], callee_id=ids["u1"], media="voice", status="ringing")); db.commit()
    assert client.put("/calls/ca_1/agenda", headers=riya, json={"points": ["Rent"]}).status_code == 404        # switch off
    set_features(client, admin, callAgenda=True)
    assert client.put("/calls/ca_1/agenda", headers=riya, json={"points": ["  Rent  due ", "", "Trip"]}).json()["points"] == ["Rent due", "Trip"]
    assert client.put("/calls/ca_1/agenda", headers=a1, json={"points": ["x"]}).status_code == 404              # only the caller writes
    assert client.put("/calls/ca_1/agenda", headers=riya, json={"points": ["a", "b", "c", "d"]}).status_code == 422
    got = client.get("/calls/ca_1/agenda", headers=a1).json(); assert got == {"points": ["Rent due", "Trip"], "mine": False}
    assert client.get("/calls/ca_1/agenda", headers=a4).status_code == 404
