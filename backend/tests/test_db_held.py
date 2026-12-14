"""Nobody holds a database connection while something slow runs, or while a film is sent (app/db_held.py)."""
import pytest
from fastapi import Depends, FastAPI
from fastapi.responses import Response
from sqlalchemy import create_engine, text
from app import db, db_held as H


@pytest.fixture
def pool(tmp_path):
    old = db.SessionLocal.kw["bind"]; e = create_engine(f"sqlite:///{tmp_path}/x.db", connect_args={"check_same_thread": False}); db.SessionLocal.configure(bind=e); known = dict(H.HELD); H.HELD.clear(); mine = H._mine(); left = list(mine); mine.clear()      # a session an earlier test left open is not this one's
    yield e.pool
    H.HELD.clear(); H.HELD.update(known); mine.clear(); mine.update(left); db.SessionLocal.configure(bind=old); e.dispose()


def test_a_held_connection_is_named_once_it_matters(pool):
    with db.SessionLocal() as s:
        H.slow("a"); assert not H.HELD
        s.execute(text("select 1")); H.slow("b"); H.slow("c")
        assert list(H.HELD.values()) == ["b"] and "a_held_connection" in next(iter(H.HELD))
        s.commit(); assert not H.held()


@pytest.mark.parametrize("free", [True, False])
def test_a_big_answer_is_sent_without_one(pool, free):
    import asyncio
    app, seen = FastAPI(), []
    @app.get("/{n}")
    def get(n: int, s=Depends(db.get_db)): s.execute(text("select 1")); return Response(b"x" * n)
    door = H.FreeDb(app) if free else app
    async def ask(n):
        async def receive(): return {"type": "http.request", "body": b"", "more_body": False}
        async def send(m):
            if m["type"] == "http.response.body": seen.append(pool.checkedout())
        await door({"type": "http", "method": "GET", "path": f"/{n}", "raw_path": b"", "root_path": "", "scheme": "http", "query_string": b"", "headers": [], "server": ("t", 80), "client": ("c", 1)}, receive, send)
    asyncio.run(ask(H.BIG + 1)); assert seen == [0 if free else 1]      # without FreeDb: one for every film that is being sent
    assert pool.checkedout() == 0


def test_requests_dont_see_each_others(pool):
    with db.SessionLocal() as s:
        s.execute(text("select 1")); import threading; got = []
        t = threading.Thread(target=lambda: got.append(H.held())); t.start(); t.join(); assert got == [[]] and H.held() == [s]
