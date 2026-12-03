"""Short links to a brand's own page: never anywhere else, and only a number of clicks is kept. Off by default."""
import pytest
from app import config_resolver as R, promo_links as P
from app.brands import Brand
from app.cache import cache
from app.db import SessionLocal

@pytest.fixture
def on(client, monkeypatch):
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(R.BASE["features"], "promoLinks", True); monkeypatch.setattr(P, "later", lambda: None); P._clicks.clear(); P._waiting = False; cache.clear(); yield; cache.clear()

@pytest.fixture
def brand(client):
    with SessionLocal() as db:
        b = db.query(Brand).filter_by(slug="kaapi-x").first() or Brand(name="Kaapi", slug="kaapi-x", ownership="own")
        b.website, b.links, b.status = "https://www.kaapi.example", {"insta": "https://instagram.com/kaapi"}, "active"; db.add(b); db.commit(); return b.id

def make(client, h, brand, url="https://kaapi.example/offer?x=1", **k): return client.post("/admin/promo-links", headers=h, json={"brand": brand, "url": url, **k})
def click(client, code, **h): return client.get(f"/l/{code}", follow_redirects=False, headers=h)

def test_off_by_default(client, admin, brand): assert click(client, make(client, admin, brand).json()["code"]).status_code == 404

def test_a_click_is_only_a_number(client, riya, admin, brand, on):
    assert make(client, riya, brand).status_code == 403; c = make(client, admin, brand, "https://kaapi.example/offer?size=s&size=m&utm_source=old", utm={"utm_source": "poster", "evil": "1"}).json()["code"]
    r = click(client, c); assert r.status_code == 302 and r.headers["location"] == "https://kaapi.example/offer?size=s&size=m&utm_source=poster"
    click(client, c); click(client, c, **{"User-Agent": "Googlebot"}); P.flush(); P.flush(); x = next(i for i in client.get("/admin/promo-links", headers=admin).json()["items"] if i["code"] == c); assert x["clicks"] == 2 and len(x["days"]) == 1

@pytest.mark.parametrize("url,ok", [("https://shop.kaapi.example/a", True), ("https://instagram.com/kaapi/", True), ("https://instagram.com/other", False), ("http://kaapi.example", False), ("https://evil.example", False),
    ("https://kaapi.example.evil.example", False), ("https://notkaapi.example", False), ("https://kaapi.example@evil.example", False), ("https://evil.example\\@kaapi.example", False), ("https://bit.ly/x", False), ("javascript:alert(1)", False)])
def test_only_the_brands_own_pages(client, admin, brand, on, url, ok): assert make(client, admin, brand, url).status_code == (200 if ok else 400)

def test_a_brand_that_moves_or_goes_stops_its_links(client, admin, brand, on):
    c = make(client, admin, brand).json()["code"]
    def change(**k):
        with SessionLocal() as db: b = db.get(Brand, brand); [setattr(b, x, y) for x, y in k.items()]; db.commit()
    change(website="https://new.example"); assert click(client, c).status_code == 404
    change(website="https://kaapi.example", status="archived"); assert click(client, c).status_code == 404
    change(status="active"); assert click(client, c).status_code == 302 and client.put(f"/admin/promo-links/{c}", headers=admin, json={"active": False}).status_code == 200 and click(client, c).status_code == 404

def test_a_platform_as_website_is_that_page_only():
    b = Brand(name="x", website="https://www.instagram.com/kaapi", links={}); assert P.allowed(b, "https://www.instagram.com/kaapi") and not P.allowed(b, "https://www.instagram.com/other")
    b.website = "https://www.amazon.in/stores/kaapi"; assert P.allowed(b, "https://www.amazon.in/stores/kaapi") and not P.allowed(b, "https://www.amazon.in/stores/other")

def test_clicks_that_cant_be_saved_are_kept(client, on, monkeypatch):
    P.count("x"); P.count("x"); monkeypatch.setattr("app.db.SessionLocal", lambda: 1 / 0); P.flush(); assert sum(P._clicks.values()) == 2; P._clicks.clear()
