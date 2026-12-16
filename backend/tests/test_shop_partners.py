"""Other brands in the shop: a link and a promotion only (shopBrands, OFF)."""
from urllib.parse import urlsplit
import pytest
from app import link_preview as LP, models as M, shop_partners as N
from app.brands import Brand
from app.db import SessionLocal
from tests.test_app_family import second_staff
from tests.test_shop_links import on

PLAY = "https://play.google.com/store/apps/details?id=com.paperleaf.app"
WHY = {"reason": "agreed with them"}
CARD = {"kind": "books", "what": "Notebooks and pens", "about": "Paper from old cotton.", "android": PLAY, "web": "https://paperleaf.example/shop?utm_source=x", **WHY}

@pytest.fixture
def brand(client, admin):
    def make(name="Paperleaf", own="partner"):
        r = client.post("/admin/brands", headers=admin, json={"name": name, "ownership": own}); assert r.status_code == 200, r.text; return r.json()["id"]
    return make

def version(client, h, bid): return next(i["version"] for i in client.get("/admin/shop-brands", headers=h).json()["items"] if i["id"] == bid)

@pytest.fixture(autouse=True)
def quiet(monkeypatch): monkeypatch.setattr(N, "_last", 0.0); N._n.clear()

def test_a_brand_from_card_to_tap(client, admin, riya, brand, monkeypatch):
    bid = brand(); assert client.get("/shop/brands", headers=riya).status_code == 404      # OFF
    on(monkeypatch, "shop", "shopBrands"); mk = second_staff(client)
    r = client.put(f"/admin/shop-brands/{bid}", headers=admin, json=CARD); assert r.status_code == 200 and r.json()["state"] == "waiting", r.text
    assert client.get("/shop/brands", headers=riya).json()["items"] == []
    old = version(client, mk, bid); assert client.put(f"/admin/shop-brands/{bid}", headers=admin, json={**CARD, "start": None}).status_code == 200      # changed while the second person has the page open
    assert [client.post(f"/admin/shop-brands/{bid}/approve", headers=mk, json=x).status_code for x in ({**WHY, "version": old}, WHY)] == [409, 409]
    assert client.post(f"/admin/shop-brands/{bid}/approve", headers=admin, json=WHY).status_code == 403 and client.post(f"/admin/shop-brands/{bid}/approve", headers=mk, json={**WHY, "version": version(client, mk, bid)}).json()["state"] == "on"
    d = client.get("/shop/brands", headers=riya).json(); assert d["kinds"] == [{"id": "books", "name": "Books and learning"}] and d["items"] == [{"id": bid, "name": "Paperleaf", "what": "Notebooks and pens", "picture": None, "label": "partner", "host": "paperleaf.example"}] and d["next"] is None
    assert client.get(f"/shop/brands/{bid}", headers=riya).json()["about"] == "Paper from old cotton."
    assert client.post(f"/shop/brands/{bid}/tap?platform=android", headers=riya).json() == {"url": PLAY} and client.post(f"/shop/brands/{bid}/tap?platform=ios", headers=riya).json() == {"url": "https://paperleaf.example/shop"}
    row = client.get("/admin/shop-brands", headers=admin).json()["items"][0]; assert (row["seen"], row["taps"]) == (2, 2)
    me = client.put("/shop/brands/me", headers=riya, json={"hide": bid}).json(); assert me == {"show": True, "pick": False, "hidden": [{"id": bid, "name": "Paperleaf"}]} and client.get("/shop/brands", headers=riya).json()["items"] == []
    client.put("/shop/brands/me", headers=riya, json={"unhide": bid}); assert client.get("/shop/brands", headers=riya).json()["items"]
    client.post(f"/admin/shop-brands/{bid}/stop", headers=mk, json=WHY); assert client.get(f"/shop/brands/{bid}", headers=riya).status_code == 404

def test_what_is_refused(client, admin, riya, brand, monkeypatch):
    on(monkeypatch, "shop", "shopBrands"); put = lambda i, **x: client.put(f"/admin/shop-brands/{i}", headers=admin, json={**CARD, **x}).status_code      # noqa: E731
    assert put(brand("Our own", "own")) == 400; bid = brand()
    assert put(bid, android="https://paperleaf.example/app.apk") == 400 and put(bid, web="http://10.0.0.1/") == 400 and put(bid, android="", web="") == 400 and put(bid, kind="weapons") == 400 and put(bid, states=["ZZ"]) == 400
    assert client.put(f"/admin/shop-brands/{bid}", headers=riya, json=CARD).status_code == 403 and client.get("/admin/shop-brands", headers=riya).status_code == 403

def test_a_page_that_is_gone_takes_the_card_away_and_silence_does_not(client, admin, riya, brand, monkeypatch):
    on(monkeypatch, "shop", "shopBrands"); mk = second_staff(client); bid = brand(); client.put(f"/admin/shop-brands/{bid}", headers=admin, json={**CARD, "android": ""}); client.post(f"/admin/shop-brands/{bid}/approve", headers=mk, json={**WHY, "version": version(client, mk, bid)})
    say = {}
    def fetch(db, url, pool=None, **k):
        if say.get("e"): raise say["e"]
        return {"url": url}
    monkeypatch.setattr(LP, "fetch", fetch); see = lambda: len(client.get("/shop/brands", headers=riya).json()["items"])      # noqa: E731
    from fastapi import HTTPException
    for e, n in ((HTTPException(422, "slow"), 1), (LP.Gone(422, "gone"), 0), (None, 1)):
        say["e"] = e
        with SessionLocal() as db:
            r = db.get(M.KV, (N.NS, bid)); r.value = {**r.value, "lookedAt": 0}; db.commit(); assert N.sweep(db) == 1 and N.sweep(db) == 0
        assert see() == n

def test_a_partner_with_a_website_needs_no_card(client, admin, riya, monkeypatch):
    on(monkeypatch, "shop", "shopBrands"); bid = client.post("/admin/brands", headers=admin, json={"name": "Mossy", "ownership": "partner", "website": "https://mossy.example/"}).json()["id"]
    it = next(i for i in client.get("/shop/brands", headers=riya).json()["items"] if i["id"] == bid); assert it["host"] == "mossy.example" and it["label"] == "partner"
    to = urlsplit(client.post(f"/shop/brands/{bid}/tap", headers=riya).json()["url"]); assert (to.scheme, to.hostname) == ("https", "mossy.example")
    client.get("/admin/shop-brands", headers=admin)
    with SessionLocal() as db: assert N.counts(db, [bid]) == {bid: {"seen": 1, "taps": 1}}
    assert client.post(f"/admin/shop-brands/{bid}/stop", headers=admin, json=WHY).json()["state"] == "stopped" and client.get(f"/shop/brands/{bid}", headers=riya).status_code == 404
