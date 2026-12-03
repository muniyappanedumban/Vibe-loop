"""The worker's leader-lock pool must hold every leader loop at once: each loop keeps one connection for its whole life
(the advisory lock lives on that session). Production on 2 Dec had a 2 + 10 pool and 17 loops, so 5 loops (payorders,
chatdue, postexpiry, hiring, mediascope) retried forever with QueuePool TimeoutError and never ran."""
import os
from app import jobs


def test_lock_pool_holds_every_leader_loop_at_once(monkeypatch):
    monkeypatch.setenv("DATABASE_DIRECT_URL", os.environ["DATABASE_URL"])
    monkeypatch.delenv("LOCK_POOL_MAX_OVERFLOW", raising=False)
    monkeypatch.setattr(jobs, "_lock_engine", None)
    eng = jobs._engine()
    try:
        cap = eng.pool.size() + eng.pool._max_overflow
        assert cap >= 40, f"leader-lock pool holds only {cap} connections; every leader loop needs its own"
        held = [eng.connect() for _ in range(20)]   # more loops than the old 12-connection pool could hold
        for c in held: c.close()
    finally:
        eng.dispose()


def test_the_pool_is_bigger_than_the_number_of_leader_loops_the_app_starts(monkeypatch):
    """No database needed: the app's own start-up runs with a recorder in place of jobs.start, so a new loop is counted by itself."""
    import threading
    from app import main
    seen = []
    monkeypatch.setattr(jobs, "start", lambda name, fn, stop, *a, leader=True, **k: seen.append(name) if leader else None)
    main.start_loops(threading.Event())
    monkeypatch.setenv("DATABASE_DIRECT_URL", "postgresql+psycopg://x@127.0.0.1:1/none"); monkeypatch.delenv("LOCK_POOL_MAX_OVERFLOW", raising=False)
    monkeypatch.setattr(jobs, "_lock_engine", None)
    eng = jobs._engine(); cap = eng.pool.size() + eng.pool._max_overflow
    assert {"payorders", "chatdue", "postexpiry", "mediascope"} <= set(seen) and cap >= len(seen) + 5, (len(seen), cap)


def test_a_crashed_loop_ends_its_database_session(monkeypatch):
    """vibeloop8: close() only hands the connection back to the pool, and the advisory lock stays on it."""
    import threading
    did = []; stop = threading.Event()
    class C:
        def execute(self, *a, **k): return type("R", (), {"scalar": lambda s: True})()
        def commit(self): pass
        def invalidate(self): did.append("invalidate")
        def close(self): did.append("close"); stop.set()
    monkeypatch.setattr(jobs, "_engine", lambda: type("E", (), {"connect": lambda s: C()})()); monkeypatch.setattr(jobs, "beat", lambda *a, **k: None)
    def crash(*a): raise RuntimeError("x")
    jobs._run("t", crash, stop, ())
    assert did == ["invalidate", "close"]
