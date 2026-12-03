"""A "Call now" button carries the business profile's number, only while the switch is on and the number is the one that was reviewed."""
from app import models as M, models_ads as A
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_ad_creatives import fake_provider, go_live, pytestmark, setup, upload  # noqa: F401

def test_call_button(client, admin, riya, monkeypatch):
    a, cp = setup(client, admin, riya); url = f"/business/campaigns/{cp['id']}/creatives"; b = {"format": "image", "title": "Dosa", "cta": "Call now", "url": "https://x.in", "media": [{"mediaId": upload(client, riya)}]}
    def phone(n):
        with SessionLocal() as db: db.get(A.Advertiser, a["id"]).phone = n; db.commit()
    slot = lambda: ((client.get("/ads/slot?place=feed", headers=login(client, "u4@demo.vibeloop.app")).json()["ad"] or {}).get("creative") or {}).get("phone")  # noqa: E731
    phone("+919876543210"); assert BASE["features"]["adCallButton"] is False and client.post(url, json=b, headers=riya).status_code == 400 and "Call now" not in client.get(url, headers=riya).json()["ctas"]
    def switch(v): monkeypatch.setitem(BASE["features"], "adCallButton", v); from app.cache import cache; cache.clear()
    switch(True); phone(""); assert client.post(url, json=b, headers=riya).status_code == 400
    phone("+919876543210"); r = client.post(url, json={**b, "phone": "+919999999999"}, headers=riya); assert r.status_code == 200 and r.json()["phone"] == "+919876543210"
    client.post(f"/business/creatives/{r.json()['id']}/submit", headers=riya); assert client.post(f"/admin/ads/creatives/{r.json()['id']}/review", json={"action": "approve"}, headers=admin).status_code == 200
    go_live(client, admin, riya, cp); assert slot() == "+919876543210"
    phone("+919876543211"); assert slot() is None      # changed since the review
    phone("+919876543210"); assert slot()
    from app.routes_ad_creatives import AdCreative, erase
    with SessionLocal() as db: erase(db, "usr_arjun"); assert db.get(AdCreative, r.json()["id"]).lead_form["phone"]; erase(db, "usr_riya"); assert "phone" not in db.get(AdCreative, r.json()["id"]).lead_form; db.rollback()
    switch(False); assert slot() is None
