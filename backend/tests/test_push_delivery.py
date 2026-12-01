"""EM-16: campaign delivery report — in-app vs push, skip reasons recorded, no 'delivered to everyone' claim."""
from app.db import SessionLocal
from app import models as M
from app import push
from tests.conftest import login
from tests.test_campaigns import mkt


FCM = "FCM sending not configured — use Expo tokens"


def _report(client, admin, monkeypatch, consenting):
    """u4 has one FCM device; everyone else has none. Only `consenting` agreed to marketing (#306)."""
    v = client.get("/legal/versions").json()
    for uid in consenting:
        h = login(client, f"{uid}@demo.vibeloop.app")
        assert client.post("/me/consents", json={"document": "marketing", "version": v["marketing"], "accepted": True}, headers=h).status_code == 200
    monkeypatch.setattr(push, "_submit", lambda fn, *a: fn(*a))
    with SessionLocal() as db:
        db.add(M.PushToken(token="ExponentPushToken[x]", user_id="u4", platform="android", provider="fcm")); db.commit()
    c = client.post("/admin/campaigns", json={"title": "Diwali drop", "body": "New stickers", "push": True}, headers=admin).json()
    assert client.post(f"/admin/campaigns/{c['id']}/approve", headers=mkt(client, "u5")).status_code == 200
    r = client.get(f"/admin/campaigns/{c['id']}/delivery", headers=admin).json()
    assert r["inApp"]["created"] == r["targeted"] and r["push"]["accepted"] == 0   # skipped is never reported as delivered
    return r


def test_one_person_with_an_unsendable_device(client, admin, monkeypatch):
    r = _report(client, admin, monkeypatch, ["u4"])
    assert r["targeted"] == 1 and r["push"]["peopleWithDevice"] == 1 and r["push"]["skipReasons"] == {FCM: 1}


def test_a_person_with_no_device_is_counted_exactly_once(client, admin, monkeypatch):
    r = _report(client, admin, monkeypatch, ["u4", "u3"])
    assert r["targeted"] == 2 and r["push"]["peopleWithDevice"] == 1 and r["push"]["skipReasons"] == {FCM: 1, "no_device": 1}


def test_only_people_without_a_device(client, admin, monkeypatch):
    r = _report(client, admin, monkeypatch, ["u3"])
    assert r["targeted"] == 1 and r["push"]["peopleWithDevice"] == 0 and r["push"]["skipReasons"] == {"no_device": 1}
