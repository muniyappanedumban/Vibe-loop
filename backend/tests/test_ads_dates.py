"""Dates of one version of an ad (ads_dates.py, owner's ads text §22): the festival picture on its days, the usual one before and after. The ad itself goes on."""
import pytest
from app import ads_dates as D, models as M
from app.db import SessionLocal
from app.routes_ad_creatives import AdCreative
from tests.conftest import login
from tests.test_ad_creatives import DAY, fake_provider, go_live, setup, upload  # noqa: F401
from tests.test_shop_ads import sw  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")

def version(c, admin, h, cid, title):
    x = c.post(f"/business/campaigns/{cid}/creatives", headers=h, json={"format": "image", "title": title, "url": "https://dosa.example.in", "media": [{"mediaId": upload(c, h)}]}).json()
    assert c.post(f"/business/creatives/{x['id']}/submit", headers=h).status_code == 200
    r = c.post(f"/admin/ads/creatives/{x['id']}/review", json={"action": "approve"}, headers=admin); assert r.status_code == 200, r.text; return x["id"]
def dates(c, h, crid, a=None, b=None): return c.put(f"/business/creatives/{crid}/dates", headers=h, json={"from": a, "until": b})
def shown(c, h): r = c.get("/ads/slot?place=feed", headers=h); assert r.status_code == 200, r.text; return ((r.json() or {}).get("ad") or {}).get("title")
def put(crid, a, b):
    """Dates that lie in the past: the route refuses them, time makes them."""
    with SessionLocal() as db: cr = db.get(AdCreative, crid); cr.lead_form = {**(cr.lead_form or {}), "dates": {k: v for k, v in (("from", a), ("until", b)) if v}}; db.commit()
def rows(c, h, cid): r = c.get(f"/business/campaigns/{cid}/creatives", headers=h).json(); return {x["id"]: x for x in r["creatives"]}, r["gap"]


def test_the_versions_change_by_themselves(client, admin, riya, sw):
    _, cp = setup(client, admin, riya); go_live(client, admin, riya, cp); cid, v = cp["id"], login(client, "u5@demo.vibeloop.app"); now = M.now_ms()
    usual, fest = version(client, admin, riya, cid, "Every day"), version(client, admin, riya, cid, "Festival")
    assert client.get("/ads/allowed", headers=riya).json()["versionDates"] is False and dates(client, riya, fest, now + DAY).status_code == 404 and "showFrom" not in rows(client, riya, cid)[0][fest]
    sw("adsManager", D.KEY); assert client.get("/ads/allowed", headers=riya).json()["versionDates"] is True
    for a, b in ((now + 2 * DAY, now + DAY), (None, now - DAY), (now + 30 * DAY, None), (0, None)): assert dates(client, riya, fest, a, b).status_code in (400, 422), (a, b)
    assert dates(client, v, fest, now + DAY).status_code in (403, 404)
    r = dates(client, riya, fest, now + DAY, now + 3 * DAY); assert r.status_code == 200 and r.json()["status"] == "approved" and (r.json()["showFrom"], r.json()["showUntil"], r.json()["gap"]) == (now + DAY, now + 3 * DAY, None)
    assert {shown(client, x) for x in (v, login(client, "u4@demo.vibeloop.app"))} == {"Every day"}      # not its days yet
    put(fest, now - DAY, now + DAY); assert dates(client, riya, usual, now + 2 * DAY).json()["gap"] == {"from": now + DAY, "until": now + 2 * DAY}; assert shown(client, v) == "Festival"
    assert rows(client, riya, cid)[1] == {"from": now + DAY, "until": now + 2 * DAY}; assert dates(client, riya, usual, now + DAY).json()["gap"] is None
    put(fest, now - 3 * DAY, now - DAY); assert shown(client, v) is None and rows(client, riya, cid)[1]["until"] == now + DAY      # its days are over and the usual one waits: the ad rests, and that is said
    sw(D.KEY, value=False); assert shown(client, v) is None and dates(client, riya, usual, now + 2 * DAY).status_code == 404      # closing the feature brings no old picture back
    assert dates(client, riya, usual).status_code == 200 and shown(client, v) == "Every day"      # taking dates away is always open


def test_an_edit_keeps_the_dates_and_a_copy_has_none(client, admin, riya, sw):
    _, cp = setup(client, admin, riya); cid = cp["id"]; now = M.now_ms(); sw("adsManager", D.KEY)
    one = version(client, admin, riya, cid, "Festival"); assert dates(client, riya, one, now + DAY, now + 2 * DAY).status_code == 200; old = rows(client, riya, cid)[0][one]
    r = client.put(f"/business/creatives/{one}", headers=riya, json={"format": "image", "title": "Festival lamps", "url": old["url"], "media": [{"mediaId": old["media"][0]["mediaId"]}]})
    assert r.status_code == 200 and (r.json()["status"], r.json()["title"], r.json()["showFrom"], r.json()["showUntil"]) == ("draft", "Festival lamps", now + DAY, now + 2 * DAY)
    two = client.post(f"/business/creatives/{one}/copy", headers=riya, json={"campaignId": cid}).json(); assert two["title"] == "Festival lamps" and "showFrom" not in two
    with SessionLocal() as db: a = db.get(AdCreative, one); db.add_all([AdCreative(campaign_id=cid, advertiser_id=a.advertiser_id, format="image", title=str(n)) for n in range(8)]); db.commit()
    r = client.post(f"/business/creatives/{one}/copy", headers=riya, json={"campaignId": cid}); assert r.status_code == 400 and "At most 10" in r.json()["detail"]      # a copy counts like a new one


def test_staff_give_an_ad_more_days_and_no_money_moves(client, admin, riya, sw):
    from tests.test_ads_free import money, pages
    _, cp = setup(client, admin, riya); cid = cp["id"]; u = f"/admin/campaigns/{cid}/more-days"; go = lambda h, n, why="Rain on two days": client.post(u, headers=h, json={"days": n, "reason": why})      # noqa: E731
    assert go(admin, 2).status_code == 404 and client.get("/admin/ad-review/meta", headers=admin).json()["moreDays"] is False; sw("adsManager", D.MORE); assert client.get("/admin/ad-review/meta", headers=admin).json()["moreDays"] is True
    assert go(riya, 2).status_code == 403 and go(admin, 2).status_code == 409      # staff only, and not a draft
    go_live(client, admin, riya, cp); assert go(admin, 0).status_code == 422 and go(admin, 91).status_code == 422 and go(admin, 2, "x").status_code == 422
    was = money(), pages(client, admin, riya); r = go(admin, 2); assert r.status_code == 200, r.text
    assert r.json()["endAt"] == cp["endAt"] + 2 * DAY and r.json()["budget"] == cp["budget"] and r.json()["left"] == 88 and (money(), pages(client, admin, riya)) == was
    with SessionLocal() as db: n = [x for x in db.query(M.Notice).filter_by(user_id="usr_riya", kind="business") if "2 days longer" in x.title]; assert len(n) == 1 and "Rain on two days" in n[0].body and "price stays the same" in n[0].body
    v = client.get(f"/business/campaigns/{cid}/versions", headers=riya).json(); assert "more_days" in str(v)
    assert go(admin, 88).status_code == 200; r = go(admin, 1); assert r.status_code == 400 and "0 are left" in r.json()["detail"]
    client.post(f"/admin/campaigns/{cid}/review", headers=admin, json={"action": "cancel", "note": "stopped for the test"}); assert go(admin, 1).status_code == 409
