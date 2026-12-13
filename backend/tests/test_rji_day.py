"""My Day part "raji": GET /raji/day orders the person's own reminders into the next hours and tomorrow. OFF unless myDay + myDayRaji + rji."""
import datetime as dt
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.rji_ai import ENGINES

H = 3_600_000
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
NOW = int(dt.datetime(2026, 12, 14, 10, 0, tzinfo=IST).timestamp() * 1000)


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    def _on(off=()):
        for k in ("rji", "myDay", "myDayRaji", *ENGINES): monkeypatch.setitem(BASE["features"], k, k not in off)
    return _on


def _seed():
    with SessionLocal() as db:
        db.merge(M.KV(ns="rji", key="tasks:usr_riya", value={"items": [
            {"id": "a", "action": "remind", "status": "waiting", "dueAt": NOW - H, "payload": {"text": "Pay rent"}},
            {"id": "b", "action": "remind", "status": "waiting", "dueAt": NOW + 2 * H, "payload": {"text": "Call supplier"}},
            {"id": "c", "action": "remind", "status": "waiting", "dueAt": NOW + 26 * H, "payload": {"text": "Gym"}},
            {"id": "d", "action": "remind", "status": "done", "dueAt": NOW + H, "payload": {"text": "Old"}},
            {"id": "e", "action": "remind", "status": "waiting", "dueAt": NOW + 80 * H, "payload": {"text": "Next week"}}]}))
        db.merge(M.KV(ns="rji", key="inbox:usr_riya", value={"items": [{"id": "i", "status": "waiting"}, {"id": "j", "status": "sent"}]}))
        db.commit()


def test_plan_orders_late_soon_and_tomorrow_from_own_items_only(client, on):
    from app.rji_day import plan
    on(); _seed()
    with SessionLocal() as db:
        p = plan(db, db.get(M.User, "usr_riya"), 6, NOW)
        assert [r["id"] for r in p["nextHours"]] == ["a", "b"] and p["nextHours"][0]["late"] is True and p["nextHours"][1]["time"] == "12:00"
        assert [r["id"] for r in p["tomorrow"]] == ["c"] and p["repliesWaiting"] == 1
        assert p["say"] == "Your plan: 1 late, 1 in the next 6 hours, 1 reply waiting for your OK, 1 tomorrow."
        empty = plan(db, M.User(id="usr_nobody_here"), 6, NOW)
        assert empty["nextHours"] == [] and empty["tomorrow"] == [] and empty["say"].startswith("Nothing is planned")


def test_off_unless_all_three_switches_are_on(client, riya, on, monkeypatch):
    for off in (("myDay",), ("myDayRaji",), ("rji",)):
        on(off=off); assert client.get("/raji/day", headers=riya).status_code == 404, off
    assert client.get("/raji/day").status_code in (401, 403)
    on(); _seed(); monkeypatch.setattr("app.my_day.old_enough", lambda u, a: False)
    assert client.get("/raji/day", headers=riya).status_code == 403                       # My Day's own age rule still decides
    monkeypatch.setattr("app.my_day.old_enough", lambda u, a: True)
    r = client.get("/raji/day?hours=12", headers=riya); assert r.status_code == 200, r.text
    assert r.json()["hours"] == 12 and r.json()["label"] == "RAJI" and r.json()["repliesWaiting"] == 1
    assert client.get("/raji/day?hours=99", headers=riya).status_code == 422
