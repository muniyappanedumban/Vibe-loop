"""Reset of the notification settings, and the reminder to download your data. Both off by default."""
import pytest
from app import config_resolver as R, models as M, notif_reset as N
from app.cache import cache
from app.db import SessionLocal

ME = "usr_riya"

@pytest.fixture
def on(client, monkeypatch):
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0)
    for f in ("notifReset", "backupReminder"): monkeypatch.setitem(R.BASE["features"], f, True)
    cache.clear(); yield; cache.clear()

def notices():
    with SessionLocal() as db: return db.query(M.Notice).filter(M.Notice.user_id == ME, M.Notice.title == "Time to download your data").count()
def run():
    with SessionLocal() as db: return N.remind_due(db)
def make_due():
    with SessionLocal() as db: r = db.get(M.KV, (N.NS, ME)); r.value = {**r.value, "next": 1}; db.commit()

def test_off_by_default(client, riya):
    assert client.post("/me/notifications/reset", headers=riya).status_code == 404 and client.get("/me/backup-reminder", headers=riya).status_code == 404

def test_reset_takes_only_the_notification_settings(client, riya, on):
    with SessionLocal() as db:
        u = db.get(M.User, ME); keep = {"hush": {"notif": {"groups": False}}, "notifRules": {"mentionOnly": []}, "language": "ta"}
        u.settings = {**keep, "push": {"social": False, "budgetPerHour": 3}, "activity": {"like": False}, "quietHours": {"on": True, "from": "22:00", "to": "07:00"}, "pushPausedUntil": M.now_ms() + 9_000_000}; db.commit()
    r = client.post("/me/notifications/reset", headers=riya); assert r.status_code == 200, r.text
    assert all(r.json()["categories"].values()) and (r.json()["budgetPerHour"], r.json()["quietHours"], r.json()["pausedUntil"]) == (None, {"on": False}, None)
    with SessionLocal() as db: assert {k: db.get(M.User, ME).settings.get(k) for k in keep} == keep and "activity" not in db.get(M.User, ME).settings

def test_a_reminder_once_per_period(client, riya, on):
    put = lambda e: client.put("/me/backup-reminder", headers=riya, json={"every": e})
    first = put("monthly").json(); assert first["every"] == "monthly" and put("monthly").json() == first and run() == 0      # saved again: it doesn't move
    make_due(); assert run() == 1 and notices() == 1 and run() == 0 and notices() == 1
    assert put("off").json() == {"every": "off", "next": None} and run() == 0
    assert put("weekly").status_code == 422

def test_nobody_who_is_leaving_is_reminded(client, riya, on):
    client.put("/me/backup-reminder", headers=riya, json={"every": "quarterly"}); make_due()
    with SessionLocal() as db: u = db.get(M.User, ME); u.settings = {**(u.settings or {}), "deletedAt": M.now_ms()}; db.commit()
    assert run() == 0 and notices() == 0
