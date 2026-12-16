"""Festival planner, reach estimate and two versions (owner 16 Dec): OFF, checked dates only, no promise without data, a fair split."""
import datetime as dt
import pytest
from app import ad_parts as P, ad_tools as T, models as M, models_ads as A
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from app.routes_advertisers import day
from tests.conftest import login
from tests.test_ad_creatives import DAY, setup, go_live, upload, fake_provider  # noqa: F401
from tests.test_ad_parts import _on
pytestmark = pytest.mark.usefixtures("dated")
KEYS = ("adsFestival", "adsOffer", "adsReach", "adsVersions")


def _ad(client, admin, riya, cid, title, approve=True):
    cr = client.post(f"/business/campaigns/{cid}/creatives", json={"format": "image", "cta": "Learn more", "url": "https://dosa.example.com", "title": title, "media": [{"mediaId": upload(client, riya)}]}, headers=riya).json()
    if approve: client.post(f"/business/creatives/{cr['id']}/submit", headers=riya); client.post(f"/admin/ads/creatives/{cr['id']}/review", json={"action": "approve"}, headers=admin)
    return cr["id"]


def test_festivals_need_a_checker_and_fit_the_state(client, admin, riya, monkeypatch):
    for k in KEYS: assert BASE["features"][k] is False
    assert client.get("/business/festivals?state=TN", headers=riya).status_code == 404
    _on(monkeypatch, "adsFestival"); far = (T._today() + dt.timedelta(days=28)).isoformat(); near = (T._today() + dt.timedelta(days=3)).isoformat()
    h = client.get("/admin/support/hours", headers=admin).json()
    client.put("/admin/support/hours", json={"holidays": [*h["holidays"], {"date": far, "name": "Pongal", "kind": "festival"}]}, headers=admin)
    assert client.get("/business/festivals?state=TN", headers=riya).json()["items"] == []      # on the list, but nobody checked the date
    b = {"date": far, "name": "Pongal", "states": ["tn"], "source": "Tamil Nadu holiday order 2026"}
    assert client.put("/admin/ads/festivals", json=b, headers=riya).status_code == 403
    assert client.put("/admin/ads/festivals", json={**b, "source": ""}, headers=admin).status_code == 422 and client.put("/admin/ads/festivals", json={**b, "states": ["ZZ"]}, headers=admin).status_code == 400
    r = client.put("/admin/ads/festivals", json=b, headers=admin); assert r.status_code == 200, r.text
    got = next(x for x in r.json()["items"] if x["name"] == "Pongal"); assert got["check"]["by"] and got["check"]["source"].startswith("Tamil") and got["check"]["states"] == ["TN"]
    assert client.put("/admin/ads/festivals", json={"date": near, "name": "Shop day", "source": "Our own list"}, headers=admin).status_code == 200      # new: goes on the staff's list
    tn = client.get("/business/festivals?state=TN", headers=riya).json()["items"]; assert [x["name"] for x in tn] == ["Shop day", "Pongal"]
    s = tn[1]["steps"]; assert [(x["step"], x["sells"], x["past"]) for x in s] == [("show", True, False), ("early", True, False), ("greeting", False, False)] and s[2]["date"] == far
    assert [x["past"] for x in tn[0]["steps"]] == [True, True, False]      # too late for the first two
    assert "by" not in str(tn[0].keys()) and [x["name"] for x in client.get("/business/festivals?state=KL", headers=riya).json()["items"]] == ["Shop day"]
    got = client.delete(f"/admin/ads/festivals?date={far}&name=Pongal", headers=admin); assert got.status_code == 200
    assert [x["name"] for x in client.get("/business/festivals?state=TN", headers=riya).json()["items"]] == ["Shop day"]


def test_reach_is_a_range_or_nothing(client, admin, riya, monkeypatch):
    setup(client, admin, riya); now = M.now_ms(); b = {"budget": 60000, "startAt": now, "endAt": now + 2 * DAY, "placements": ["feed"], "targeting": {}}
    assert client.post("/business/campaigns/reach", json=b, headers=riya).status_code == 404
    _on(monkeypatch, "adsReach"); from app import ad_zones as Z
    r = client.post("/business/campaigns/reach", json=b, headers=riya).json(); assert r["people"] is None and r["why"] == "few" and r["most"] == 60000
    from app import ad_people as PPL
    monkeypatch.setattr(PPL, "count", lambda db, t, n: 7000); cache.clear()
    r = client.post("/business/campaigns/reach", json=b, headers=riya).json(); assert r["people"] is None and r["why"] == "data"      # people match, but we have no showings to go on
    monkeypatch.setattr(T, "times_each", lambda db: (1.0, 2.0))
    r = client.post("/business/campaigns/reach", json=b, headers=riya).json(); p = r["people"]; q = client.post("/business/campaigns/quote", json=b, headers=riya).json()["estImpressions"]
    assert 0 < p["min"] <= p["max"] <= min(10_000, q["max"]) and p["min"] <= 5000 and r["kind"] == "estimated" and Z.MIN_SHOWN == 1000
    assert client.post("/business/campaigns/reach", json={**b, "dailyCap": 10000}, headers=riya).json()["most"] <= 30000


def test_two_versions(client, admin, riya, monkeypatch):
    _, cp = setup(client, admin, riya); go_live(client, admin, riya, cp); cid = cp["id"]; url = f"/business/campaigns/{cid}/two-versions"
    a, b = _ad(client, admin, riya, cid, "Crispy dosa near you"), _ad(client, admin, riya, cid, "Ghee dosa"); c = _ad(client, admin, riya, cid, "Waiting", approve=False)
    assert client.get(url, headers=riya).status_code == 404
    _on(monkeypatch, "adsVersions"); go = lambda **k: client.post(url, json={"a": a, "b": b, "days": 5, **k}, headers=riya)
    assert client.get(url, headers=login(client, "u5@demo.vibeloop.app")).status_code == 404
    assert go(b=c).status_code == 400 and go(b=a).status_code == 400 and go(days=20).status_code == 400      # not approved; the same ad; longer than the admin allows
    r = go(); assert r.status_code == 200, r.text; assert go().status_code == 409
    v = login(client, "u5@demo.vibeloop.app"); seen = {client.get("/ads/slot?place=feed", headers=v).json()["ad"]["creative"]["id"] for _ in range(3)}; assert len(seen) == 1 and seen <= {a, b}
    class X:      # the split is even and stays the same
        def __init__(s, i): s.id = i
    with SessionLocal() as db:
        got = [T.version_for(db, cid, f"u{i}", [X(a), X(b), X("other")])[0].id for i in range(1000)]
        assert 430 < got.count(a) < 570 and got.count(a) + got.count(b) == 1000 and T.version_for(db, cid, "u1", [X(a)])[0].id == a
        t = T._test(db, cid); d = day()
        for crid, n, k in ((a, 900, 60), (b, 1200, 110)):
            db.merge(M.KV(ns=P.NS, key=f"{cid}:{d}:{0 if crid == a else 1}", value={crid: {"impression": n, "click": k, "cost": 0, "many": True}}))
        db.commit(); assert t["status"] == "running"
    r = client.get(url, headers=riya).json()["test"]; assert r["enough"] is False and r["ahead"] is None and r["versions"][0]["views"] is None and r["need"] == 1000
    with SessionLocal() as db: db.merge(M.KV(ns=P.NS, key=f"{cid}:{d}:0", value={a: {"impression": 1000, "click": 50, "cost": 0, "many": True}})); db.commit()
    r = client.get(url, headers=riya).json()["test"]; assert r["enough"] and r["ahead"] == "B" and [x["taps"] for x in r["versions"]] == [50, 110]
    assert client.post(url + "/use", json={"use": c}, headers=riya).status_code == 400
    r = client.post(url + "/use", json={"use": b}, headers=riya).json()["test"]; assert r["status"] == "chosen" and r["use"] == b
    for who in ("u4", "u5", "u6"):
        ad = client.get("/ads/slot?place=feed", headers=login(client, f"{who}@demo.vibeloop.app")).json()["ad"]; assert not ad or ad["creative"]["id"] == b
    assert client.post(url + "/end", json={}, headers=riya).json()["test"]["use"] is None
    with SessionLocal() as db: assert db.get(A.Campaign, cid).status == "active"

def test_admin_gets_every_shop_limit_also_from_an_older_saved_policy(client, admin):
    from app import models as M, shop_ads as SHOP
    from app.db import SessionLocal
    assert set(client.get("/admin/ads/policy", headers=admin).json()["shop"]) >= set(SHOP.DEFAULTS)
    with SessionLocal() as db:
        r = db.query(M.KV).filter_by(ns="ads", key="policy").first(); old = r.value if r else None
        db.merge(M.KV(ns="ads", key="policy", value={**(old or {}), "shop": {"app": True, "web": True, "minSlotMinutes": 60, "holdsPerDay": 5, "minPeople": 1000, "looksFor": {}}})); db.commit()
    try: s = client.get("/admin/ads/policy", headers=admin).json()["shop"]; assert s["versionViews"] == 1000 and s["versionDays"] == 14 and s["minSlotMinutes"] == 60
    finally:
        with SessionLocal() as db:
            r = db.query(M.KV).filter_by(ns="ads", key="policy").first()
            if old is None: db.delete(r)
            else: r.value = old
            db.commit()
