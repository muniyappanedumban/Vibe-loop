"""EM-16: campaign delivery report — in-app vs push, skip reasons recorded, no 'delivered to everyone' claim."""
from app.db import SessionLocal
from app import models as M
from app import push
from tests.conftest import login
from tests.test_campaigns import mkt


def test_delivery_report_counts_skips(client, admin, monkeypatch):
    v = client.get("/legal/versions").json()  # #306: campaigns only reach people with marketing consent
    client.post("/me/consents", json={"document": "marketing", "version": v["marketing"], "accepted": True}, headers=login(client, "u4@demo.vibeloop.app"))
    sent = []
    monkeypatch.setattr(push, "_submit", lambda fn, *a: (sent.append(a), fn(*a)))
    with SessionLocal() as db:
        db.add(M.PushToken(token="ExponentPushToken[x]", user_id="u4", platform="android", provider="fcm")); db.commit()
    c = client.post("/admin/campaigns", json={"title": "Diwali drop", "body": "New stickers", "push": True}, headers=admin).json()
    other = mkt(client, "u5")
    client.post(f"/admin/campaigns/{c['id']}/approve", headers=other)
    r = client.get(f"/admin/campaigns/{c['id']}/delivery", headers=admin).json()
    assert r["inApp"]["created"] == r["targeted"] and r["push"]["peopleWithDevice"] == 1
    # Only marketing-consented people are targeted (#306); here that's u4, whose FCM token can't be sent to yet.
    reasons = r["push"]["skipReasons"]
    assert reasons.get("FCM sending not configured — use Expo tokens", 0) >= 1 and r["push"]["accepted"] == 0
    assert sum(reasons.values()) >= 1 and (r["targeted"] == 1 or reasons.get("no_device", 0) >= 1)
    assert "FCM" in " ".join(r["push"]["skipReasons"])     # the one device is FCM: skipped, not 'delivered'
