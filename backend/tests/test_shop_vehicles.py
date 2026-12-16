"""Rental shops' own vehicles: off = gone, nothing shows before staff accept it, a changed vehicle is checked again, a closed shop disappears,
the licence number never reaches the public, and no one edits another shop's list."""
import pytest
from app import models_ads as A
from app.db import SessionLocal
from tests.conftest import login
from tests.test_business_more import shop
from tests.test_hiring import verified_employer, _ads_manager  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")

V = {"name": "Honda Activa 6G", "wheels": 2, "fuel": "petrol", "seats": 2, "dayPaise": 50000, "depositPaise": 200000, "helmets": True, "licence": "TN/RENT/2026/014", "area": "Anna Nagar, Chennai", "lat": 13.085, "lng": 80.21}
NEAR = "/travel/rentals?lat=13.08&lng=80.2"

def add(client, riya, **f):
    r = client.post("/org/vehicles", headers=riya, json={**V, **f}); assert r.status_code == 200, r.text
    return r.json()
def seen(client, u1, more=""): return [x["id"] for x in client.get(NEAR + more, headers=u1).json()["items"]]
def decide(client, admin, vid, ok=True, reason=""): return client.put(f"/admin/shop-vehicles/{vid}", headers=admin, json={"ok": ok, "reason": reason})

def test_off_is_gone(client, admin, riya):
    _, u1 = shop(client, admin, riya)
    assert client.get("/org/vehicles", headers=riya).status_code == 404 and client.post("/org/vehicles", headers=riya, json=V).status_code == 404
    assert client.get(NEAR, headers=u1).status_code == 404

def test_shown_only_after_staff_accept(client, admin, riya):
    oid, u1 = shop(client, admin, riya, shopVehicles=True); v = add(client, riya)
    assert v["state"] == "new" and seen(client, u1) == []
    d = client.get("/admin/shop-vehicles", headers=admin).json(); assert d["waiting"] == 1 and d["items"][0]["licence"] == V["licence"]
    assert client.get("/admin/shop-vehicles", headers=u1).status_code in (401, 403)
    assert decide(client, admin, v["id"], False).status_code == 422      # a refusal says why
    assert decide(client, admin, v["id"], False, "Licence number not found").json()["state"] == "refused" and seen(client, u1) == []
    assert decide(client, admin, v["id"]).status_code == 200 and decide(client, admin, v["id"]).status_code == 404
    r = client.get(NEAR, headers=u1).json()["items"][0]
    assert r["id"] == v["id"] and r["dayPaise"] == 50000 and r["shop"]["id"] == oid and "licence" not in r and V["licence"] not in str(r)

def test_a_price_change_stays_a_new_vehicle_is_checked_again(client, admin, riya):
    _, u1 = shop(client, admin, riya, shopVehicles=True); v = add(client, riya); decide(client, admin, v["id"]); path = f"/org/vehicles/{v['id']}"
    assert client.patch(path, headers=riya, json={"dayPaise": 60000}).json()["state"] == "ok" and seen(client, u1) == [v["id"]]
    assert client.patch(path, headers=riya, json={"paused": True}).json()["state"] == "ok" and seen(client, u1) == []
    client.patch(path, headers=riya, json={"paused": False}); assert seen(client, u1) == [v["id"]]
    assert client.patch(path, headers=riya, json={"name": "Royal Enfield Classic"}).json()["state"] == "new" and seen(client, u1) == []
    gone = client.delete(path, headers=riya); assert gone.status_code == 200 and client.get("/org/vehicles", headers=riya).json()["items"] == []

def test_filters_and_distance(client, admin, riya):
    _, u1 = shop(client, admin, riya, shopVehicles=True)
    bike, car = add(client, riya), add(client, riya, name="Nexon EV", wheels=4, fuel="electric", seats=5, dayPaise=250000, lat=13.2, lng=80.3)
    for v in (bike, car): decide(client, admin, v["id"])
    assert seen(client, u1) == [bike["id"], car["id"]] and seen(client, u1, "&km=5") == [bike["id"]]
    assert seen(client, u1, "&wheels=4") == [car["id"]] and seen(client, u1, "&fuel=electric") == [car["id"]] and seen(client, u1, "&maxRent=100000") == [bike["id"]]
    assert client.get(NEAR + "&wheels=5", headers=u1).status_code == 422

def test_a_shop_that_is_not_checked_any_more_disappears(client, admin, riya):
    oid, u1 = shop(client, admin, riya, shopVehicles=True); v = add(client, riya); decide(client, admin, v["id"]); assert seen(client, u1) == [v["id"]]
    with SessionLocal() as db: adv = db.get(A.Advertiser, oid); was = adv.status; adv.status = "suspended"; db.commit()
    assert seen(client, u1) == [] and client.get("/org/vehicles", headers=riya).status_code in (403, 404)
    with SessionLocal() as db: db.get(A.Advertiser, oid).status = was; db.commit()
    assert seen(client, u1) == [v["id"]]

def test_not_the_shop_not_its_list(client, admin, riya):
    _, u1 = shop(client, admin, riya, shopVehicles=True); v = add(client, riya)
    assert client.patch(f"/org/vehicles/{v['id']}", headers=u1, json={"dayPaise": 100}).status_code in (403, 404)
    theirs = client.delete(f"/org/vehicles/{v['id']}", headers=u1); assert theirs.status_code in (403, 404)
    for bad in ({"wheels": 6}, {"dayPaise": 0}, {"lat": 80}, {"licence": "    1"}, {"picture": "https://evil.example/x.png"}):
        assert client.post("/org/vehicles", headers=riya, json={**V, **bad}).status_code in (400, 422), bad

def test_staff_say_yes_only_to_what_they_looked_at(client, admin, riya):
    _, u1 = shop(client, admin, riya, shopVehicles=True); v = add(client, riya); looked = client.get("/admin/shop-vehicles", headers=admin).json()["items"][0]["at"]
    assert client.patch(f"/org/vehicles/{v['id']}", headers=riya, json={"name": "Another bike"}).status_code == 200
    say = lambda at: client.put(f"/admin/shop-vehicles/{v['id']}", headers=admin, json={"ok": True, "seen": at}).status_code      # noqa: E731
    assert say(looked) == 409 and seen(client, u1) == []; assert say(client.get("/admin/shop-vehicles", headers=admin).json()["items"][0]["at"]) == 200 and seen(client, u1) == [v["id"]]
