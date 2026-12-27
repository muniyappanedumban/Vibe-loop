"""For tests with two connections: has the second one really reached the lock of the first? Asked of Postgres, never guessed from a pause: on a busy machine a
thread can need longer than any pause to get there, and the test then passes or fails by luck."""
import time
from sqlalchemy import text
from app.db import engine

def blocked(t, secs: float = 15.0, waiting: int = 1) -> bool:
    """True: thread t is alive and some connection of this test database waits for another one's lock. False: t ended without waiting for good.
    waiting: how many have to wait, when earlier threads already do. What never shows in Postgres (a lock inside Python) is told by the thread itself: still alive after `secs`."""
    end = time.monotonic() + secs; seen = 0
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as c:
        while time.monotonic() < end:
            if t.ident is None: time.sleep(0.02); continue      # not begun yet
            t.join(0.02)
            if not t.is_alive(): return False
            n = c.execute(text("SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() AND wait_event_type = 'Lock' AND cardinality(pg_blocking_pids(pid)) > 0")).scalar()
            seen = seen + 1 if n >= waiting else 0
            if seen >= 3: return True      # three looks in a row: not a lock that is given back at once
    return t.is_alive()

def until(ready, secs: float = 15.0) -> None:
    """Goes on as soon as ready() is true; fails when it never gets there."""
    end = time.monotonic() + secs
    while not ready():
        assert time.monotonic() < end, "it never got that far"
        time.sleep(0.01)
