"""R169 Hush Business (features.hushBusiness, OFF): a private card seen only by customers; offers only to customers who said yes, in their own
chat; Professional Circles are invite-only groups; never public."""
import pytest
from app import models as M
from app.db import SessionLocal
from app.config_resolver import BASE
from app.cache import cache
from tests.test_v2 import u


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "hushBusiness", True); cache.clear(); yield; cache.clear()


def test_off(client, riya):
    assert client.get("/me/hush-business", headers=riya).status_code == 404


def test_card_consent_offer_circle(client, riya, on):
    a1, a5 = u(client, "u1"), u(client, "u5")
    r = client.put("/me/hush-business", headers=riya, json={"name": "Riya Studio", "about": "Photo edits", "settings": {"identity": "on", "privateOffers": "consented", "privateGroups": "on"}})
    assert r.status_code == 200 and r.json()["settings"]["identity"] == "on" and len(r.json()["settings"]) == 20
    assert client.put("/me/hush-business", headers=riya, json={"settings": {"identity": "maybe"}}).status_code == 400
    assert client.get("/hush-business/usr_riya", headers=a1).json()["name"] == "Riya Studio"           # u1 has a chat with riya (cv_u1)
    assert client.get("/hush-business/usr_riya", headers=a5).status_code == 404                        # no chat: nothing
    assert client.post("/me/hush-business/offers", headers=riya, json={"text": "10% off this week"}).json()["sent"] == 0     # nobody said yes
    client.post("/hush-business/usr_riya/consent", headers=a1, json={"offers": True})
    assert client.post("/me/hush-business/offers", headers=riya, json={"text": "10% off this week"}).json()["sent"] == 1
    client.post("/hush-business/usr_riya/consent", headers=a1, json={"offers": False})
    assert client.post("/me/hush-business/offers", headers=riya, json={"text": "again"}).json()["sent"] == 0
    c = client.post("/me/hush-business/circles", headers=riya, json={"title": "Wedding pros", "members": ["u1", "u2"]}); assert c.status_code == 200, c.text
    with SessionLocal() as db: x = db.get(M.Conv, c.json()["id"]); assert x.category == "pro" and x.visibility == "private"


def test_later_settings_and_limits(client, riya, on):
    a1, a5 = u(client, "u1"), u(client, "u5")
    r = client.get("/me/hush-business", headers=riya).json()
    assert r["status"]["retentionDays"] == "later" and r["status"]["identity"] == "active"
    assert client.put("/me/hush-business", headers=riya, json={"settings": {"retentionDays": 30}}).status_code == 409      # no label-only switch
    assert client.put("/me/hush-business", headers=riya, json={"settings": {"security": "twoStep"}}).status_code == 409
    assert client.put("/me/hush-business", headers=riya, json={"settings": {"customerConsent": "ask"}}).status_code == 409
    assert client.post("/hush-business/usr_riya/consent", headers=a1, json={"offers": True}).status_code == 404           # identity off
    client.put("/me/hush-business", headers=riya, json={"settings": {"identity": "on", "privateOffers": "consented"}})
    assert client.post("/hush-business/usr_riya/consent", headers=a5, json={"offers": True}).status_code == 404           # no chat
    assert client.post("/hush-business/nobody_here/consent", headers=a1, json={"offers": True}).status_code == 404
    assert client.post("/hush-business/usr_riya/consent", headers=a5, json={"offers": False}).status_code == 200          # no always works
    codes = [client.post("/me/hush-business/offers", headers=riya, json={"text": f"o{i}"}).status_code for i in range(4)]
    assert codes == [200, 200, 200, 429]


def test_offer_reaches_everyone_in_batches(client, riya, on, monkeypatch):
    from app import hush_business as HB
    monkeypatch.setattr(HB, "MAX_PER_OFFER", 1)
    a1 = u(client, "u1")
    client.put("/me/hush-business", headers=riya, json={"settings": {"identity": "on", "privateOffers": "consented"}})
    client.post("/hush-business/usr_riya/consent", headers=a1, json={"offers": True})
    with SessionLocal() as db: db.add(M.KV(ns=HB.CONSENT, key="usr_riya:u9zz", value={"at": 1})); db.commit()      # a yes with no chat: skipped
    r = client.post("/me/hush-business/offers", headers=riya, json={"text": "Diwali offer"}).json()
    assert r == {"sent": 1, "queued": 1}
    with SessionLocal() as db: assert db.scalar(__import__("sqlalchemy").select(M.KV).where(M.KV.ns == HB.SEND)) is not None
    assert HB.run_pending() == 1
    with SessionLocal() as db: assert db.scalar(__import__("sqlalchemy").select(M.KV).where(M.KV.ns == HB.SEND)) is None      # all sent, nothing left


def test_the_customer_sees_the_card_and_their_own_answer(client, riya, on):
    a1 = u(client, "u1")
    client.put("/me/hush-business", headers=riya, json={"name": "Riya Studio", "settings": {"identity": "on"}})
    c = client.get("/hush-business/usr_riya", headers=a1).json(); assert c["sendsOffers"] is False and c["offers"] is False
    client.put("/me/hush-business", headers=riya, json={"settings": {"privateOffers": "consented"}})
    client.post("/hush-business/usr_riya/consent", headers=a1, json={"offers": True})
    c = client.get("/hush-business/usr_riya", headers=a1).json(); assert c["sendsOffers"] is True and c["offers"] is True and "settings" not in c
    client.post("/hush-business/usr_riya/consent", headers=a1, json={"offers": False})
    assert client.get("/hush-business/usr_riya", headers=a1).json()["offers"] is False
