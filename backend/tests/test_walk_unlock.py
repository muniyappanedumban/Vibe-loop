"""Next phase #24 walk-and-unlock (features.walkUnlock OFF): a store's own offer opens only after the buyer came to the store."""
import pytest
from fastapi import HTTPException
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models_shop as S, shop_money as MO, code_desk as CD


def _seed():
    db = SessionLocal()
    db.merge(S.ShopStore(id="sst_walk", owner_id="usr_riya", name="Walk Store", state="open", lat=12.1270, lng=78.1580)); db.flush()
    db.merge(S.ShopOffer(id="sof_walk", store_id="sst_walk", name="Visit deal", text="10% at the shop", rule={"bps": 1000, "arrive": True, "arriveM": 100}, state="live"))
    db.commit(); db.close()


def test_rule_only_for_a_stores_own_offer():
    with pytest.raises(HTTPException): MO.check_offer({"bps": 1000, "arrive": True}, False)
    with pytest.raises(HTTPException): MO.check_offer({"bps": 1000, "arrive": True, "arriveM": 5000}, True)
    assert MO.check_offer({"bps": 1000, "arrive": True, "arriveM": 120}, True)["arrive"] is True


def test_closed_while_off_and_until_here(client, riya, monkeypatch):
    _seed(); rows = [{"id": "sof_walk", "arrive": True}, {"id": "other"}]
    db = SessionLocal(); assert CD.not_for(db, "usr_riya", rows) >= {"sof_walk"}; db.close()
    assert client.post("/shop/offers/sof_walk/here", headers=riya, json={"lat": 12.127, "lng": 78.158}).status_code == 404
    for k in ("shop", "shopOffers", "walkUnlock"): monkeypatch.setitem(BASE["features"], k, True)      # an offer stands in the shop
    far = client.post("/shop/offers/sof_walk/here", headers=riya, json={"lat": 12.20, "lng": 78.158})
    assert far.status_code == 409 and "100 m" in far.json()["detail"]
    db = SessionLocal(); assert "sof_walk" in CD.not_for(db, "usr_riya", rows); db.close()
    assert client.post("/shop/offers/sof_walk/here", headers=riya, json={"lat": 12.1275, "lng": 78.1582}).json()["unlocked"] == "sof_walk"
    db = SessionLocal(); assert "sof_walk" not in CD.not_for(db, "usr_riya", rows)
    assert db.get(__import__("app.models", fromlist=["KV"]).KV, ("walk_unlock", "usr_riya:sof_walk")).value.keys() == {"at"}; db.close()
