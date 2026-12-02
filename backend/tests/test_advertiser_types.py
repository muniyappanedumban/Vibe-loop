"""Owner R26: advertiser types — normal (a regular account with a business account), professional (professional/organisation account
mode), house (admin-made ads). Derived from the account mode; no rule differs by type until the owner sets one."""
import pytest
from app.db import SessionLocal
from app import models as M
pytestmark = pytest.mark.usefixtures("dated")


def biz(client, h, name="Dosa Corner"):
    client.put("/admin/money/settings", json={"money": True, "ads": True, "reason": "test setup"}, headers=client.admin)   # the ads money switch needs a reason (develop)
    r = client.post("/business/account", json={"businessName": name, "email": "a@b.co", "category": "food"}, headers=h); assert r.status_code == 200, r.text
    return r.json()


def test_normal_then_professional_follows_the_account_mode(client, admin, riya):
    client.admin = admin
    a = biz(client, riya); assert a["advertiserType"] == "normal"
    with SessionLocal() as db: db.merge(M.KV(ns="acct_mode", key="usr_riya", value={"mode": "professional"})); db.commit()
    assert client.get("/business/account", headers=riya).json()["advertiserType"] == "professional"
    assert [x["id"] for x in client.get("/admin/advertisers?type=professional", headers=admin).json()] == [a["id"]]
    assert client.get("/admin/advertisers?type=normal", headers=admin).json() == []
    assert client.get("/admin/advertisers?type=vip", headers=admin).status_code == 422


def test_house_ads_are_labelled(client, admin):
    r = client.put("/admin/ads", json=[{"title": "VibeLoop tip", "url": "https://vibeloop.app/tips", "sponsor": "VibeLoop"}], headers=admin)
    assert r.status_code == 200 and all(x["advertiserType"] == "house" for x in client.get("/admin/ads", headers=admin).json())
