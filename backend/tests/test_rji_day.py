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


# ---------------- POST /raji/day/plan: fixed rules, nothing kept ----------------
def _kv():
    with SessionLocal() as db: return sorted((x.ns, x.key, str(x.value)) for x in db.query(M.KV).all())

def test_plan_tomorrow_keeps_own_times_goes_lighter_and_stores_nothing(client, riya, on, monkeypatch):
    monkeypatch.setattr("app.my_day.old_enough", lambda u, a: True); on(); before = _kv()
    r = client.post("/raji/day/plan", headers=riya, json={"text": "Plan tomorrow", "include": {"wake": "06:00", "sleep": "22:00",
        "want": ["walk", "meals", "water", "sleep"], "fixed": [{"time": "06:30", "text": "School run"}]}})
    assert r.status_code == 200, r.text; j = r.json()
    assert j["kind"] == "plan" and j["kept"] is False and j["assumed"] is False and j["lighter"] is False and j["note"]
    own = [x for x in j["slots"] if x["fixed"]]; assert own == [{"time": "06:30", "text": "School run", "kind": "own", "fixed": True}]
    times = [x["time"] for x in j["slots"]]; assert times == sorted(times) and len(set(times)) == len(times)
    assert sum(x["kind"] == "water" for x in j["slots"]) == 4 and any(x["text"] == "Walk, 20 minutes" for x in j["slots"])
    light = client.post("/raji/day/plan", headers=riya, json={"text": "plan my day for tomorrow", "include": {"want": ["walk", "water"], "missed": 3}}).json()
    assert light["lighter"] and light["assumed"] and "no blame" in light["say"] and sum(x["kind"] == "water" for x in light["slots"]) == 2
    assert any(x["text"] == "Walk, 10 minutes" for x in light["slots"])
    assert _kv() == before                                         # the plan lives on the phone: the server kept nothing

def test_plan_next_minutes_swap_and_unknown(client, riya, on, monkeypatch):
    monkeypatch.setattr("app.my_day.old_enough", lambda u, a: True); on(); ask = lambda text, inc=None: client.post("/raji/day/plan", headers=riya, json={"text": text, "include": inc or {}}).json()
    n = ask("whats next?", {"now": "10:00", "today": [{"time": "09:00", "text": "A"}, {"time": "15:00", "text": "B"}, {"time": "18:00", "text": "C"}]})
    assert n["kind"] == "next" and n["say"].startswith("Next at 15:00: B.") and "1 more" in n["say"]
    assert "can't see your plan" in ask("what next")["say"]         # nothing included: it says so, it does not guess
    m = ask("I have 20 minutes", {"now": "10:00"}); assert m["kind"] == "fits" and m["slots"][0]["kind"] == "walk" and m["slots"][0]["time"] == "10:00"
    s = ask("swap dinner"); assert s["kind"] == "swap" and s["meal"] == "dinner" and isinstance(s["recipes"], list) and len(s["recipes"]) <= 3
    assert s["recipes"] or "no checked recipes" in s["say"]
    assert ask("tell me a joke")["kind"] == "unknown"

def test_plan_off_by_default_and_bad_input(client, riya, on):
    body = {"text": "plan tomorrow", "include": {}}
    for off in (("rji",), ("myDay",), ("myDayRaji",)):
        on(off=off); assert client.post("/raji/day/plan", headers=riya, json=body).status_code == 404, off
    on(); assert client.post("/raji/day/plan", headers=riya, json={"text": "plan tomorrow", "include": {"wake": "25:00"}}).status_code == 422
    assert client.post("/raji/day/plan", json=body).status_code in (401, 403)
