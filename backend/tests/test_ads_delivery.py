"""R114 port: why an ad did or did not show. Real auctions only, OFF until an admin turns it on."""
import pytest
from app import ads_delivery as D
from app.db import SessionLocal
from tests.conftest import login
from tests.test_ads_auction import setup, advertiser, campaign, fake_provider  # noqa: F401


pytestmark = pytest.mark.usefixtures("dated")   # advertisers are adults; the seed's people have no date


@pytest.fixture(autouse=True)
def empty():
    with D._lock: D._buf.clear()


def flush():
    with SessionLocal() as db: return D.flush(db)


def test_off_counts_nothing_then_won_and_outranked_and_never_the_preview(client, admin, riya):
    setup(client, admin); bob = login(client, "u4@demo.vibeloop.app")
    advertiser(client, admin, riya, "High bidder"); advertiser(client, admin, bob, "Low bidder")
    hi = campaign(client, admin, riya, bid={"bidType": "cpm", "maxBid": 50000}); lo = campaign(client, admin, bob, bid={"bidType": "cpm", "maxBid": 20000})
    viewer = login(client, "u5@demo.vibeloop.app")
    client.get("/ads/slot?place=feed", headers=viewer); assert not D._buf and client.get(f"/business/campaigns/{hi['id']}/delivery", headers=riya).status_code == 404
    base = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}      # kept: a save replaces the whole layer
    assert client.put("/admin/config/base", headers=admin, json={**base, "features": {**(base.get("features") or {}), "adsDelivery": True}}).status_code == 200
    client.get("/admin/ads/auction/preview?userId=u5&place=feed", headers=admin); assert not D._buf
    assert client.get("/ads/slot?place=feed", headers=viewer).json()["ad"]["campaignId"] == hi["id"]
    assert flush() == 2 and flush() == 0
    d = client.get(f"/business/campaigns/{hi['id']}/delivery", headers=riya).json(); assert d["auctions"] is None and d["totals"] is None and "Too few" in d["tips"][0]      # one auction would show one person
    for n in (1, 8): assert client.get(f"/business/campaigns/{hi['id']}/delivery?days={n}", headers=riya).status_code == 422      # never a single day, nor one worked out from two answers
    for _ in range(63): D.record({hi["id"]: "won", lo["id"]: "outranked"})
    flush(); d = client.get(f"/business/campaigns/{hi['id']}/delivery", headers=riya).json(); assert d["totals"]["won"] == 60 and d["auctions"] == 60 and d["winRate"] == 1.0 and "days" not in d
    d = client.get(f"/business/campaigns/{lo['id']}/delivery", headers=bob).json(); assert d["totals"]["outranked"] == 60 and d["totals"]["won"] == 0 and "ranked higher" in d["tips"][0]
    assert client.get(f"/business/campaigns/{hi['id']}/delivery", headers=bob).status_code == 404      # not theirs


def test_counts_add_up_survive_a_failed_write_and_old_days_go(client, monkeypatch):
    D.record({"c1": "won"}); flush(); D.record({"c1": "won", "c2": "pacedOut"})
    class Broken:
        def execute(self, *a): raise RuntimeError("down")
        def rollback(self): pass
    with pytest.raises(RuntimeError): D.flush(Broken())
    assert flush() == 2
    from app import models as M
    with SessionLocal() as db:
        assert db.get(M.KV, ("addeliv", f"c1:{D._day()}")).value["won"] == 2
        db.add(M.KV(ns="addeliv", key=f"c1:{D._day(back=91)}", value={})); db.commit(); D.purge(db)
        assert db.get(M.KV, ("addeliv", f"c1:{D._day(back=91)}")) is None and db.get(M.KV, ("addeliv", f"c1:{D._day()}"))
