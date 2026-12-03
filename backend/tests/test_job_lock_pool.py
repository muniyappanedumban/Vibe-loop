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
