"""Waiting for Expo receipts must not delay other pushes. The receipt wait has its own thread. No network, no database."""
import queue, threading, time
import pytest
from app import models as M, push


class Resp:
    status_code = 200
    def __init__(self, data): self._d = data
    def json(self): return {"data": self._d}


class FakeDB:
    """Just enough of a Session for a forced send."""
    rows: dict = {}
    def scalars(self, q): return self
    def all(self): return [M.PushToken(token="ExponentPushToken[a]", user_id="u", platform="ios", provider="expo")]
    def get(self, model, k): return FakeDB.rows.get(k) if model is M.PushSend else (M.User(id="u", settings={}, suspended=False) if model is M.User else None)
    def add(self, o):
        if isinstance(o, M.PushSend): o.id = f"ps{len(FakeDB.rows)}"; FakeDB.rows[o.id] = o
    def commit(self): pass
    flush = rollback = close = commit


@pytest.fixture
def lane(monkeypatch):
    FakeDB.rows = {}
    from app import session_end
    monkeypatch.setattr(session_end, "live", lambda db, u: FakeDB().all())      # which phones are still signed in: a real query, not this lane's question
    monkeypatch.setattr(push, "RECEIPT_QUEUE", queue.Queue(maxsize=20_000)); monkeypatch.setattr(push, "_rthread", None)      # its own lane: behind a receipt that another test left (20 seconds) these waited too long (GitHub, 26 Dec)
    monkeypatch.setattr(push, "SessionLocal", FakeDB); monkeypatch.setattr(push, "SYNC", False); monkeypatch.setattr(push, "RECEIPT_DELAY_SEC", 1.0)
    from app import routes_integrations as RI
    monkeypatch.setattr(RI, "get_config", lambda db, k: {})
    monkeypatch.setattr(push.httpx, "post", lambda url, json=None, **k: Resp([{"status": "ok", "id": "t1"} for _ in json]))
    monkeypatch.setattr(push.httpx, "request", lambda *a, json=None, **k: Resp({i: {"status": "ok"} for i in json["ids"]}))


def until(cond, sec):
    end = time.monotonic() + sec
    while time.monotonic() < end and not cond(): time.sleep(0.02)
    return cond()


def test_a_call_push_is_not_held_up_by_receipt_waits(lane):
    for _ in range(8): push.queue("u", "test", "t", "b", force=True)
    assert until(lambda: len(FakeDB.rows) == 8, 0.7), "sends waited for receipts"      # 4 threads, 1 s per receipt wait
    ran = threading.Event(); push.POOL.submit(ran.set); assert ran.wait(0.2), "another push could not start"


def test_receipts_still_arrive_after_the_delay(lane):
    push.queue("u", "test", "t", "b", force=True)
    assert until(lambda: [r.status for r in FakeDB.rows.values()] == ["sent"], 0.5)
    assert until(lambda: [r.status for r in FakeDB.rows.values()] == ["delivered"], 2.5)


def test_one_failing_receipt_check_does_not_stop_the_rest(lane, monkeypatch):
    seen = []
    def check(items, hdr, uid, data, got):
        if uid not in ("a", "b"): return      # an earlier test's receipt still due on the shared thread
        seen.append((items, uid))
        if len(seen) == 1: raise RuntimeError("boom")
    monkeypatch.setattr(push, "_receipts", check); monkeypatch.setattr(push, "RECEIPT_DELAY_SEC", 0)
    push._later([("r1", "t1", "k")], {}, "a"); push._later([("r2", "t2", "k")], {}, "b"); assert until(lambda: [u for _, u in seen] == ["a", "b"], 2)


def test_those_due_together_are_asked_about_in_one_request(lane, monkeypatch):
    asked = []; monkeypatch.setattr(push, "_ask_receipts", lambda ids, hdr: asked.append([i for i in ids if i.startswith("due")]) or {}); monkeypatch.setattr(push, "_receipts", lambda *a: None); monkeypatch.setattr(push, "RECEIPT_DELAY_SEC", 0.3)
    for n in range(5): push._later([(f"r{n}", f"due{n}", "k")], {})
    assert until(lambda: sum(map(len, asked)) == 5, 5) and len([a for a in asked if a]) <= 2      # only its own: an earlier test's receipt may still come in


def test_full_queue_never_blocks_or_fails_the_send(lane, monkeypatch):
    class Full:
        def put_nowait(self, x): raise queue.Full
    monkeypatch.setattr(push, "_rthread", threading.current_thread()); monkeypatch.setattr(push, "RECEIPT_QUEUE", Full())
    push._send("u", "test", "t", "b", {}, True); assert [r.status for r in FakeDB.rows.values()] == ["sent"]
