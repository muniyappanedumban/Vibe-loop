"""Entrance, parking, pickup point and the way kept with a booking: OFF as before, only the store's own near points, and a way the store never sees."""
import pytest
from app import models as M, models_shop as S, shop_arrive as V, shop_base as B
from app.db import SessionLocal
from tests.test_shop_tables import ID, book, flags, shop, step, times, u  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")
AT = {"lat": 12.1211, "lng": 78.1582}; GATE = {"lat": 12.1213, "lng": 78.1584, "note": " Blue gate "}


@pytest.fixture
def placed(client, riya, shop, monkeypatch):  # noqa: F811
    flags(monkeypatch, V.SPOTS, V.WAY)
    with SessionLocal() as db: s = db.get(S.ShopStore, ID); s.lat, s.lng = AT["lat"], AT["lng"]; db.commit()
    return shop

def put(client, h, **k): return client.put(f"/shop/stores/{ID}/arrive", headers=h, json=k)
def way(client, h, bid, **k): return client.put(f"/shop/bookings/{bid}/way", headers=h, json={"by": "two", "min": 25, "km": 8.44, **k})
def a_booking(client, sid, n=1, i=0): h = u(client, n); return h, book(client, h, sid, times(client, h, sid, "&people=2")["items"][i]["at"], people=2).json()


def test_off_is_off(client, riya, placed, monkeypatch):
    assert (V.SPOTS, V.WAY) == ("arriveSpots", "bookingWay")
    assert put(client, riya, entrance=GATE).status_code == 200; h, b = a_booking(client, placed); assert way(client, h, b["id"]).status_code == 200
    flags(monkeypatch, V.SPOTS, V.WAY, on=False)
    j = client.get(f"/shop/bookings/{b['id']}", headers=h).json(); assert not {"spots", "goal", "way"} & set(j)
    assert client.get(f"/shop/stores/{ID}/arrive", headers=riya).status_code == 404 and put(client, riya).status_code == 404 and way(client, h, b["id"]).status_code == 404
    r = client.delete(f"/shop/bookings/{b['id']}/way", headers=h); assert r.status_code == 200      # taking it back always works
    with SessionLocal() as db: assert "way" not in db.get(S.ShopBooking, b["id"]).data


def test_the_store_points_at_its_places(client, riya, placed):
    p = put(client, riya, entrance=GATE, parking={**AT, "note": ""}).json(); assert p["spots"]["entrance"]["note"] == "Blue gate" and set(p["spots"]) == {"entrance", "parking"}
    assert put(client, riya, pickup={"lat": 13.08, "lng": 80.27}).status_code == 400      # another town
    h, b = a_booking(client, placed); assert set(b["spots"]) == {"entrance", "parking"} and b["goal"] == {"lat": GATE["lat"], "lng": GATE["lng"]}
    assert put(client, h, entrance=GATE).status_code == 404 and client.get(f"/shop/stores/{ID}/arrive", headers=h).status_code == 404      # a customer
    assert put(client, riya).json()["spots"] == {} and client.get(f"/shop/bookings/{b['id']}", headers=h).json()["goal"] == AT
    with SessionLocal() as db: s = db.get(S.ShopStore, ID); assert s.settings["booking"]["on"] is True; s.lat = s.lng = None; db.commit()
    assert put(client, riya, entrance=GATE).status_code == 400 and "goal" not in client.get(f"/shop/bookings/{b['id']}", headers=h).json()


def test_the_way_is_only_for_the_customer(client, riya, placed):
    h, b = a_booking(client, placed); r = way(client, h, b["id"]).json(); assert r["way"] == {"by": "two", "min": 25, "km": 8.4, "leaveAt": b["at"] - 25 * B.MIN}
    seen = client.get(f"/shop/bookings/{b['id']}", headers=riya).json(); assert seen["side"] == "store" and not {"way", "goal", "spots"} & set(seen)
    assert way(client, riya, b["id"]).status_code == 404 and way(client, u(client, 2), b["id"]).status_code == 404
    r = client.delete(f"/shop/bookings/{b['id']}/way", headers=riya); assert r.status_code == 404
    assert way(client, h, b["id"], by="rocket").status_code == 422 and way(client, h, b["id"], min=0).status_code == 422
    later = b["at"] + 60 * B.MIN; m = step(client, h, b["id"], "change", at=later).json(); assert m["way"]["leaveAt"] == later - 25 * B.MIN
    c = step(client, h, b["id"], "cancel").json(); assert c["state"] == "cancelled" and "way" not in c and way(client, h, b["id"]).status_code == 409


def test_a_visit_that_began_keeps_no_new_way(client, placed):
    h, b = a_booking(client, placed)
    with SessionLocal() as db: db.get(S.ShopBooking, b["id"]).from_at = M.now_ms() - 1000; db.commit()
    assert way(client, h, b["id"]).status_code == 409
