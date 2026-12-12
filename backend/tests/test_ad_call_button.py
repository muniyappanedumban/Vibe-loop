"""R191 (owner, 12 Dec): VibeLoop-only ads, no call ads. "Call now" is refused and never served, also with features.adCallButton on."""
from app import models_ads as A
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_ad_creatives import fake_provider, go_live, pytestmark, setup, upload  # noqa: F401

def test_no_call_ads(client, admin, riya, monkeypatch):
    a, cp = setup(client, admin, riya); url = f"/business/campaigns/{cp['id']}/creatives"; b = {"format": "image", "title": "Dosa", "cta": "Call now", "url": "https://x.in", "media": [{"mediaId": upload(client, riya)}]}
    with SessionLocal() as db: db.get(A.Advertiser, a["id"]).phone = "+919876543210"; db.commit()
    for on in (False, True):
        monkeypatch.setitem(BASE["features"], "adCallButton", on); from app.cache import cache; cache.clear()
        assert client.post(url, json=b, headers=riya).status_code == 400 and "Call now" not in client.get(url, headers=riya).json()["ctas"]
    r = client.post(url, json={**b, "cta": "Learn more"}, headers=riya); assert r.status_code == 200
    client.post(f"/business/creatives/{r.json()['id']}/submit", headers=riya); client.post(f"/admin/ads/creatives/{r.json()['id']}/review", json={"action": "approve"}, headers=admin)
    go_live(client, admin, riya, cp)
    ad = client.get("/ads/slot?place=feed", headers=login(client, "u4@demo.vibeloop.app")).json()["ad"] or {}
    assert not (ad.get("creative") or {}).get("phone")
