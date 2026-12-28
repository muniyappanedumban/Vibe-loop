"""Boost several posts at once (features.boostMany, OFF, vibeloop9): one budget split evenly, the same money guards, one receipt."""
import pytest
from app import models as M, spark_boost as SB
from app.db import SessionLocal
from tests.conftest import login
from app.routes_advertisers import wallet
from tests.test_spark_boost import creator_wallet, on, post  # noqa: F401

@pytest.fixture(autouse=True)
def ads_on(monkeypatch):
    from app import config
    from app.cache import cache
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "adsManager", True); cache.clear()

def many_on(monkeypatch):
    from app.cache import cache
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "boostMany", True); cache.clear()

def body(ids, budget=30000, **kw): return {"targetKind": "post", "targetIds": ids, "budget": budget, **kw}

def test_off_means_not_found(client, admin, dated):
    on(client, admin); h, adv = creator_wallet(client, admin); ids = [post("u5"), post("u5")]
    assert client.post("/boosts/many", json=body(ids), headers=h).status_code == 404
    assert client.get("/boosts/many/bmn_x", headers=h).status_code == 404
    assert client.get("/admin/boosts/many", headers=admin).status_code == 200      # staff always see the list, even empty

def test_one_budget_splits_evenly_with_one_receipt(client, admin, dated, monkeypatch):
    many_on(monkeypatch); on(client, admin); h, adv = creator_wallet(client, admin); ids = [post("u5"), post("u5"), post("u5")]
    r = client.post("/boosts/many", json=body(ids + [ids[0]], budget=33001), headers=h); assert r.status_code == 200, r.text
    g = r.json(); assert g["each"] == 11000 and g["budget"] == 33000 and len(g["boosts"]) == 3 and g["active"] == 3 and g["spent"] == 0
    assert sorted(b["targetId"] for b in g["boosts"]) == sorted(ids) and all(b["budget"] == 11000 and b["kind"] == "paid" for b in g["boosts"])
    with SessionLocal() as db:
        rows = db.query(SB.SparkBoost).filter(SB.SparkBoost.author_id == "u5").all()
        assert len(rows) == 3 and {x.advertiser_id for x in rows} == {adv["id"]}
        assert db.query(M.KV).filter(M.KV.ns == SB.MANY).count() == 1
    assert client.get(f"/boosts/many/{g['group']}", headers=h).json()["group"] == g["group"]
    assert client.get(f"/boosts/many/{g['group']}", headers=login(client, "u6@demo.vibeloop.app")).status_code == 404      # the buyer's own
    mine = client.get("/boosts", headers=h).json()["boosts"]; assert len(mine) == 3
    staff = client.get("/admin/boosts/many", headers=admin).json()["items"]; assert [x["group"] for x in staff] == [g["group"]]
    with SessionLocal() as db: assert wallet(db, adv["id"]) == 100000      # nothing is charged until a boosted post is seen, like a single boost

def test_every_post_must_be_boostable_and_meet_the_minimum(client, admin, dated, monkeypatch):
    many_on(monkeypatch); on(client, admin); h, adv = creator_wallet(client, admin); a, b, c = post("u5"), post("u5"), post("u5")
    assert client.post("/boosts/many", json=body([a, a]), headers=h).status_code == 400      # two different posts
    assert client.post("/boosts/many", json=body([a, b], budget=15000), headers=h).status_code == 400      # ₹75 each is under the ₹100 minimum
    assert client.post("/boosts/many", json=body([a, post("u6")]), headers=h).status_code in (403, 404)      # not one's own
    assert client.post("/boosts", json={"targetKind": "post", "targetId": b, "budget": 10000}, headers=h).status_code == 200
    r = client.post("/boosts/many", json=body([a, b, c]), headers=h); assert r.status_code == 409 and b in r.json()["detail"]
    with SessionLocal() as db: assert db.query(SB.SparkBoost).filter(SB.SparkBoost.target_id.in_([a, c])).count() == 0      # all or nothing
    assert client.post("/boosts/many", json=body([a, c], budget=10**6), headers=h).status_code == 402      # ₹10,000 is more than the ₹1,000 wallet      # more than the wallet holds

def test_the_switch_has_its_plain_line_and_inventory_row():
    import json
    from app.feature_registry import META
    assert META["boostMany"][0] == "glow"
    assert "boostMany" in json.load(open("app/data/switch_lines.json")) and "boostMany" in json.load(open("app/data/feature_inventory.json"))
