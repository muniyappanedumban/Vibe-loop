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


def test_a_group_message_costs_the_same_however_many_read_it(client, monkeypatch):
    from sqlalchemy import event
    from app import models as M, routes_chat as C
    from app.db import SessionLocal, engine
    sent = []; monkeypatch.setattr(RT.hub, "publish", lambda uids, evt: sent.append(sorted(uids)))
    def run(n):
        with SessionLocal() as db:
            ids = ["u1"]
            for i in range(n): u = M.User(id=f"many{n}_{i}", handle=f"many{n}_{i}", name="M", email=f"many{n}_{i}@demo.vibeloop.app"); db.add(u); ids.append(u.id)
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
