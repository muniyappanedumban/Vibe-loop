"""All leader jobs of a process share ONE database connection for their locks. Before, each kept one for its whole life: on 2 Dec production had room
for 12 and 5 jobs (payorders, chatdue, postexpiry, hiring, mediascope) never ran. No real database here; test_ent_ops has the one with Postgres."""
import threading
import time
import pytest
from app import jobs


class Server:
    """Postgres as far as these locks go: a lock belongs to a session, and ends with it."""
    def __init__(self): self.locks, self.open, self.most, self.dead = {}, 0, 0, False
    def connect(self):
        self.open += 1; self.most = max(self.most, self.open); me = self
        class C:
            ended = False
            def execute(self, q, kw):
                if me.dead or self.ended: raise RuntimeError("connection lost")
                q, k = str(q), kw.get("k"); v = 1
                if "unlock" in q: v = me.locks.pop(k, None) is not None
                elif "try_advisory" in q: v = me.locks.setdefault(k, self) is self
                return type("R", (), {"scalar": lambda s: v})()
            def commit(self): pass
            def invalidate(self):
                if not self.ended:
                    self.ended = True; me.open -= 1
                    for k in [k for k, c in me.locks.items() if c is self]: del me.locks[k]
            def close(self): pass
        return C()


@pytest.fixture()
def server(monkeypatch):
    s = Server(); monkeypatch.setattr(jobs, "_engine", lambda: s); monkeypatch.setattr(jobs, "_redis", lambda: None); monkeypatch.setattr(jobs, "MODE", "all")
    monkeypatch.setattr(jobs, "_conn", None); monkeypatch.setattr(jobs, "_held", {}); monkeypatch.setattr(jobs, "_expected", {}); monkeypatch.setattr(jobs, "_beats", {})
    yield s


def until(f):
    end = time.time() + 10
    while not f() and time.time() < end: time.sleep(0.01)
    assert f()


def test_all_jobs_share_one_connection(server):
    stop = threading.Event(); on = set()
    def loop(st, n):
        on.add(n)
        while not st.wait(0.02): pass
    ts = [jobs.start(f"t{n}", loop, stop, n) for n in range(40)]
    until(lambda: len(on) == 40); assert server.most == 1 and len(server.locks) == 40
    stop.set(); [t.join(5) for t in ts]; assert server.locks == {}


def test_the_same_job_runs_once_in_one_process(server):
    """Postgres gives the same session the same lock a second time."""
    a = jobs._take("x"); assert a and jobs._take("x") is None
    jobs._give("x", object()); assert jobs._take("x") is None      # not yours to give
    jobs._give("x", a); assert jobs._take("x")


def test_a_crashed_job_gives_its_lock_back(server, monkeypatch):
    stop = threading.Event(); monkeypatch.setattr(stop, "wait", lambda s=None: stop.set())
    def crash(st): raise RuntimeError("x")
    jobs._run("t", crash, stop, ()); assert server.locks == {}


def test_a_job_stops_when_the_connection_with_its_lock_is_lost(server, monkeypatch):
    """Another process may have the lock by then: going on would run the job twice."""
    stop = threading.Event(); t = jobs._take("x"); other = jobs._take("y"); b = jobs._Beat("x", stop, t)
    assert b.wait(0) is False
    server.dead = True; monkeypatch.setattr(jobs, "_seen_alive", 0.0)
    with pytest.raises(jobs.LostLock): b.wait(0)
    server.dead = False; assert not jobs._still("y", other) and jobs._take("x")      # the others notice too, and the lock can be had again
