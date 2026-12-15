"""What worked, by day, area, ad and group; an ad group's own circle and budget for a day (owner 15 Dec 2026). OFF; few people = no numbers."""
import pytest
from app import ad_parts as P, ad_groups as AG, models as M, models_ads as A
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from app.routes_advertisers import day
from tests.conftest import login
from tests.test_ad_creatives import DAY, setup, go_live, upload, fake_provider  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")

@pytest.fixture
def live(client, admin, riya):
    _, cp = setup(client, admin, riya); go_live(client, admin, riya, cp)
    cr = client.post(f"/business/campaigns/{cp['id']}/creatives", json={"format": "image", "cta": "Learn more", "url": "https://dosa.example.com", "title": "Dosa", "media": [{"mediaId": upload(client, riya)}]}, headers=riya).json()
    client.post(f"/business/creatives/{cr['id']}/submit", headers=riya); client.post(f"/admin/ads/creatives/{cr['id']}/review", json={"action": "approve"}, headers=admin)
    return cp["id"], cr["id"]

def _on(mp, *keys):
    for k in keys: mp.setitem(BASE["features"], k, True)
    cache.clear()

def _see(client, v, cid):
    ad = client.get("/ads/slot?place=feed", headers=v).json()["ad"]; assert ad and ad["campaignId"] == cid
    return client.post(f"/ads/campaigns/{cid}/event", json={"type": "impression", "session": "s1", "token": ad["token"]}, headers=v).json()

def test_off_and_only_the_owner(client, riya, live, monkeypatch):
    cid, _ = live; url = f"/business/campaigns/{cid}/parts"
    for k in ("adsDayReports", "adsFormatPage", "adGroups"): assert BASE["features"][k] is False
    assert client.get(url, headers=riya).status_code == 404 and client.get(url).status_code == 401
    _on(monkeypatch, "adsDayReports")
    assert client.get(url, headers=login(client, "u5@demo.vibeloop.app")).status_code == 404 and client.get(url + "?days=3", headers=riya).status_code == 422

def test_few_people_show_no_numbers_and_enough_do(client, riya, live, monkeypatch):
    cid, crid = live; _on(monkeypatch, "adsDayReports")
    assert _see(client, login(client, "u5@demo.vibeloop.app"), cid)["counted"] is True
    r = client.get(f"/business/campaigns/{cid}/parts", headers=riya).json(); t = r["days"][-1]
    assert len(client.get(f"/business/campaigns/{cid}/parts?days=30", headers=riya).json()["days"]) == 30
    assert len(r["days"]) == 7 and t["few"] and t["impressions"] is None and t["spent"] > 0 and r["areas"] == [] and r["ads"][0]["id"] == crid and r["ads"][0]["few"] and r["ads"][0]["clicks"] is None and r["ideas"] == []
    with SessionLocal() as db:      # twenty-four more people, some from one town
        now = M.now_ms(); d = day(now)
        for i in range(24):
            uid = f"pp{i}"; db.add(M.User(id=uid, handle=f"@pp{i}", name="P", email=f"pp{i}@x.test", password_hash="x", city="Erode"))
            db.add(A.AdEvent(campaign_id=cid, user_id=uid, kind="impression", dedupe=f"t{i}", cost=0, day=d)); P.count(db, cid, crid, uid, "impression", 0, d)
            if i < 6: db.add(A.AdEvent(campaign_id=cid, user_id=uid, kind="click", dedupe=f"c{i}", cost=0, day=d)); P.count(db, cid, crid, uid, "click", 0, d)
            db.flush()
        db.commit()
    r = client.get(f"/business/campaigns/{cid}/parts", headers=riya).json()
    assert r["days"][-1]["impressions"] == 25 and r["days"][-1]["clicks"] == 6 and r["areas"] == [{"name": "Erode", "people": 20, "clicked": 6}] and r["formats"][0] | {"spent": 0} == {"name": "image", "few": False, "spent": 0, "impressions": 25, "clicks": 6, "rate": 0.24}
    with SessionLocal() as db: assert not any("pp1" in str(x.value) for x in db.query(M.KV).filter(M.KV.ns == P.NS))      # no person's id is kept

def test_ideas_name_their_figure():
    rows = [{"day": f"2026-12-{14 + i}", "impressions": 400, "clicks": n, "spent": 0} for i, n in enumerate((5, 4, 6, 5, 4, 20))]
    i = P.ideas(None, rows, [{"name": "Erode", "people": 100, "clicked": 20}, {"name": "Karur", "people": 100, "clicked": 5}], [{"name": "carousel", "impressions": 500, "clicks": 30, "rate": .06}, {"name": "video", "impressions": 500, "clicks": 10, "rate": .02}], [])
    assert [x["do"] for x in i] == ["budget", "place", "ads"] and "20 of 44 taps came on Saturday." == i[0]["why"] and "Erode" in i[1]["title"] and "carousel" in i[2]["title"]
    assert P.ideas(None, rows[:2], [], [], []) == []

def test_a_group_has_its_own_circle_and_budget_for_a_day(client, admin, riya, live, monkeypatch):
    cid, crid = live; url = f"/business/campaigns/{cid}/groups"; _on(monkeypatch, "adGroups"); g = {"name": "Near the shop", "creatives": [crid]}; spot = {"lat": 11.017, "lng": 76.967, "km": 5, "label": "Cross Cut Road"}
    assert client.put(url, json={"groups": [{**g, "targeting": {"radius": spot}}]}, headers=riya).status_code == 400      # circles are switched off by LoopVib
    client.put("/admin/ads/policy", json={"radius": {"enabled": True, "minKm": 2, "maxKm": 20}}, headers=admin)
    assert client.put(url, json={"groups": [{**g, "targeting": {"radius": {**spot, "km": 1}}}]}, headers=riya).status_code == 400 and client.put(url, json={"groups": [{**g, "dayCap": 99_999_999}]}, headers=riya).status_code == 400
    r = client.put(url, json={"groups": [{**g, "targeting": {"radius": spot}}]}, headers=riya).json()["groups"][0]; assert r["targeting"]["radius"]["km"] == 5
    v = login(client, "u5@demo.vibeloop.app"); assert client.get("/ads/slot?place=feed", headers=v).json()["ad"] is None      # this viewer is not in the circle
    r = client.put(url, json={"groups": [{**g, "dayCap": 100}]}, headers=riya).json()["groups"][0]; assert r["dayCap"] == 100
    assert _see(client, v, cid)["counted"] is True
    with SessionLocal() as db:
        c = db.get(A.Campaign, cid); d = day(M.now_ms()); left = AG.left_today(db, c, crid, d); assert 0 <= left < 100
        P.count(db, cid, crid, "x", "impression", left, d); db.commit(); assert AG.left_today(db, c, crid, d) == 0
    assert client.get("/ads/slot?place=feed", headers=login(client, "u5@demo.vibeloop.app")).json()["ad"] is None      # used for today
    with SessionLocal() as db: assert AG.left_today(db, db.get(A.Campaign, cid), crid, "2030-01-01") == 100      # tomorrow it runs again

def test_the_admin_says_which_businesses_may_use_a_look(client, admin, riya, live, monkeypatch):
    _on(monkeypatch, "adsFormatPage"); cid, crid = live; look = lambda: client.get("/business/ads/options", headers=riya).json()["looks"]; put = lambda v: client.put("/admin/ads/policy", json={"shop": {"looksFor": v}}, headers=admin)
    assert "carousel" in look() and "banner_ad" not in look()      # a new look stays shut until marketing turns it on
    for bad in ({"poster": ["verified"]}, {"carousel": ["friends"]}, {"carousel": "verified"}, ["carousel"]): assert put(bad).status_code == 400, bad
    assert put({"text": ["organisation"], "image": []}).status_code == 200 and "text" not in look() and "image" in look()
    words = {"format": "text", "title": "Dosa today", "body": "Fresh dosa from six in the morning."}
    r = client.post(f"/business/campaigns/{cid}/creatives", json=words, headers=riya); assert r.status_code == 403 and "kind of business" in r.json()["detail"]
    assert client.put(f"/business/creatives/{crid}", json=words, headers=riya).status_code == 403
    assert put({}).status_code == 200 and client.post(f"/business/campaigns/{cid}/creatives", json=words, headers=riya).status_code == 200
