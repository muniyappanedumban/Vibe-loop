"""Home, Work and others: one person's own list, encrypted, OFF; the Shop's addresses are offered beside it and never copied."""
import pytest
from app import location_gate as G, models as M, my_places as P
from app.config_resolver import BASE
from app.db import SessionLocal
AT = {"lat": 13.082712, "lng": 80.2707}

@pytest.fixture(autouse=True)
def _clean():
    yield
    with SessionLocal() as db:
        for r in (db.get(M.KV, (P.NS, "usr_riya")),):
            if r: db.delete(r)
        db.commit()

def on(mp, *keys, gate=True):
    from app.cache import cache
    for k in keys: mp.setitem(BASE["features"], k, True)
    mp.setattr(G, "allowed", lambda db, u: gate); mp.setattr("app.adult.is_known_adult", lambda u, *a: True); cache.clear()

def put(client, h, kind, name, **k): return client.put("/me/places", headers=h, json={"kind": kind, "name": name, **AT, **k})

def test_off_and_gate_closed(client, riya, monkeypatch):
    d = client.get("/me/places", headers=riya).json(); assert d["open"] is False and d["items"] == [] and d["map"] is None and put(client, riya, "home", "Home").status_code == 404
    on(monkeypatch, "myPlaces", gate=False); assert put(client, riya, "home", "Home").status_code == 404

def test_one_home_and_only_mine(client, riya, admin, monkeypatch):
    on(monkeypatch, "myPlaces"); assert put(client, riya, "home", "Home").status_code == 200
    d = put(client, riya, "home", "New home", lat=12.0).json()["items"]; assert [(x["kind"], x["name"], x["lat"]) for x in d] == [("home", "New home", 12.0)]
    d = put(client, riya, "other", "Best tea").json()["items"]; assert len(d) == 2 and client.get("/me/places", headers=admin).json()["items"] == []
    with SessionLocal() as db: assert "tea" not in str(db.get(M.KV, (P.NS, "usr_riya")).value)      # encrypted
    assert put(client, riya, "other", "13.0827, 80.2707").status_code == 400 and put(client, riya, "other", "x", lat=200).status_code == 422
    assert client.delete("/me/places/nothing", headers=riya).status_code == 404
    monkeypatch.setitem(BASE["features"], "myPlaces", False); from app.cache import cache; cache.clear()
    for x in d: assert client.delete(f"/me/places/{x['id']}", headers=riya).status_code == 200      # taking away works with the switch OFF
    with SessionLocal() as db: assert db.get(M.KV, (P.NS, "usr_riya")) is None

def test_not_more_than_the_most(client, riya, monkeypatch):
    on(monkeypatch, "myPlaces"); monkeypatch.setattr(P, "MOST", 2)
    assert [put(client, riya, "other", n).status_code for n in ("a", "b", "c", "b")] == [200, 200, 409, 200]

def test_the_shops_addresses_are_offered_not_copied(client, riya, monkeypatch):
    from app import shop_base as B
    from app.models_shop import ShopAddress as A
    on(monkeypatch, "myPlaces", "shop")
    with SessionLocal() as db:
        a = A(user_id="usr_riya", label="Work", body=B.seal({"name": "R", "phone": "+919000000000", "text": "Secret street"}), pin="600001", town="T", district="D", state_code="TN", **AT); db.add(a); db.commit(); aid = a.id
    try:
        r = client.get("/me/places", headers=riya); x = [i for i in r.json()["items"] if i["id"] == aid][0]; assert x["from"] == "shop" and x["kind"] == "work" and "Secret" not in r.text and "9000000000" not in r.text
        assert not [i for i in put(client, riya, "work", "Office").json()["items"] if i["id"] == aid]      # my own Work comes first
    finally:
        with SessionLocal() as db: db.delete(db.get(A, aid)); db.commit()

def test_a_way_in_a_chat(client, riya, admin, monkeypatch):
    from app.routes_chat import open_dm, notice_words
    way = "[[way:13.0827,80.2707,12.9716,77.5946|Home|Work]]"; assert "13." not in notice_words(way)
    with SessionLocal() as db: c = open_dm(db, db.get(M.User, "usr_riya"), db.get(M.User, "usr_admin")); db.commit(); cid = c.id
    send = lambda: client.post(f"/conv/{cid}/messages", headers=riya, json={"text": way}).status_code
    assert send() == 403; on(monkeypatch, "placeWay"); assert send() == 200
