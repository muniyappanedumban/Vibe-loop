"""publish() holds one lock per process. It asked Redis once per person, and a Redis that hung was asked again for every event."""
import shutil, socket, subprocess, time
import pytest
from app import realtime as RT


@pytest.fixture
def redis_url(tmp_path):
    if not (exe := shutil.which("redis-server")): pytest.skip("needs redis-server")
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    p = subprocess.Popen([exe, "--port", str(port), "--save", "", "--bind", "127.0.0.1", "--dir", str(tmp_path)], stdout=subprocess.DEVNULL)
    url = f"redis://127.0.0.1:{port}/0"; import redis
    for _ in range(50):
        try: redis.Redis.from_url(url).ping(); break
        except Exception: time.sleep(0.1)
    yield url
    p.terminate(); p.wait()


def test_one_event_for_many_people_is_a_few_calls(redis_url, monkeypatch):
    monkeypatch.setattr(RT, "REDIS_URL", redis_url); hub = RT.Hub(); r = hub._redis(); n = []; real = r.eval
    monkeypatch.setattr(r, "eval", lambda *a: n.append(1) or real(*a))
    people = [f"u{i}" for i in range(1200)]; evt = {"type": "message.new", "message": {"reactions": [], "at": 1764700012345, "text": "नमस्ते"}}
    assert set(hub.stamp(people, evt).values()) == {1} and hub.stamp(["u7"], evt) == {"u7": 2}
    assert len(n) <= 4
    assert hub.missed("u7", 1) == ([{**evt, "seq": 2}], 2) and hub.missed("u8", 0) == ([{**evt, "seq": 1}], 1)      # as it was sent: an empty list stays one


def test_a_redis_that_hangs_is_left_alone(monkeypatch):
    with socket.socket() as s:      # takes the connection and never answers
        s.bind(("127.0.0.1", 0)); s.listen(50); monkeypatch.setattr(RT, "REDIS_URL", f"redis://127.0.0.1:{s.getsockname()[1]}/0")
        hub = RT.Hub(); got = []; monkeypatch.setattr(hub, "deliver_local", lambda *a: got.append(a)); t = time.monotonic()
        for _ in range(20): hub.publish(["u1"], {"type": "message.new"})
        assert len(got) == 20 and time.monotonic() - t < 10


def test_phones_on_other_processes_reload_after_a_redis_failure(redis_url, monkeypatch):
    monkeypatch.setattr(RT, "REDIS_URL", redis_url); monkeypatch.setattr(RT.Hub, "_thread", lambda *a: True); hub = RT.Hub(); r = hub._redis(); got = []
    monkeypatch.setattr(hub, "deliver_local", lambda *a: got.append(a)); evt = {"type": "message.new"}
    ps = r.pubsub(); ps.subscribe(RT.CHANNEL); ps.get_message(timeout=2)
    hub.publish(["u1"], evt); real = r.publish; monkeypatch.setattr(r, "publish", lambda *a: 1 / 0)
    hub.publish(["u1", "u2"], evt); hub.publish(["u3"], {"type": "typing"})
    assert len(got) == 2 and hub.gap == {"u1", "u2"} and hub.rest == 0      # one failure is no pause, and typing isn't worth a reload
    monkeypatch.setattr(r, "publish", real); assert hub.mend() and not hub.gap
    said = [m["data"] for m in (ps.get_message(timeout=1) for _ in range(4)) if m and m["type"] == "message"]
    d = RT.json.loads(said[-1]); assert d["evt"] == {"type": "resync"} and set(d["to"]) == {"u1", "u2"}
    assert hub.missed("u1", 1)[0] is None      # ?since= can't give it back either
    closed = []; monkeypatch.setattr(RT, "_close", lambda c, code: closed.append((c, code))); monkeypatch.setattr(hub, "_to", lambda uids: sorted(uids))
    hub.heard(d); assert closed == []; hub.heard({**d, "node": "other"}); assert closed == [("u1", RT.TRY_LATER), ("u2", RT.TRY_LATER)]


def test_a_group_message_costs_the_same_however_many_read_it(client, monkeypatch):
    from sqlalchemy import event
    from app import models as M, routes_chat as C
    from app.db import SessionLocal, engine
    sent = []; monkeypatch.setattr(RT.hub, "publish", lambda uids, evt: sent.append(sorted(uids)))
    def run(n):
        with SessionLocal() as db:
            ids = ["u1"]
            for i in range(n): u = M.User(id=f"many{n}_{i}", handle=f"many{n}_{i}", name="M", email=f"many{n}_{i}@demo.vibeloop.app", password_hash="!x"); db.add(u); ids.append(u.id)
            db.flush(); c = M.Conv(title="Big", group=True, members=ids); db.add(c); db.flush()
            m = M.ChatMsg(conv_id=c.id, sender="u1", kind="text", text="hello"); db.add(m); db.commit(); cid, mid = c.id, m.id
        sent.clear(); q = []
        with SessionLocal() as db:
            c, m = db.get(M.Conv, cid), db.get(M.ChatMsg, mid); hear = lambda *a: q.append(1)      # noqa: E731
            event.listen(engine, "before_cursor_execute", hear)
            try: C.publish_msg(db, c, m)
            finally: event.remove(engine, "before_cursor_execute", hear)
        assert sorted(x for s in sent for x in s) == sorted(ids) and len(sent) == 2      # the sender's own phones, and everybody else
        return len(q)
    few, many = run(5), run(60)
    assert many <= few + 10, (few, many)


def test_a_phone_that_fetches_the_chat_meanwhile_does_not_stop_the_message(client, monkeypatch):
    import threading
    from app import models as M, routes_chat as C
    from app.db import SessionLocal
    sent = []; monkeypatch.setattr(RT.hub, "online_many", lambda ids: {"u2"}); monkeypatch.setattr(RT, "feature", lambda *a: True)
    with SessionLocal() as db:
        c = M.Conv(title="", group=False, members=["u1", "u2"]); db.add(c); db.flush()
        m = M.ChatMsg(conv_id=c.id, sender="u1", kind="text", text="hello"); db.add(m); db.commit(); cid, mid = c.id, m.id
    import json   # only this chat's events: a job left running by an earlier test may publish to other people meanwhile
    monkeypatch.setattr(RT.hub, "publish", lambda uids, evt: sent.extend(uids) if cid in json.dumps(evt, default=str) else None)
    bad = []
    def say():
        try:
            with SessionLocal() as db: C.publish_msg(db, db.get(M.Conv, cid), db.get(M.ChatMsg, mid))
        except Exception as e: bad.append(e)
    with SessionLocal() as phone:
        phone.add(M.MessageReceipt(message_id=mid, user_id="u2", delivered_at=1)); phone.flush()      # u2's phone, not committed yet
        t = threading.Thread(target=say); t.start(); t.join(2); phone.commit()
    t.join(20); assert not bad and set(sent) == {"u1", "u2"}


def test_after_a_lost_subscription_this_process_s_phones_connect_again(monkeypatch):
    hub = RT.Hub(); closed = []; monkeypatch.setattr(RT, "_close", lambda c, code: closed.append((c, code))); monkeypatch.setattr(hub, "_to", lambda uids: sorted(uids))
    hub.conns = {"u1": set(), "u2": set()}; heard = []; monkeypatch.setattr(hub, "heard", lambda d: heard.append(d["n"] / d["n"]))
    said = [{"type": "subscribe"}, {"type": "message", "data": '{"n": 0}'}, {"type": "message", "data": '{"n": 2}'}]
    hub.follow(said, False); assert closed == [] and heard == [1]      # the first time nothing was missed; one broken event doesn't end it
    hub.follow(said, True); assert closed == [("u1", RT.TRY_LATER), ("u2", RT.TRY_LATER)]
