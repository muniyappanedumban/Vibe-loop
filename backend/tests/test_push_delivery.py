"""EM-16: campaign delivery report — in-app vs push, skip reasons recorded, no 'delivered to everyone' claim."""
from app.db import SessionLocal
from app import models as M
from app import push
from tests.conftest import login
from tests.test_campaigns import mkt


def test_delivery_report_counts_skips(client, admin, monkeypatch):
    # (with #306 merged, campaigns also need marketing consent — tests there grant it)
    sent = []
    monkeypatch.setattr(push, "_submit", lambda fn, *a: (sent.append(a), fn(*a)))
    with SessionLocal() as db:
        db.add(M.PushToken(token="ExponentPushToken[x]", user_id="u4", platform="android", provider="fcm")); db.commit()
    c = client.post("/admin/campaigns", json={"title": "Diwali drop", "body": "New stickers", "push": True}, headers=admin).json()
    other = mkt(client, "u5")
    client.post(f"/admin/campaigns/{c['id']}/approve", headers=other)
    r = client.get(f"/admin/campaigns/{c['id']}/delivery", headers=admin).json()
    assert r["inApp"]["created"] == r["targeted"] and r["push"]["peopleWithDevice"] == 1
    assert r["push"]["skipReasons"].get("no_device", 0) >= 1 and r["push"]["accepted"] == 0
    assert "FCM" in " ".join(r["push"]["skipReasons"])     # the one device is FCM: skipped, not 'delivered'
