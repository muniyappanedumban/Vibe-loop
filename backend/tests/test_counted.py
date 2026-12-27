"""tests/counted.py hears the test's own questions and those of its requests, and nothing of a thread that ran before."""
import threading
from sqlalchemy import text
from app.db import engine
from tests.counted import count_on, count_off

def ask(word):
    with engine.connect() as c: c.execute(text(f"SELECT '{word}'"))

def test_only_what_the_test_causes(client, riya):
    go, done, seen = threading.Event(), threading.Event(), []
    def old():
        go.wait(20); ask("left over"); done.set()
    t = threading.Thread(target=old); t.start(); f = lambda *a: seen.append(a[2])      # noqa: E731
    count_on(engine, f)
    try:
        go.set(); assert done.wait(20); assert seen == []
        ask("mine"); assert any("mine" in s for s in seen); n = len(seen)
        assert client.get("/me", headers=riya).status_code == 200 and any("users" in s for s in seen[n:])
    finally: count_off(engine, f); t.join(20)
    n = len(seen); ask("after"); assert len(seen) == n
