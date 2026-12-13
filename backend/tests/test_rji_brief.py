"""R192 Daily Brief: GET /rji/brief aggregates the person's own RJI inbox, tasks and Shield flags.
OFF unless features.rji + features.rjiBrief are on; read-only; counts only real stored items."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.rji_ai import ENGINES


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    def _on(off=()):
        for k in ("rji", "rjiBrief", *ENGINES): monkeypatch.setitem(BASE["features"], k, k not in off)
    return _on


def _end_today():
    """Later today in India whatever the hour the test runs at (an hour ahead crossed midnight when run after 23:00 IST)."""
    import datetime as dt
    return int(dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).replace(hour=23, minute=59, second=59, microsecond=0).timestamp() * 1000)


def _seed(now):
    with SessionLocal() as db:
        db.merge(M.KV(ns="rji", key="inbox:usr_riya", value={"items": [
            {"id": "ib1", "kind": "dm", "from": "@ravi", "draft": "Yes, in stock — ₹900.", "status": "waiting"},
            {"id": "ib2", "kind": "comment", "from": "@ann", "draft": "Thank you!", "status": "sent"}]}))
        db.merge(M.KV(ns="rji", key="tasks:usr_riya", value={"items": [
            {"id": "t1", "action": "remind", "status": "waiting", "dueAt": _end_today(), "payload": {"text": "Call supplier"}},
            {"id": "t2", "action": "remind", "status": "waiting", "dueAt": now - 7_200_000, "payload": {"text": "Overdue thing"}},
            {"id": "t3", "action": "remind", "status": "done", "dueAt": now, "payload": {"text": "done"}}]}))
        db.merge(M.KV(ns="rji", key="shield:usr_riya", value={"items": [
            {"id": "s1", "at": now - 1000, "kind": "dm", "level": "high", "why": ["double your money", "new account"]},
            {"id": "s0", "at": now - 3 * 86_400_000, "kind": "dm", "level": "high", "why": ["old"]}]}))
        db.commit()


def test_brief_off_without_switch(client, riya, on):
    on(off=("rjiBrief",))
    assert client.get("/rji/brief", headers=riya).status_code == 404


def test_brief_off_when_rji_off(client, riya):
    assert client.get("/rji/brief", headers=riya).status_code == 404


def test_brief_aggregates_real_items(client, riya, on):
    on(); _seed(M.now_ms())
    r = client.get("/rji/brief", headers=riya); assert r.status_code == 200, r.text
    b = r.json()
    assert b["inboxWaiting"] == 1          # only waiting, not the sent one
    assert b["tasksDueToday"] == 2         # the future-today one and the overdue one (both <= end of today)
    assert b["tasksOverdue"] == 1
    assert b["shieldFlags"] == 1           # only the flag from the last 24h
    assert "1 message waiting" in b["line"] and "safety flag" in b["line"]
    assert b["top"]["inbox"][0]["from"] == "@ravi" and "900" in b["top"]["inbox"][0]["preview"]
    assert b["top"]["shield"][0]["why"][0] == "double your money"


def test_brief_empty_is_caught_up(client, riya, on):
    on()
    with SessionLocal() as db:
        for k in ("inbox:usr_riya", "tasks:usr_riya", "shield:usr_riya"):
            db.merge(M.KV(ns="rji", key=k, value={"items": []}))
        db.commit()
    b = client.get("/rji/brief", headers=riya).json()
    assert b["inboxWaiting"] == 0 and b["tasksDueToday"] == 0 and "caught up" in b["line"]
