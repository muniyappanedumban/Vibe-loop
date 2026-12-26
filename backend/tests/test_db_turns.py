"""More requests than database connections: they wait for their turn without using threads, so the ones that have a connection always get on."""
import asyncio, threading, time
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import TimeoutError as PoolTimeout
from sqlalchemy.orm import sessionmaker
from fastapi import Depends, FastAPI
from httpx import ASGITransport, AsyncClient
from app import db as D
from app.db_held import FreeDb, slow

@pytest.fixture
def small(monkeypatch):
    """Four connections, three of them with a turn."""
    from app.config import DATABASE_URL
    e = create_engine(DATABASE_URL, pool_size=4, max_overflow=0, pool_timeout=1); monkeypatch.setattr(D, "SessionLocal", sessionmaker(bind=e, autoflush=False)); monkeypatch.setattr(D, "PLACES", 3); monkeypatch.setattr(D, "POOL_TIMEOUT", 20)
    yield e
    e.dispose()

def app_of(end):
    a = FastAPI(); a.add_middleware(FreeDb)
    def who(db=Depends(D.get_db)): db.execute(text("select 1")); return db
    a.get("/x")(lambda db=Depends(who): end(db)); return a
async def many(a, n, path="/x"):
    async with AsyncClient(transport=ASGITransport(app=a), base_url="http://t", timeout=60) as c: return [r.status_code for r in await asyncio.gather(*(c.get(path) for _ in range(n)))]

def test_200_at_once_on_four_connections(small):
    def end(db): db.execute(text("select pg_sleep(0.01)")); return {"ok": True}
    t = time.monotonic(); got = asyncio.run(many(app_of(end), 200)); assert set(got) == {200} and time.monotonic() - t < 15 and small.pool.checkedout() == 0

def test_nobody_is_served_after_the_wait(small, monkeypatch):
    monkeypatch.setattr(D, "POOL_TIMEOUT", 0.2); a = app_of(lambda db: time.sleep(1) or {"ok": True})
    @a.exception_handler(PoolTimeout)
    async def full(r, e):
        from fastapi.responses import JSONResponse
        return JSONResponse({}, 503)
    got = asyncio.run(many(a, 6)); assert sorted(got) == [200] * 3 + [503] * 3
    monkeypatch.setattr(D, "POOL_TIMEOUT", 10)      # the turns came back: all ten are served, also on a slow computer (it failed on GitHub, 27 Dec)
    assert asyncio.run(many(app_of(lambda db: {"ok": True}), 10)) == [200] * 10 and small.pool.checkedout() == 0

def test_a_slow_answer_without_a_connection_gives_its_turn_back(small):
    now, most, lock = [0], [0], threading.Lock()
    def end(db):
        db.commit(); slow("a test")
        with lock: now[0] += 1; most[0] = max(most[0], now[0])
        time.sleep(0.5)
        with lock: now[0] -= 1
        return {"ok": True}
    assert set(asyncio.run(many(app_of(end), 12))) == {200} and most[0] > 3      # more than the three turns wait outside at once

def test_an_error_gives_the_turn_back(small):
    def end(db): raise D.PoolTimeout("x")
    a = app_of(end)
    async def go():
        async with AsyncClient(transport=ASGITransport(app=a, raise_app_exceptions=False), base_url="http://t") as c:
            return [(await c.get("/x")).status_code for _ in range(8)]
    assert asyncio.run(go()) == [500] * 8 and small.pool.checkedout() == 0
