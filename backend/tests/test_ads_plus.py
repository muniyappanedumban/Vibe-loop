"""Ads Manager group (ads_plus.py): OFF hides each part; on, pincode, match and rival rules sit a campaign out; gifts need finance."""
from app import models as M
from app import models_ads as A
from app import next_ads as NA
from app.db import SessionLocal
from tests.test_next_ads import _setup
from tests.test_trust_safety import cfg
from app.ads_plus import KEYS


def test_off_then_rules(client, admin, riya):
    _setup()
    assert client.get("/business/campaigns/na_c/health", headers=riya).status_code == 404
    cfg(client, admin, {"features": {k: True for k in KEYS}})
    h = client.get("/business/campaigns/na_c/health", headers=riya).json(); assert 0 <= h["score"] <= 100 and len(h["fixes"]) <= 3
    assert client.put("/business/campaigns/na_c/next", headers=riya, json={"pincodes": ["12"]}).status_code == 400
    assert client.put("/business/campaigns/na_c/next", headers=riya, json={"pincodes": ["600001"], "matchMode": "pause"}).status_code == 200
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); c = db.get(A.Campaign, "na_c")
        assert NA.keep(db, u, c, M.now_ms()) == "pincode"
    r = client.put("/admin/ads/plus", headers=admin, json={"matches": [{"name": "Final", "from": 0, "to": M.now_ms() + 99_999}], "reason": "test"}); assert r.status_code == 200
    client.put("/business/campaigns/na_c/next", headers=riya, json={"matchMode": "pause"})
    with SessionLocal() as db:
        assert NA.keep(db, db.get(M.User, "usr_riya"), db.get(A.Campaign, "na_c"), M.now_ms()) == "match"
    assert client.post("/business/ads/gifts", headers=riya, json={"to": "na_a", "amount": 500}).status_code == 400   # not to itself
    assert client.post("/business/ads/yesterday/hush", headers=riya).json()["sent"] is True


def test_the_most_for_a_click_outlives_a_phone_that_does_not_know_it(client, admin, riya):
    _setup(); cfg(client, admin, {"features": {"budgetGuard": True, "regionalAdPacks": True}}); put = lambda **b: client.put("/business/campaigns/na_c/next", headers=riya, json=b).json()      # noqa: E731
    assert put(stopCpc=500)["stopCpc"] == 500 and put(salaryWeek=True)["stopCpc"] == 500 and "stopCpc" not in put(stopCpc=None)
    assert "items" in client.get("/ads/packs", headers=riya).json()      # both apps read this name


def test_search_words(client, admin, riya):
    _setup(); cfg(client, admin, {"features": {"adKeywords": True}})
    assert client.put("/business/campaigns/na_c/next", headers=riya, json={"keywords": ["Biryani"], "negatives": ["free"]}).json()["keywords"] == ["biryani"]
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); c = db.get(A.Campaign, "na_c")
        assert NA.keep(db, u, c, M.now_ms()) is None                     # not a search: words don't apply
        db.info["slot_query"] = "veg biryani near me"; assert NA.keep(db, u, c, M.now_ms()) is None
        db.info["slot_query"] = "free biryani"; assert NA.keep(db, u, c, M.now_ms()) == "negative"
        db.info["slot_query"] = "dosa"; assert NA.keep(db, u, c, M.now_ms()) == "keyword"
