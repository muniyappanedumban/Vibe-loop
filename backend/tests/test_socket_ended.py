"""An open /ws whose sign-in has ended: nothing more is sent to it, nothing it sends is handled, and it is closed. Asked before each frame and each delivery."""
import json
import threading
import time
import pytest
from starlette.websockets import WebSocketDisconnect
from app import models as M, realtime as RT
from app.db import SessionLocal
from app.security import decode_access
from tests.conftest import login
from tests.sock_tools import recv, until

ME, MAIL = "usr_riya", "riya@vibeloop.app"
def claims(h): return decode_access(h["Authorization"][7:])
def sock(client, h): return client.websocket_connect("/ws?token=" + h["Authorization"][7:])
def my_conns():
    with RT.hub.lock: return list(RT.hub.conns.get(ME, ()))
def closed(ws, code):
    with pytest.raises(WebSocketDisconnect) as e: recv(ws)
    assert e.value.code == code

def logout(client, h, other): assert client.post("/auth/logout", headers=h).status_code == 200
def logout_all(client, h, other): assert client.post("/auth/logout-all", headers=other).status_code == 200
def one_revoked(client, h, other): assert client.delete(f"/me/sessions/{claims(h)['sid']}", headers=other).status_code == 200
def others_revoked(client, h, other): assert client.post("/me/sessions/revoke-others", headers=other).status_code == 200
def new_password_or_recovery(client, h, other):
    """The step that a recovery takes (_signout_others). No route at this base changes a password."""
    from app.routes_recovery import _signout_others
    with SessionLocal() as db: _signout_others(db, db.get(M.User, ME)); db.commit()
def suspended(client, h, other):
    with SessionLocal() as db: db.get(M.User, ME).suspended = True; db.commit()
def erased(client, h, other):
    """What purge_user leaves behind: suspended, another token version, deletedAt."""
    with SessionLocal() as db: u = db.get(M.User, ME); u.suspended = True; u.token_version = (u.token_version or 0) + 1; u.settings = {"deletedAt": M.now_ms()}; db.commit()
def deleted_mark_only(client, h, other):
    with SessionLocal() as db: u = db.get(M.User, ME); u.settings = {**(u.settings or {}), "deletedAt": M.now_ms()}; db.commit()
def off(client, h, other):
    """As the review account's "off" does it: all sessions and the token version."""
    from app.session_end import end
    with SessionLocal() as db: u = db.get(M.User, ME); end(db, ME, tell=False); u.token_version = (u.token_version or 0) + 1; db.commit()
WAYS = [logout, logout_all, one_revoked, others_revoked, new_password_or_recovery, suspended, erased, deleted_mark_only, off]
code_of = lambda how: 4403 if how in (suspended, erased) else 4401      # 4403 = don't renew, 4401 = the sign-in is over. At connecting the token version is asked first, so an erased one gets 4401 there

@pytest.mark.parametrize("how", WAYS, ids=lambda f: f.__name__)
def test_a_delivery_after_the_end_is_not_sent(client, riya, monkeypatch, how):
    monkeypatch.setattr(RT, "RECHECK_SPREAD_SEC", 0); other = login(client, MAIL)
    with sock(client, riya) as ws:
        assert recv(ws)["type"] == "hello"
        RT.hub.deliver_local([ME], {"type": "before"}); assert recv(ws)["type"] == "before"
        how(client, riya, other)
        RT.hub.deliver_local([ME], {"type": "after"})
        while True:      # what the way itself sends (a notice) was published after its commit, so nothing may come
            try: got = recv(ws)
            except WebSocketDisconnect as e: assert e.code == code_of(how); break
            pytest.fail(f"sent after the end: {got['type']}")
    assert until(lambda: not RT.hub.online(ME))

@pytest.mark.parametrize("how", WAYS, ids=lambda f: f.__name__)
def test_a_frame_after_the_end_is_not_handled(client, riya, monkeypatch, how):
    seen = []; real = RT.handle; monkeypatch.setattr(RT, "handle", lambda uid, m: seen.append(m["type"]) or real(uid, m)); other = login(client, MAIL)
    monkeypatch.setattr(RT.hub, "publish", lambda *a: None)      # only the frame may notice it
    with sock(client, riya) as ws:
        recv(ws); ws.send_json({"type": "ping"}); assert recv(ws)["type"] == "pong" and seen == ["ping"]
        how(client, riya, other); ws.send_json({"type": "ping"}); closed(ws, code_of(how))
    assert seen == ["ping"] and until(lambda: not RT.hub.online(ME))

def test_an_answer_is_not_sent_when_it_ended_while_the_frame_was_handled(client, riya, monkeypatch):
    def slow(uid, m): new_password_or_recovery(None, None, None); return {"type": "secret"}
    monkeypatch.setattr(RT, "handle", slow); monkeypatch.setattr(RT.hub, "publish", lambda *a: None)
    with sock(client, riya) as ws: recv(ws); ws.send_json({"type": "x"}); closed(ws, 4401)

def test_nonsense_from_an_ended_one_gets_no_answer(client, riya, monkeypatch):
    monkeypatch.setattr(RT.hub, "publish", lambda *a: None)
    with sock(client, riya) as ws:
        recv(ws); ws.send_text("nonsense"); assert recv(ws)["code"] == "bad_frame"
        new_password_or_recovery(None, None, None); ws.send_text("nonsense"); closed(ws, 4401)

def test_the_other_phone_stays_and_is_still_told(client, riya, monkeypatch):
    monkeypatch.setattr(RT, "RECHECK_SPREAD_SEC", 0); other = login(client, MAIL)
    with sock(client, riya) as a, sock(client, other) as b:
        recv(a); recv(b); one_revoked(client, riya, other)
        RT.hub.deliver_local([ME], {"type": "canary"}); closed(a, 4401)
        while (t := recv(b)["type"]) != "canary": assert t == "notice.new"
        assert until(lambda: len(my_conns()) == 1) and RT.hub.online(ME)

def test_an_event_from_another_process_is_asked_too(client, riya, monkeypatch):
    """The Redis subscriber calls deliver_local with what it got. The end is only in the database: this process wasn't told of it."""
    monkeypatch.setattr(RT, "RECHECK_SPREAD_SEC", 0)
    with sock(client, riya) as ws:
        recv(ws); new_password_or_recovery(None, None, None)
        d = json.loads(json.dumps({"to": [ME], "evt": {"type": "from-redis"}, "node": "other"})); RT.hub.deliver_local(d["to"], d["evt"]); closed(ws, 4401)

# ---- the queue, the cost and what happens without a database (no socket needed)
class Fake:
    """Stands for a socket and its loop: what is sent and closed is written down."""
    def __init__(self, h, loop): self.sent, self.closed = [], []; self.c = RT.Conn(self, loop, ME, claims(h))
    async def send_text(self, t): self.sent.append(json.loads(t)["type"])
    async def close(self, code): self.closed.append(code)

@pytest.fixture()
def hub(monkeypatch):
    import asyncio
    h = RT.Hub(); loop = asyncio.new_event_loop(); t = threading.Thread(target=loop.run_forever, daemon=True); t.start()
    monkeypatch.setattr(RT, "hub", h); monkeypatch.setattr(RT, "RECHECK_SPREAD_SEC", 0); monkeypatch.setattr(RT, "_went_offline", lambda *a: None); monkeypatch.setattr(RT, "_came_online", lambda *a: None); h.loop = loop
    yield h
    loop.call_soon_threadsafe(loop.stop); t.join(5)

def test_one_question_for_a_batch_and_the_order_stays(client, riya, hub, monkeypatch):
    fs = [Fake(riya, hub.loop) for _ in range(3)]; [hub.add(f.c) for f in fs]; n, real = [], RT.ended
    monkeypatch.setattr(RT, "ended", lambda db, cs: n.append(len(cs)) or real(db, cs))
    hub.deliver([RT.pack([ME], {"type": str(i)}) for i in range(200)])
    assert n == [3] and until(lambda: all(len(f.sent) == 200 for f in fs)) and all(f.sent == [str(i) for i in range(200)] for f in fs)

def test_nobody_here_asks_nothing(client, hub, monkeypatch):
    monkeypatch.setattr(RT, "ended", lambda *a: pytest.fail("asked")); hub.deliver_local(["nobody"], {"type": "x"})
    assert hub.waiting.empty() and hub.sender is None and len(hub.events) == 1

def test_publishing_asks_nothing_itself(client, riya, hub, monkeypatch):
    """It is called inside commits: a query there would need a second connection."""
    f = Fake(riya, hub.loop); hub.add(f.c); monkeypatch.setattr(hub, "_start_sender", lambda: True); monkeypatch.setattr(RT, "ended", lambda *a: pytest.fail("asked"))
    hub.deliver_local([ME], {"type": "x"}); assert hub.waiting.qsize() == 1 and f.sent == [] and hub.stats()["waiting"] == 1 and hub.stats()["waitingChars"] > 0

def test_without_an_answer_nothing_is_sent_and_it_connects_again(client, riya, hub, monkeypatch):
    f = Fake(riya, hub.loop); hub.add(f.c); n = []
    def broken(*a): n.append(1); raise RuntimeError("db")
    monkeypatch.setattr(RT, "ended", broken); hub.deliver([RT.pack([ME], {"type": "x"})])
    assert len(n) == 2 and until(lambda: f.closed == [1013]) and f.sent == [] and not hub.online_local(ME)
    assert RT.over(Fake(riya, hub.loop).c) == 1013

def test_one_failure_is_tried_again(client, riya, hub, monkeypatch):
    f = Fake(riya, hub.loop); hub.add(f.c); n, real = [], RT.ended
    def once(*a):
        n.append(1)
        if len(n) == 1: raise RuntimeError("db")
        return real(*a)
    monkeypatch.setattr(RT, "ended", once); hub.deliver([RT.pack([ME], {"type": "x"})]); assert until(lambda: f.sent == ["x"]) and not f.c.dead

def test_a_full_queue_closes_instead_of_losing_events_quietly(client, riya, hub, monkeypatch, caplog):
    import queue
    f = Fake(riya, hub.loop); hub.add(f.c); monkeypatch.setattr(hub, "_start_sender", lambda: True); hub.waiting = queue.Queue(1)
    hub.deliver_local([ME], {"type": "a"}); assert not f.c.dead
    hub.deliver_local([ME], {"type": "b"}); assert f.c.dead and "ALARM" in caplog.text and until(lambda: f.closed == [1013])
    hub.deliver([hub.waiting.get()]); time.sleep(0.1); assert f.sent == []      # "a" doesn't go out after the gap either

def test_slow_offline_notes_hold_nobody_up(client, riya, hub, monkeypatch):
    other = login(client, "u4@demo.vibeloop.app"); gone, stays, go = Fake(riya, hub.loop), Fake(other, hub.loop), threading.Event(); stays.c.user_id = "u4"; hub.add(gone.c); hub.add(stays.c)
    monkeypatch.setattr(RT, "_went_offline", lambda *a: go.wait(10)); logout(client, riya, None)
    try: hub.deliver([RT.pack([ME, "u4"], {"type": "x"})]); assert until(lambda: stays.sent == ["x"], 2) and gone.sent == [] and until(lambda: gone.closed == [4401], 2)
    finally: go.set()

def test_a_dead_sender_is_replaced_and_a_bad_batch_does_not_stop_it(client, riya, hub, monkeypatch, caplog):
    t = threading.Thread(target=lambda: None); t.start(); t.join(); hub.sender = t
    f = Fake(riya, hub.loop); hub.add(f.c); real = hub.deliver; n = []
    def first_breaks(b):
        n.append(1)
        if len(n) == 1: raise RuntimeError("bad batch")
        real(b)
    monkeypatch.setattr(hub, "deliver", first_breaks); hub.deliver_local([ME], {"type": "a"}); assert until(lambda: f.closed == [1013])      # it missed "a": no quiet gap
    g = Fake(riya, hub.loop); hub.add(g.c)
    hub.deliver_local([ME], {"type": "b"}); assert until(lambda: g.sent == ["b"]) and hub.sender is not t and caplog.text.count("ALARM") == 2 and f.sent == []

def test_without_a_database_all_are_closed_and_none_counts_as_online(client, riya, hub, monkeypatch):
    """W1: saying "offline" hangs (it asks the database too), and nobody's close waits for it."""
    go, fs = threading.Event(), [Fake(riya, hub.loop) for _ in range(3)]; [hub.add(f.c) for f in fs]
    monkeypatch.setattr(RT, "_went_offline", lambda *a: go.wait(10)); monkeypatch.setattr(RT, "ended", lambda *a: (_ for _ in ()).throw(RuntimeError("db")))
    try:
        assert hub.online(ME); hub.deliver([RT.pack([ME], {"type": "x"})]); assert not hub.online_local(ME) and not hub.online(ME)
        assert until(lambda: all(f.closed == [1013] for f in fs), 3) and not any(f.sent for f in fs)
    finally: go.set()

def test_ended_ones_are_closed_before_offline_is_said(client, riya, hub, monkeypatch):
    go, fs = threading.Event(), [Fake(riya, hub.loop) for _ in range(3)]; [hub.add(f.c) for f in fs]
    other = login(client, MAIL); stays = Fake(other, hub.loop); hub.add(stays.c); one_revoked(client, riya, other)
    monkeypatch.setattr(RT, "_went_offline", lambda *a: go.wait(10)); hub.remove(stays.c)
    try: hub.deliver([RT.pack([ME], {"type": "x"})]); assert not hub.online_local(ME) and until(lambda: fs[0].closed == [4401], 3)
    finally: go.set()
    assert until(lambda: all(f.closed == [4401] for f in fs))

def test_a_full_queue_counts_nobody_as_online(client, riya, hub, monkeypatch):
    import queue
    monkeypatch.setattr(RT, "RECHECK_SPREAD_SEC", 30); monkeypatch.setattr(hub, "_start_sender", lambda: True); hub.waiting = queue.Queue(1); f = Fake(riya, hub.loop); hub.add(f.c)
    hub.deliver_local([ME], {"type": "a"}); assert hub.online(ME); hub.deliver_local([ME], {"type": "b"}); assert not hub.online(ME) and f.closed == []

def test_a_phone_that_comes_back_beside_its_dead_socket_is_the_first(client, riya, hub):
    """It says "online" and writes its mark; the dead one's end says nothing."""
    old, new = Fake(riya, hub.loop), Fake(riya, hub.loop); assert hub.add(old.c) is True; old.c.dead = True
    assert hub.add(new.c) is True and hub.online(ME) and hub.remove(old.c) is False and hub.online(ME) and hub.remove(new.c) is True

@pytest.mark.parametrize("kind", [str, str.encode], ids=["text", "bytes"])
def test_this_processs_own_mark_is_not_asked_but_anothers_is(hub, monkeypatch, kind):
    marks = {kind(RT.NODE): kind(str(time.time()))}
    class R:
        def hgetall(self, k): return marks
    monkeypatch.setattr(RT, "REDIS_URL", "redis://x"); monkeypatch.setattr(hub, "_redis", lambda: R())
    assert hub.online(ME) is False; marks[kind("other")] = kind(str(time.time())); assert hub.online(ME) is True

def test_one_unreadable_row_closes_only_its_own(client, riya, monkeypatch):
    """W2, below the column type (which repairs most shapes): what ended() gets is a list."""
    from types import SimpleNamespace as N
    mk = lambda uid, sid: RT.Conn(N(), None, uid, {"tv": 0, "sid": sid, "exp": time.time() + 999}); a, b = mk("a", "s1"), mk("b", "s2")
    class DB:
        def execute(self, q): return N(all=lambda: [("a", 0, False, ["x"], "s1", None), ("b", 0, False, {}, "s2", None)])
    assert RT.ended(DB(), [a, b]) == [(a, 4401)]

def test_no_thread_to_be_had_still_closes(client, riya, hub, monkeypatch, caplog):
    other = login(client, MAIL); f = Fake(riya, hub.loop); hub.add(f.c); one_revoked(client, riya, other)
    real = RT.threading.Thread
    class T:
        def __init__(self, *a, **k): pass
        def start(self): raise RuntimeError("can't start new thread")
    monkeypatch.setattr(RT.threading, "Thread", T); hub.deliver([RT.pack([ME], {"type": "x"})]); monkeypatch.setattr(RT.threading, "Thread", real)
    assert until(lambda: f.closed == [4401]) and f.sent == [] and "state thread can't be started" in caplog.text
    hub.note(ME); assert until(lambda: not hub.todo and not hub.added)      # the next one starts it, and nobody was forgotten

# ---- K1: calls
def test_a_call_after_a_full_queue_goes_out_as_a_push(client, riya, monkeypatch):
    import queue
    from app import calls, push
    sent = []; monkeypatch.setattr(RT, "RECHECK_SPREAD_SEC", 30); monkeypatch.setattr(push, "queue", lambda uid, kind, *a, **k: sent.append(uid))
    with sock(client, riya) as ws:
        recv(ws); assert RT.hub.online(ME); monkeypatch.setattr(RT.hub, "waiting", queue.Queue(1)); monkeypatch.setattr(RT.hub, "_start_sender", lambda: True)
        for t in "ab": RT.hub.deliver_local([ME], {"type": t})
        assert not RT.hub.online(ME)
        with SessionLocal() as db: calls.handle(db, db.get(M.User, "u4"), "call.invite", {"type": "call.invite", "convId": "cv_u4", "to": ME, "media": "audio", "callId": "call_k1", "sdp": "x"})
        assert ME in sent

# ---- K2, K3: online and offline (events, no sleeps)
class Said:
    """Writes down online/offline; can be held at a step."""
    def __init__(self, mp):
        self.all, self.at, self.go, self.hold = [], threading.Event(), threading.Event(), None
        mp.setattr(RT, "_came_online", lambda u, g: self.step("on", u)); mp.setattr(RT, "_went_offline", lambda u, g: self.step("off", u))
    def step(self, what, uid):
        if self.hold == what: self.hold = None; self.at.set(); assert self.go.wait(10)
        self.all.append((what, uid))
def settled(hub): return until(lambda: not hub.todo and not hub.added and set(hub.said) == {u for u in hub.conns if hub.online_local(u)})

def test_taken_out_before_online_was_said(client, riya, hub, monkeypatch):
    s = Said(monkeypatch); f = Fake(riya, hub.loop); hub.add(f.c); RT._take_out(f.c, 4401); hub.note(ME)
    assert settled(hub) and not hub.said and ("on", ME) not in s.all
def test_taken_out_while_online_is_being_said(client, riya, hub, monkeypatch):
    s = Said(monkeypatch); s.hold = "on"; f = Fake(riya, hub.loop); hub.add(f.c); hub.note(ME); assert s.at.wait(5)
    RT._take_out(f.c, 4401); s.go.set(); assert settled(hub) and s.all == [("on", ME), ("off", ME)] and not hub.said
def test_a_new_one_while_offline_is_being_said(client, riya, hub, monkeypatch):
    s = Said(monkeypatch); a, b = Fake(riya, hub.loop), Fake(riya, hub.loop); hub.add(a.c); hub.note(ME); assert settled(hub)
    s.hold = "off"; RT._take_out(a.c, 4401); assert s.at.wait(5); hub.add(b.c); hub.note(ME); s.go.set()
    assert until(lambda: s.all == [("on", ME), ("off", ME), ("on", ME)]) and settled(hub) and hub.said == {ME: False}
def test_one_that_fails_is_tried_again_and_stops_nobody(client, riya, hub, monkeypatch):
    monkeypatch.setattr(RT, "STATE_RETRY", 0.1); n, off = [], []
    def broken(uid, g):
        n.append(uid)
        if uid == ME and n.count(ME) < 3: raise RuntimeError("db")
        off.append(uid)
    monkeypatch.setattr(RT, "_went_offline", broken); a, b = Fake(riya, hub.loop), Fake(riya, hub.loop); b.c.user_id = "u4"
    for f in (a, b): hub.add(f.c); RT._take_out(f.c, 4401)
    assert until(lambda: sorted(off) == ["u4", ME]) and n.count(ME) == 3 and settled(hub)
def test_one_thread_and_one_entry_per_person(client, riya, hub, monkeypatch):
    s = Said(monkeypatch); s.hold = "on"; f = Fake(riya, hub.loop); hub.add(f.c); hub.note(ME); assert s.at.wait(5); before = threading.active_count()
    for i in range(300): hub.note(ME); hub.note("nobody")
    assert threading.active_count() == before and len(hub.todo) == 2; s.go.set(); assert settled(hub) and s.all == [("on", ME)]
def test_a_dead_state_thread_is_replaced(client, riya, hub, monkeypatch, caplog):
    s = Said(monkeypatch); t = threading.Thread(target=lambda: None); t.start(); t.join(); hub.stater = t
    f = Fake(riya, hub.loop); hub.add(f.c); hub.note(ME); assert settled(hub) and s.all == [("on", ME)] and "state thread had died" in caplog.text
def test_presence_never_holds_two_sessions(client, riya, monkeypatch):
    """With a pool of one connection, a second session would wait for the first for ever."""
    real, now, most = RT.SessionLocal, [0], [0]
    class One:
        def __init__(self): now[0] += 1; most[0] = max(most[0], now[0]); self.db = real()
        def close(self): now[0] -= 1; self.db.close()
        def __getattr__(self, k): return getattr(self.db, k)
    sent = []; monkeypatch.setattr(RT, "SessionLocal", One); monkeypatch.setattr(RT.hub, "publish", lambda uids, e: sent.append((uids, now[0])))
    for on in (True, False): RT._presence(ME, on)
    assert most == [1] and now == [0] and sent and all(n == 0 for _, n in sent)
def test_one_that_breaks_at_hello_is_not_left_over(client, riya, monkeypatch):
    def broken(evt): raise RuntimeError("hello")
    monkeypatch.setattr(RT, "_text", broken)
    with sock(client, riya) as ws:
        with pytest.raises(WebSocketDisconnect): recv(ws, 3)
    assert until(lambda: not my_conns() and not RT.hub.online(ME))
def test_ended_between_the_check_and_the_list_gets_no_hello(client, riya, monkeypatch):
    real = RT.Hub.add
    def add(self, c): new_password_or_recovery(None, None, None); return real(self, c)
    monkeypatch.setattr(RT.Hub, "add", add); said = []; monkeypatch.setattr(RT, "_came_online", lambda *a: said.append(a))
    with sock(client, riya) as ws: closed(ws, 4401)
    assert until(lambda: not my_conns()) and said == []

# ---- K4: threads that can't be started
class NoThread:
    def __init__(self, *a, **k): pass
    def start(self): raise RuntimeError("can't start new thread")
def test_a_saved_request_doesnt_fail_when_no_thread_can_be_started(client, riya, hub, monkeypatch, caplog):
    f = Fake(riya, hub.loop); hub.add(f.c); real = RT.threading.Thread; monkeypatch.setattr(RT.threading, "Thread", NoThread)
    with SessionLocal() as db: db.add(M.Notice(id="k4a", user_id=ME, kind="system", title="t")); db.commit()      # after_commit delivers
    monkeypatch.setattr(RT.threading, "Thread", real)
    with SessionLocal() as db: assert db.get(M.Notice, "k4a")
    assert hub.sender is None and hub.waiting.empty() and hub.chars == 0 and "send thread can't be started" in caplog.text and until(lambda: f.closed == [1013]) and f.sent == []
    g = Fake(riya, hub.loop); hub.add(g.c)
    with SessionLocal() as db: db.add(M.Notice(id="k4b", user_id=ME, kind="system", title="t")); db.commit()
    assert until(lambda: g.sent == ["notice.new"])      # the next one starts it
def test_no_recheck_no_new_socket(client, riya, monkeypatch):
    monkeypatch.setattr(RT, "start_recheck", lambda: False)
    with sock(client, riya) as ws: closed(ws, 1013)
    assert my_conns() == []
def test_the_recheck_itself_says_when_it_cant_be_started(monkeypatch, caplog):
    monkeypatch.setattr(RT, "_recheck", None); real = RT.threading.Thread; monkeypatch.setattr(RT.threading, "Thread", NoThread); assert RT.start_recheck() is False and RT._recheck is None
    monkeypatch.setattr(RT.threading, "Thread", real); assert "re-check thread can't be started" in caplog.text
def test_what_isnt_json_is_dropped_and_says_so(client, riya, hub, caplog):
    f = Fake(riya, hub.loop); hub.add(f.c); hub.deliver_local([ME], {"type": "x", "bad": object()}); hub.deliver_local([ME], {"type": "ok"})
    assert until(lambda: f.sent == ["ok"]) and "can't be written as JSON" in caplog.text and not f.c.dead
def test_the_characters_that_wait_are_limited(client, riya, hub, monkeypatch):
    monkeypatch.setattr(RT, "WAITING_CHARS", 100); monkeypatch.setattr(hub, "_start_sender", lambda: True); f = Fake(riya, hub.loop); hub.add(f.c)
    hub.deliver_local([ME], {"type": "a" * 40}); assert not f.c.dead and 0 < hub.chars <= 100
    hub.deliver_local([ME], {"type": "b" * 60}); assert f.c.dead and hub.waiting.qsize() == 1; hub._took(hub.waiting.get()); assert hub.chars == 0

# ---- K5: each socket's own queue
class Slow(Fake):
    """Its send hangs until it is let go."""
    def __init__(self, h, loop): super().__init__(h, loop); import asyncio; self.go = asyncio.Event()
    async def send_text(self, t): await self.go.wait(); await super().send_text(t)
def test_a_blocked_socket_is_closed_at_its_limit_and_a_healthy_one_goes_on(client, riya, hub, monkeypatch):
    monkeypatch.setattr(RT, "OUT_MAX", 5); slow, ok = Slow(riya, hub.loop), Fake(riya, hub.loop); hub.add(slow.c); hub.add(ok.c)
    for i in range(8): hub.deliver([RT.pack([ME], {"type": str(i)})]); assert until(lambda: len(ok.sent) == i + 1)
    assert until(lambda: slow.closed == [1013]) and slow.sent == [] and not ok.c.dead and ok.sent == [str(i) for i in range(8)]
    hub.loop.call_soon_threadsafe(slow.go.set); assert until(lambda: not slow.c.busy) and not slow.c.out and slow.c.chars == 0
def test_the_characters_of_one_socket_are_limited(client, riya, hub, monkeypatch):
    monkeypatch.setattr(RT, "OUT_CHARS", 100); f = Slow(riya, hub.loop); hub.add(f.c)
    for t in ("a" * 60, "b" * 60, "c" * 60): hub.deliver([RT.pack([ME], {"type": t})]); until(lambda: f.c.busy and (t[0] != "a" or not f.c.out), 1)
    assert until(lambda: f.closed == [1013]); hub.loop.call_soon_threadsafe(f.go.set)
def test_a_send_that_hangs_is_given_up(client, riya, hub, monkeypatch):
    monkeypatch.setattr(RT, "SEND_SEC", 0.1); f = Slow(riya, hub.loop); hub.add(f.c); hub.deliver([RT.pack([ME], {"type": "x"})])
    assert until(lambda: f.closed == [1013]) and f.sent == [] and not f.c.busy
def test_an_old_check_is_made_again_after_a_paused_loop(client, riya, hub, monkeypatch):
    """The loop stands still after the check; the sign-in ends; nothing of what waited goes out. Another person's socket gets its event, after one more question."""
    monkeypatch.setattr(RT, "MAX_AGE", 0.2); go, at = threading.Event(), threading.Event(); other = login(client, "u4@demo.vibeloop.app")
    mine, theirs = Fake(riya, hub.loop), Fake(other, hub.loop); theirs.c.user_id = "u4"; hub.add(mine.c); hub.add(theirs.c); n, real = [], RT.over
    monkeypatch.setattr(RT, "over", lambda c: n.append(c.user_id) or real(c))
    def stand(): at.set(); go.wait(10)
    hub.loop.call_soon_threadsafe(stand); assert at.wait(5)
    try:
        for i in range(3): hub.deliver([RT.pack([ME, "u4"], {"type": str(i)})])
        logout(client, riya, None); time.sleep(0.4)      # older than MAX_AGE
    finally: go.set()
    assert until(lambda: mine.closed == [4401]) and mine.sent == [] and until(lambda: theirs.sent == ["0", "1", "2"]) and n.count("u4") == 1 and n.count(ME) == 1
def test_a_damaged_row_beside_a_healthy_one(client, riya):
    """W2 in the database: whatever the column type makes of it, the healthy one stays open."""
    from sqlalchemy import text
    from types import SimpleNamespace as N
    other = login(client, "u4@demo.vibeloop.app"); a, b = RT.Conn(N(), None, ME, claims(riya)), RT.Conn(N(), None, "u4", claims(other))
    for bad in ('["x"]', '"x"', "5", '{"deletedAt": "x"}'):
        with SessionLocal() as db: db.execute(text("UPDATE users SET settings = :v WHERE id = :i"), {"v": bad, "i": ME}); db.commit()
        with SessionLocal() as db: assert b not in [c for c, _ in RT.ended(db, [a, b])], bad

def test_whoever_left_in_one_test_is_not_seen_in_the_next(client, monkeypatch):
    """PR 660, part 4: "offline" of u1 was written after the tables were filled for the next test, whose two chat lists then differed in lastSeen."""
    from tests.conftest import _join_background_scans, _reset_db
    real, begun = RT._went_offline, threading.Event()
    def slow(uid, ghost): begun.set(); time.sleep(1); real(uid, ghost)
    monkeypatch.setattr(RT, "_went_offline", slow); h = login(client, "u1@demo.vibeloop.app")
    with client.websocket_connect("/ws?token=" + h["Authorization"].split()[1]) as ws: assert recv(ws)["type"] == "hello" and until(lambda: "u1" in RT.hub.said)
    assert begun.wait(10); _join_background_scans(); _reset_db()      # what the client fixture does before the next test
    def seen():
        with SessionLocal() as db: return db.get(M.User, "u1").last_seen_at
    at = seen(); time.sleep(1.5); assert seen() == at and "u1" not in RT.hub.said and "u1" not in RT.hub.added
