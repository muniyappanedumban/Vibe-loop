"""Reading with a token: the same answer as every signed-in request. Suspended, signed out (one device or all), deleted or unknown = nobody."""
import pytest
from app.db import SessionLocal
from app import models as M, routes_config as RC, routes_trust as RT
from app.security import decode_access
from tests.conftest import login


def _tok(h): return h["Authorization"]


def _do(how, uid, tok):
    with SessionLocal() as db:
        u = db.get(M.User, uid)
        if how == "suspended": u.suspended = True
        elif how == "all devices signed out": u.token_version = (u.token_version or 0) + 1
        elif how == "this device signed out": db.get(M.AuthSession, decode_access(tok[7:])["sid"]).revoked_at = M.now_ms()
        elif how == "deleted": u.settings = {**(u.settings or {}), "deletedAt": M.now_ms()}
        elif how == "session row gone": db.delete(db.get(M.AuthSession, decode_access(tok[7:])["sid"]))
        db.commit()


HOW = ["suspended", "all devices signed out", "this device signed out", "deleted", "session row gone"]


def _file(owner, status):
    with SessionLocal() as db: m = M.MediaFile(id="heldcanary1", owner_id=owner, mime="image/png", size=1, kind="image", scan_status=status); db.merge(m); db.commit()


def _held(tok):
    with SessionLocal() as db: return RT.can_view_held(db, db.get(M.MediaFile, "heldcanary1"), tok)


def _viewer(tok):
    with SessionLocal() as db: u = RC.optional_user(db, tok); return u and u.id


@pytest.mark.parametrize("how", HOW)
def test_staff_who_are_no_longer_signed_in_cannot_open_held_media(client, admin, how):
    _file("usr_riya", "blocked"); t = _tok(admin); uid = decode_access(t[7:])["sub"]; assert _held(t) is True
    _do(how, uid, t); assert _held(t) is False


@pytest.mark.parametrize("how", HOW)
def test_nor_the_owner_their_own_pending_file(client, riya, how):
    _file("usr_riya", "pending"); t = _tok(riya); assert _held(t) is True
    _do(how, "usr_riya", t); assert _held(t) is False


@pytest.mark.parametrize("how", HOW)
def test_a_viewer_who_is_no_longer_signed_in_is_nobody(client, riya, how):
    t = _tok(riya); assert _viewer(t) == "usr_riya"; _do(how, "usr_riya", t); assert _viewer(t) is None


@pytest.mark.parametrize("how", HOW)
def test_the_viewer_of_a_request_and_last_seen(client, riya, how):
    from app.middleware import touch_presence
    t = _tok(riya); assert touch_presence(t)["id"] == "usr_riya"; _do(how, "usr_riya", t)
    with SessionLocal() as db: db.get(M.User, "usr_riya").last_seen_at = 5; db.commit()
    assert touch_presence(t) is None
    with SessionLocal() as db: assert db.get(M.User, "usr_riya").last_seen_at == 5


@pytest.mark.parametrize("how", HOW)
def test_friends_only_things_need_a_viewer_who_is_signed_in(client, riya, how):
    """photo_visible asks the VIEWER of the request; a token that has ended gives none, and no token at all still works."""
    from app.middleware import touch_presence
    t = _tok(riya); assert client.get("/app-config", headers=riya).status_code == 200; _do(how, "usr_riya", t)
    assert touch_presence(t) is None and client.get("/app-config", headers=riya).status_code == 200 and client.get("/app-config").status_code == 200
    assert touch_presence("") is None


def test_who_may_is_unchanged(client, admin, riya):
    other = _tok(login(client, "u4@demo.vibeloop.app"))
    for st, want in (("pending", (True, True, False)), ("blocked", (True, False, False))):
        _file("usr_riya", st); assert (_held(_tok(admin)), _held(_tok(riya)), _held(other)) == want


@pytest.mark.parametrize("t", ["", "Bearer ", "Bearer x", "Bearer x.y.z", "Basic abc", "bearer x"])
def test_nonsense_is_nobody(client, t):
    _file("usr_riya", "pending"); assert _viewer(t) is None and _held(t) is False


@pytest.mark.parametrize("how", HOW)
def test_the_live_socket_refuses_too(client, riya, how):
    from app import realtime as RT2
    t = _tok(riya)[7:]; assert RT2._auth(t)[0] == "usr_riya"; _do(how, "usr_riya", "Bearer " + t)
    assert RT2._auth(t) == (None, False, 4403 if how == "suspended" else 4401)


def test_what_an_open_socket_does_when_its_device_is_signed_out(client, riya):
    """It recorded the old behaviour ("not closed, still gets events") and said to change it when the re-check is built: R114 socket port built it.
    Now: the next event is NOT delivered and the socket is closed with 4401."""
    from app import realtime as RT2
    from starlette.websockets import WebSocketDisconnect
    t = _tok(riya)[7:]
    with client.websocket_connect(f"/ws?token={t}") as ws:
        assert ws.receive_json()["type"] == "hello"; _do("this device signed out", "usr_riya", "Bearer " + t)
        RT2.hub.publish(["usr_riya"], {"type": "canary"})
        with pytest.raises(WebSocketDisconnect) as e: ws.receive_json()
        assert e.value.code == 4401


@pytest.mark.parametrize("how", HOW)
def test_an_open_socket_is_closed_by_the_recheck(client, riya, how, monkeypatch):
    from app import realtime as RT2
    from starlette.websockets import WebSocketDisconnect
    monkeypatch.setattr(RT2, "RECHECK_SPREAD_SEC", 0); t = _tok(riya)[7:]
    with client.websocket_connect(f"/ws?token={t}") as ws:
        assert ws.receive_json()["type"] == "hello" and RT2.recheck_once() == 0
        _do(how, "usr_riya", "Bearer " + t); assert RT2.recheck_once() == 1
        RT2.hub.publish(["usr_riya"], {"type": "canary"})          # after the decision nothing more reaches it
        with pytest.raises(WebSocketDisconnect) as e: ws.receive_json()
        assert e.value.code == (4403 if how == "suspended" else 4401)


def test_an_expired_token_closes_its_socket_and_others_stay(client, riya):
    from app import realtime as RT2
    other = login(client, "u4@demo.vibeloop.app")
    with client.websocket_connect(f"/ws?token={_tok(riya)[7:]}") as a, client.websocket_connect(f"/ws?token={_tok(other)[7:]}") as b:
        a.receive_json(); b.receive_json()
        with RT2.hub.lock: mine = next(iter(RT2.hub.conns["usr_riya"])); both = [c for s in RT2.hub.conns.values() for c in s]
        with SessionLocal() as db:
            assert RT2.ended(db, both) == []
            mine.exp = 1_000; assert RT2.ended(db, both, 1_000 + RT2.JWT_LEEWAY_SEC - 1) == [] and RT2.ended(db, both, 1_000 + RT2.JWT_LEEWAY_SEC) == [(mine, 4401)]; mine.exp = None; assert RT2.ended(db, both) == [(mine, 4401)]


def test_one_device_signed_out_leaves_the_other_open(client, riya):
    from app import realtime as RT2
    from types import SimpleNamespace as N
    two = login(client, "riya@vibeloop.app"); mk = lambda h: RT2.Conn(N(), None, "usr_riya", decode_access(_tok(h)[7:]))
    a, b = mk(riya), mk(two); _do("this device signed out", "usr_riya", _tok(riya))
    with SessionLocal() as db: assert RT2.ended(db, [a, b]) == [(a, 4401)]


def test_a_failing_check_closes_nobody_and_alarms_from_the_third_on(client, riya, monkeypatch, caplog):
    from app import realtime as RT2
    with client.websocket_connect(f"/ws?token={_tok(riya)[7:]}") as ws:
        ws.receive_json()
        with monkeypatch.context() as m:
            m.setattr(RT2, "ended", lambda *a: (_ for _ in ()).throw(RuntimeError("db"))); monkeypatch.setattr(RT2, "recheck_failed", 0)
            for n in range(1, 5):
                caplog.clear(); assert RT2.recheck_once() == -1 and ("ALARM" in caplog.text) == (n >= 3)
        RT2.hub.publish(["usr_riya"], {"type": "canary"}); assert ws.receive_json()["type"] == "canary"
        assert RT2.recheck_once() == 0 and RT2.recheck_failed == 0


def test_a_dead_socket_is_not_online_and_a_call_is_pushed(client, riya, monkeypatch):
    from app import realtime as RT2, push
    monkeypatch.setattr(RT2, "RECHECK_SPREAD_SEC", 30)      # still open for a while
    other = login(client, "u4@demo.vibeloop.app"); t = _tok(riya)[7:]
    with client.websocket_connect(f"/ws?token={t}") as ws:
        ws.receive_json(); assert RT2.hub.online("usr_riya")
        _do("this device signed out", "usr_riya", "Bearer " + t); assert RT2.recheck_once() == 1
        assert not RT2.hub.online("usr_riya") and RT2.hub.count() == (0, 0)
        sent = []; monkeypatch.setattr(push, "queue", lambda uid, kind, *a, **k: sent.append((uid, kind)))
        from app import calls
        with SessionLocal() as db: calls.handle(db, db.get(M.User, "u4"), "call.invite", {"type": "call.invite", "convId": "cv_u4", "to": "usr_riya", "media": "audio", "callId": "call_canary1", "sdp": "x"})
        assert any(u == "usr_riya" for u, _ in sent), sent


def test_a_loop_that_is_gone_leaves_nobody_online(client, riya, monkeypatch):
    import asyncio
    from app import realtime as RT2
    cl = decode_access(_tok(riya)[7:]); gone = asyncio.new_event_loop(); gone.close(); said = []
    monkeypatch.setattr(RT2, "_went_offline", lambda uid, ghost: said.append(uid))
    conns = [RT2.Conn(None, gone, "usr_riya", cl) for _ in range(3)]; [RT2.hub.add(c) for c in conns]
    _do("this device signed out", "usr_riya", _tok(riya)); assert RT2.recheck_once() == 3
    from tests.sock_tools import until
    assert not RT2.hub.online("usr_riya") and until(lambda: said) and until(lambda: len(said) > 1, 0.3) is False and said == ["usr_riya"]      # said by its own thread, once


def test_one_left_over_from_a_broken_round_is_taken_out(client, riya, monkeypatch):
    import asyncio
    from app import realtime as RT2
    monkeypatch.setattr(RT2, "_went_offline", lambda *a: None)
    gone = asyncio.new_event_loop(); gone.close(); c = RT2.Conn(None, gone, "usr_riya", decode_access(_tok(riya)[7:])); RT2.hub.add(c); c.dead = True
    RT2.recheck_once(); assert not RT2.hub.online("usr_riya")


def test_taken_out_twice_says_offline_once():
    from app import realtime as RT2
    h = RT2.Hub(); c = RT2.Conn(None, None, "x"); h.add(c); assert (h.remove(c), h.remove(c)) == (True, False)


def test_another_phone_stays_online(client, riya):
    from app import realtime as RT2
    two = login(client, "riya@vibeloop.app")
    with client.websocket_connect(f"/ws?token={_tok(riya)[7:]}") as a, client.websocket_connect(f"/ws?token={_tok(two)[7:]}") as b:
        a.receive_json(); b.receive_json(); _do("this device signed out", "usr_riya", _tok(riya)); assert RT2.recheck_once() == 1
        assert RT2.hub.online("usr_riya"); RT2.hub.publish(["usr_riya"], {"type": "canary"}); assert b.receive_json()["type"] == "canary"


def test_a_dead_thread_is_replaced(monkeypatch, caplog):
    import threading
    from app import realtime as RT2
    t = threading.Thread(target=lambda: None); t.start(); t.join(); monkeypatch.setattr(RT2, "_recheck", t)
    RT2.start_recheck(); assert RT2._recheck is not t and RT2._recheck.is_alive() and "ALARM" in caplog.text


def test_one_query_for_many_sockets(client, riya):
    from app import realtime as RT2
    from app.db import engine
    from sqlalchemy import event
    from types import SimpleNamespace as N
    cl = decode_access(_tok(riya)[7:]); conns = [RT2.Conn(N(), None, "usr_riya", cl) for _ in range(500)]; n = []; f = lambda *a: n.append(1)   # noqa: E731
    with SessionLocal() as db:
        db.connection(); event.listen(engine, "before_cursor_execute", f)
        try: assert RT2.ended(db, conns) == []
        finally: event.remove(engine, "before_cursor_execute", f)
    assert len(n) == 1


def test_the_same_answer_as_a_signed_in_request(client, riya):
    t = _tok(riya); _do("this device signed out", "usr_riya", t); assert client.get("/me", headers=riya).status_code == 401 and _viewer(t) is None


def _queries(client, h):
    from app.db import engine
    from sqlalchemy import event
    n = []; f = lambda c, cur, st, *a: n.append(st)   # noqa: E731
    client.get("/me/2fa", headers=h); event.listen(engine, "before_cursor_execute", f)
    try: assert client.get("/me/2fa", headers=h).status_code == 200
    finally: event.remove(engine, "before_cursor_execute", f)
    return n


def test_the_viewer_costs_one_more_query_at_most(client, riya, monkeypatch):
    from app import middleware
    n = _queries(client, riya); now = len(n)
    monkeypatch.setattr(middleware, "touch_presence", lambda a: None); without = len(_queries(client, riya))
    print("queries of a small signed-in request:", now, "without the viewer lookup:", without)
    assert now - without <= 2, n        # the person (as before) and the session (new)


@pytest.mark.parametrize("how", [None, *HOW])
def test_a_friends_only_photo_needs_a_viewer_who_is_signed_in(client, riya, how):
    """The middleware's viewer and photo_visible together, without a route in between."""
    from app.middleware import VIEWER, touch_presence
    from app.v2common import photo_visible
    t = _tok(riya)
    with SessionLocal() as db:
        for a, b in (("usr_riya", "u4"), ("u4", "usr_riya")): db.merge(M.Friend(user_id=a, friend_id=b))
        x = db.get(M.User, "u4"); x.settings = {**(x.settings or {}), "hush": {**((x.settings or {}).get("hush") or {}), "photoVisibility": "friends"}}; db.commit()
    if how: _do(how, "usr_riya", t)
    v = VIEWER.set(touch_presence(t))
    try:
        with SessionLocal() as db: assert photo_visible(db.get(M.User, "u4")) is (how is None)
    finally: VIEWER.reset(v)
