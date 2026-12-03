"""A01 · several brands under one advertiser: add/edit/archive own brands, campaigns use only their own active brand,
the Sponsored label names the brand, no borrowing another business's brand, staff verification stays with staff."""
import time
from app.db import SessionLocal
from app import models as M
from tests.conftest import login
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # who buys and sells here is an adult; the seed's people have no date


def biz(client, h, name, email):
    r = client.post("/business/account", headers=h, json={"businessName": name, "email": email, "category": "food"})
    assert r.status_code == 200, r.text; return r.json()


def test_brands_under_one_advertiser(client, admin, riya):
    client.put("/admin/money/settings", headers=admin, json={"money": True, "ads": True, "reason": "test setup"})
    a = biz(client, riya, "Kovai Foods", "hi@kovaifoods.example")
    b1 = client.post("/business/brands", headers=riya, json={"name": "Kovai Sweets", "website": "https://kovaisweets.example"}).json()
    b2 = client.post("/business/brands", headers=riya, json={"name": "Kovai Snacks"}).json()
    assert b1["advertiserId"] == a["id"] and b1["verified"] is False and b1["ownership"] == "external"
    assert client.post("/business/brands", headers=riya, json={"name": "kovai sweets"}).status_code == 409          # same name twice
    assert client.post("/business/brands", headers=riya, json={"name": "Bad", "website": "http://x.example"}).status_code == 422
    assert {x["name"] for x in client.get("/business/brands", headers=riya).json()} == {"Kovai Sweets", "Kovai Snacks"}
    # another business can't see, edit or use these brands
    other = login(client, "u4@demo.vibeloop.app"); biz(client, other, "Other Co", "o@other.example")
    assert client.get("/business/brands", headers=other).json() == []
    assert client.put(f"/business/brands/{b1['id']}", headers=other, json={"name": "Stolen"}).status_code == 404
    now = int(time.time() * 1000)
    cmp = lambda h, brand: client.post("/business/campaigns", headers=h, json={"name": "Brand test", "type": "profile_promotion", "objective": "reach", "pricing": "cpm",
        "budget": 150000, "startAt": now + 3600_000, "endAt": now + 5 * 86400_000, "targeting": {"countries": ["IN"]}, "placements": ["feed"], "creative": {"brandId": brand}})
    assert cmp(other, b1["id"]).status_code == 400                                                                    # no borrowing
    ok = cmp(riya, b2["id"]); assert ok.status_code == 200, ok.text
    # staff verification is not the advertiser's to set; a rename clears it
    with SessionLocal() as db:
        from app.brands import Brand
        db.get(Brand, b1["id"]).verified = True; db.commit()
    assert client.put(f"/business/brands/{b1['id']}", headers=riya, json={"name": "Kovai Sweets Co"}).json()["verified"] is False
    assert client.post(f"/business/brands/{b2['id']}/archive", headers=riya).json()["status"] == "archived"
    assert cmp(riya, b2["id"]).status_code == 400                                                                     # archived: not for new campaigns
    from app.business_brands import sponsor_name
    with SessionLocal() as db:
        from app import models_ads as A
        adv = db.get(A.Advertiser, a["id"])
        assert sponsor_name(db, adv, {"brandId": b1["id"]}) == "Kovai Sweets Co" and sponsor_name(db, adv, {}) == "Kovai Foods"
