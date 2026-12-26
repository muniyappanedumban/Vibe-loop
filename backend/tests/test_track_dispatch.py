import re
"""Gap parts 1 and 5 (vibeloop10): tracking links (trackLinks) and the dispatch desk (dispatchPlus), both OFF."""
from app.config_resolver import BASE
from app.db import SessionLocal
from app.models_shop_drivers import ShopJob
from tests.test_shop_drivers import people, driver, job      # noqa: F401  (fixture)
from tests.test_lift import lift      # noqa: F401  (fixture)

def test_off_is_404(client, riya, admin):
    assert not BASE["features"]["trackLinks"] and not BASE["features"]["dispatchPlus"]
    assert client.post("/shop-jobs/of/x/links", headers=riya, json={}).status_code == 404
    assert client.get("/t/abc").status_code == 404 and client.post("/t/abc", json={}).status_code == 404
    assert client.get("/admin/shop/dispatch", headers=admin).status_code == 404

def test_tracking_link(client, people, monkeypatch):
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "trackLinks", True); cache.clear()
    (h, uid), (h2, _), (hb, buyer), _ = people; driver(uid); job("sop_t", buyer_id=buyer)
    assert client.post("/shop-jobs/of/sop_t/links", headers=h2, json={}).status_code == 404      # not the buyer
    a = client.post("/shop-jobs/of/sop_t/links", headers=hb, json={"hours": 2}).json(); p = client.post("/shop-jobs/of/sop_t/links", headers=hb, json={"password": "rose1"}).json()
    v = client.post(f"/t/{a['token']}", json={}); assert v.status_code == 200 and v.json()["store"] == "Selvi Foods"
    # 4821 is the delivery code; a time in milliseconds can hold these digits by chance
    assert "blue gate" not in v.text and "Anu" not in v.text and "4821" not in re.sub(r"\b\d{13}\b", "", v.text) and "9000000001" not in v.text and "lat" not in v.text
    assert client.get(f"/t/{a['token']}").status_code == 200
    assert client.post(f"/t/{p['token']}", json={"password": "nope"}).status_code == 404 and client.post(f"/t/{p['token']}", json={"password": "rose1"}).status_code == 200
    ls = client.get("/shop-jobs/of/sop_t/links", headers=hb).json()["links"]; assert {x["token"]: x["opens"] for x in ls} == {a["token"]: 1, p["token"]: 1}
    gone = client.delete(f"/shop-jobs/of/sop_t/links/{a['token']}", headers=hb); assert gone.status_code == 200 and client.post(f"/t/{a['token']}", json={}).status_code == 404
    monkeypatch.setitem(BASE["features"], "trackLinks", False); cache.clear(); assert client.post(f"/t/{p['token']}", json={"password": "rose1"}).status_code == 404

def test_dispatch_desk(client, people, admin, monkeypatch):
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "dispatchPlus", True); cache.clear()
    (h, uid), (h2, u2), (hb, buyer), _ = people; driver(uid); driver(u2)
    for x in (h, h2): client.post("/me/driver/online", headers=x, json={"on": True})
    j1, j2, j3 = job("sop_a", buyer_id=buyer), job("sop_b", buyer_id=buyer), job("sop_c", buyer_id=buyer)
    d = client.get("/admin/shop/dispatch", headers=admin).json(); r = next(x for x in d["rows"] if x["id"] == j1)
    assert {n["id"] for n in r["near"]} == {uid, u2} and "blue gate" not in str(d) and sorted(d["batches"][0]) == sorted([j1, j2, j3])
    assert client.get("/admin/shop/dispatch", headers=h).status_code == 403
    assert client.post(f"/admin/shop/dispatch/{j1}/assign", headers=admin, json={"driverId": buyer, "reason": "nearest"}).status_code == 409      # not a free driver
    assert client.post(f"/admin/shop/dispatch/{j1}/assign", headers=admin, json={"driverId": uid, "reason": "nearest"}).json()["state"] == "taken"
    assert client.post(f"/admin/shop/dispatch/{j1}/assign", headers=admin, json={"driverId": u2, "reason": "again"}).status_code == 409
    assert client.post(f"/admin/shop/dispatch/{j1}/reassign", headers=admin, json={"reason": "driver stuck", "driverId": u2}).json()["state"] == "taken"
    with SessionLocal() as db: assert db.get(ShopJob, j1).driver_id == u2
    assert client.post("/admin/shop/dispatch/batch", headers=admin, json={"jobIds": [j2, j3], "driverId": uid, "reason": "same way"}).status_code == 200
    with SessionLocal() as db: assert {db.get(ShopJob, x).driver_id for x in (j2, j3)} == {uid}

def test_ride_link(lift, monkeypatch):      # noqa: F811
    from app.cache import cache
    from tests.test_lift import do, pick, want, yes
    monkeypatch.setitem(BASE["features"], "trackLinks", True); cache.clear()
    x = lift; x.m.fee = {"amount": 0, "gst": 0}; o = want(x); yes(x, o); pick(x, o); do(x, o, "here")
    c, h, other = x.c, x.u, x.u2
    assert c.post(f"/lift/rides/{o['id']}/links", headers=other, json={}).status_code == 404
    a = c.post(f"/lift/rides/{o['id']}/links", headers=h, json={"hours": 2}).json()
    v = c.post(f"/t/{a['token']}", json={}); assert v.status_code == 200 and v.json()["ride"] and v.json()["shown"] == "The driver is here" and "plate" not in v.text
    assert c.get(f"/lift/rides/{o['id']}/links", headers=h).json()["links"][0]["opens"] == 1
    gone = c.delete(f"/lift/rides/{o['id']}/links/{a['token']}", headers=h); assert gone.status_code == 200 and c.post(f"/t/{a['token']}", json={}).status_code == 404
