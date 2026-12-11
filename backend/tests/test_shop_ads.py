"""R169 formats: Sponsored product, Collection and Sponsored service. OFF until marketing turns each on; only the business owner's own
items or services; an ad stops when its item stops being on sale; services and items never to someone else's store."""
import pytest
from app.db import SessionLocal
from app import models as M
from tests.conftest import login
from tests.test_ad_creatives import setup, go_live, upload, fake_provider  # noqa: F401
from tests.test_r90_ad_formats import _approve
pytestmark = pytest.mark.usefixtures("dated")


def item(pid, owner="usr_riya", **k):
    with SessionLocal() as db:
        db.add(M.Product(id=pid, creator_id=owner, title=f"Recipe book {pid}", price=19900, kind="digital", rights_declared_at=M.now_ms(), **k)); db.commit()


def test_product_and_collection(client, admin, riya):
    a, cp = setup(client, admin, riya); go_live(client, admin, riya, cp)
    base = f"/business/campaigns/{cp['id']}/creatives"; img = upload(client, riya)
    item("prd_a"); item("prd_b"); item("prd_x", owner="u2"); item("prd_off", active=False)
    one = {"format": "product_ad", "cta": "Shop now", "media": [{"mediaId": img}]}
    assert client.post(base, json={**one, "productId": "prd_x"}, headers=riya).status_code == 400        # someone else's item
    assert client.post(base, json={**one, "productId": "prd_off"}, headers=riya).status_code == 400      # not on sale
    item("prd_gone", stock=0); assert client.post(base, json={**one, "productId": "prd_gone"}, headers=riya).status_code == 400   # sold out
    assert client.post(base, json={"format": "collection_ad", "cta": "Shop now", "media": [{"mediaId": img}], "productIds": ["prd_a"]}, headers=riya).status_code == 400   # needs 2+
    _approve(client, admin, riya, cp, {**one, "productId": "prd_a"})
    v = login(client, "u5@demo.vibeloop.app")
    assert client.get("/ads/slot?place=feed", headers=v).json()["ad"] is None                              # format still OFF
    assert client.get("/admin/promotions/settings", headers=admin).json()["formats"]["product_ad"] is False
    client.put("/admin/promotions/settings", json={"formats": {"product_ad": True}}, headers=admin)
    s = client.get("/ads/slot?place=feed", headers=v).json()["ad"]; assert s and s["creative"]["shop"]["items"][0]["id"] == "prd_a"
    with SessionLocal() as db: db.get(M.Product, "prd_a").active = False; db.commit()
    assert client.get("/ads/slot?place=feed", headers=login(client, "u6@demo.vibeloop.app")).json()["ad"] is None   # off sale: the ad stops
    assert client.post(base, json={"format": "collection_ad", "cta": "Shop now", "media": [{"mediaId": img}], "productIds": ["prd_b", "prd_b"]}, headers=riya).status_code == 400


def test_service_needs_a_verified_providers_active_service(client, admin, riya):
    a, cp = setup(client, admin, riya)
    base = f"/business/campaigns/{cp['id']}/creatives"; img = upload(client, riya)
    with SessionLocal() as db: db.merge(M.KV(ns="pro_services", key="usr_riya", value={"items": [{"id": "svc1", "title": "Baking class", "durationMin": 60, "pricePaise": 0, "mode": "online", "active": True}]})); db.commit()
    body = {"format": "service_ad", "cta": "Book now", "media": [{"mediaId": img}], "serviceId": "svc1"}
    assert client.post(base, json={**body, "serviceId": "nope"}, headers=riya).status_code == 400
    assert client.post(base, json=body, headers=riya).status_code == 400                                 # not a verified provider yet
    with SessionLocal() as db: db.merge(M.KV(ns="pro_verify", key="usr_riya", value={"status": "verified"})); db.commit()
    assert client.post(base, json=body, headers=riya).status_code == 200                                 # a verified provider's active service
