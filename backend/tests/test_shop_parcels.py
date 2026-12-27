"""Parcels (features.shop, shopParcels; OFF): ways and prices that are true, the driver's job, a counter, who may see the addresses, and coming back."""
import pytest
from sqlalchemy import delete, select
from app.journal import JournalEntry as JE, JournalLine as JL
from app import models as M, models_shop as S, shop_admin as SA, shop_drivers as D, shop_parcels as PC
from app.config_resolver import BASE
from app.db import SessionLocal
from app.geo_india import GeoPin
from app.kvutil import kv_put
from app.models_shop_drivers import ShopJob
from tests.test_shop_drivers import driver, go, people  # noqa: F401  (people is the fixture)
pytestmark = pytest.mark.usefixtures("dated")
KEY = "abcdef123456"; FAR = {"name": "Meena", "phone": "9000000002", "address": "4 Anna Nagar"}

@pytest.fixture
def x(people, client, monkeypatch):  # noqa: F811
    monkeypatch.setitem(BASE["features"], "shopParcels", True); monkeypatch.setattr(SA, "on", lambda db, u, part="shop", **k: BASE["features"].get(part) is True)
    with SessionLocal() as db:
        db.execute(delete(M.KV).where(M.KV.ns == PC.NS)); db.execute(delete(S.ShopFeeRule))
        a = db.merge(GeoPin(pin="636999", state_code="TN", district_id="TN:dharmapuri", office="Dharmapuri", lat=12.12, lng=78.16)); b = db.merge(GeoPin(pin="570999", state_code="KA", district_id="KA:mysuru", office="Mysuru", lat=12.3, lng=76.64))
        here, there, at = a.pin, b.pin, (a.lat, a.lng); kv_put(db, "shop", "courierList", {"post": {"name": "India Post", "form": "AA999999999AA", "page": "https://www.indiapost.gov.in/?n={number}", "stateFrom": 2, "stateTo": 4, "indiaFrom": 3, "indiaTo": 6, "rules": {"IN": True}}}); db.commit()
    (h, uid), (b_, buyer), (o, other), *_ = people; driver(uid, works=["parcels"], allowed=["parcels"], pin=here, lat=at[0], lng=at[1])
    ask = {"from": {"name": "Riya", "phone": "9000000001", "address": "1 Lake Road", "pin": here}, "to": {**FAR, "pin": here}, "size": "small", "grams": 800, "what": "Sweets", "fragile": True}
    return type("X", (), dict(c=client, d=h, me=b_, other=o, ask=ask, far=there, here=here, uid=buyer))
def price(amount=4000):
    with SessionLocal() as db: db.add(S.ShopFeeRule(kind="delivery", rule={"kind": "delivery", "id": "r1", "from": 0, "on": True, "scope": {"service": "quick"}, "amount": amount}, from_at=0, by_id="t")); db.commit()
def ways(x, **k): r = x.c.post("/shop/parcels/ways", headers=x.me, json={**x.ask, **k}); assert r.status_code == 200, r.text; return r.json()
def book(x, code=200, **k): r = x.c.post("/shop/parcels", headers=x.me, json={**x.ask, "key": KEY, "way": "driver", "pricePaise": 4000, "allowed": True, **k}); assert r.status_code == code, r.text; return r.json()
def online(x): assert x.c.post("/me/driver/online", headers=x.d, json={"on": True}).status_code == 200

def test_off(client, riya):
    for m, p in (("get", "/shop/parcels"), ("get", "/shop/parcels/pcx"), ("post", "/shop/parcels/pcx/cancel"), ("post", "/shop/parcels/pcx/got")): assert client.request(m, p, headers=riya).status_code == 404, p
    assert BASE["features"].get("shopParcels") is False

def test_no_price_and_nobody_free_is_said(x):
    d = {w["id"]: w for w in ways(x)["ways"]}; assert d["driver"]["why"] == "No price yet" and d["driver"]["pricePaise"] is None and d["post"]["ready"] and d["post"]["pricePaise"] is None and d["post"]["days"] == [2, 4]
    book(x, 409); price(); assert ways(x)["ways"][0]["why"] == "Nobody is free now"; online(x); r = ways(x); assert r["ways"][0]["ready"] and r["best"] == "driver"
    r = ways(x, to={**FAR, "pin": x.far}); assert r["best"] == "post" and r["ways"][1]["days"] == [3, 6]
    assert ways(x, grams=40_000)["ways"][1]["why"] == "Up to 30 kg"

def test_a_driver_brings_it(x):
    price(); online(x); book(x, 422, allowed=False); book(x, 409, pricePaise=100); p = book(x); assert book(x)["id"] == p["id"] and p["state"] == "booked" and p["canCancel"]
    r = x.c.post("/me/driver/jobs", headers=x.d, json={}).json()["free"]; assert len(r) == 1 and "Lake Road" not in str(r) and "9000000001" not in str(r) and "Meena" not in str(r)      # before saying yes: the area only
    j = r[0]["id"]; v = x.c.post(f"/shop-jobs/{j}/take", headers=x.d).json(); assert "Lake Road" in v["fromAddress"] and "Anna Nagar" in v["to"]["address"] and v["cashAt"] == "picked" and "from" not in v["to"]
    go(x.c, x.d, j, "picked", 400); go(x.c, x.d, j, "picked", cashPaise=4000); g = x.c.get(f"/shop/parcels/{p['id']}", headers=x.me).json(); assert g["state"] == "way" and not g["canCancel"]
    assert x.c.post(f"/shop/parcels/{p['id']}/cancel", headers=x.me).status_code == 409 and x.c.get(f"/shop/parcels/{p['id']}", headers=x.other).status_code == 404
    code = x.c.get(f"/shop-jobs/of/{p['id']}", headers=x.me).json()["code"]; go(x.c, x.d, j, "at_door"); go(x.c, x.d, j, "delivered", code=code)
    g = x.c.get(f"/shop/parcels/{p['id']}", headers=x.me).json(); assert g["state"] == "got" and g["canAgain"]
    with SessionLocal() as db:
        k = (PC.NS, f"{x.uid}:{p['id']}"); assert db.scalar(select(ShopJob.cash_taken)) == 4000 and db.scalar(select(JL.amount).join(JE, JE.id == JL.entry_id).where(JE.ref == p["id"], JL.account == "receivable")) == 4000 and "Meena" not in str(db.get(M.KV, k).value); r = db.get(M.KV, k); r.value = {**r.value, "overAt": 1}; db.commit(); assert PC.sweep(db) == 1 and db.get(M.KV, k, populate_existing=True).value["body"] is None
    assert x.c.get("/shop/parcels", headers=x.me).json()["items"][0]["to"] is None

def test_to_a_counter_then_the_slip(x):
    price(); online(x); far = {**FAR, "pin": x.far}; book(x, 422, way="post", to=far, pickUp=True); p = book(x, way="post", to=far, pickUp=True, counter="Head Post Office", counterPin=x.here)
    j = x.c.post("/me/driver/jobs", headers=x.d, json={}).json()["free"][0]["id"]; x.c.post(f"/shop-jobs/{j}/take", headers=x.d); s = f"/shop/parcels/{p['id']}/sent"; assert x.c.post(s, headers=x.me, json={"number": "EA123456785IN"}).status_code == 409
    go(x.c, x.d, j, "picked", cashPaise=4000); go(x.c, x.d, j, "at_door"); go(x.c, x.d, j, "delivered", 422)      # no code at a counter: a photo of the hand-over
    from tests.test_shop_proof import photo
    with SessionLocal() as db: did = db.get(ShopJob, j).driver_id
    assert x.c.post(f"/shop-jobs/{j}/photo", headers=x.d, json={"photo": photo(did)}).status_code == 200; go(x.c, x.d, j, "delivered")
    assert x.c.post(s, headers=x.me, json={"number": "12345"}).status_code == 422; g = x.c.post(s, headers=x.me, json={"number": "ea 123456785 in"}).json(); assert g["state"] == "sent" and g["page"].endswith("EA123456785IN") and g["canGot"]
    assert x.c.post(f"/shop/parcels/{p['id']}/got", headers=x.me).json()["state"] == "got"

def test_it_came_back_and_cancel(x):
    price(); online(x); p = book(x); c = f"/shop/parcels/{p['id']}/cancel"; assert x.c.post(c, headers=x.me).json()["state"] == "cancelled" == x.c.post(c, headers=x.me).json()["state"]
    p = book(x, key="abcdef999999"); j = x.c.post("/me/driver/jobs", headers=x.d, json={}).json()["free"][0]["id"]; x.c.post(f"/shop-jobs/{j}/take", headers=x.d); go(x.c, x.d, j, "picked", cashPaise=4000)
    with SessionLocal() as db: D.cancel_job(db, p["id"]); db.commit()
    go(x.c, x.d, j, "came_back"); g = x.c.get(f"/shop/parcels/{p['id']}", headers=x.me).json(); assert g["state"] == "back" and [s["to"] for s in g["steps"]] == ["booked", "way", "back"]

def test_the_desk_shows_no_door(x, admin):
    price(); online(x); p = book(x); r = x.c.get("/admin/shop/desks/parcels", headers=admin); assert r.status_code == 200, r.text; row = r.json()["rows"][0]
    o = x.c.get(f"/admin/shop/desks/parcels/{row['id']}", headers=admin).json(); assert "Meena" not in str((r.json(), o)) and "Lake" not in str(o) and o["actions"][0]["key"] == "cancel"
    assert x.c.post(f"/admin/shop/desks/parcels/{row['id']}", headers=admin, json={"action": "cancel", "reason": "The sender asked us by phone"}).status_code == 200 and x.c.get(f"/shop/parcels/{p['id']}", headers=x.me).json()["state"] == "cancelled"
