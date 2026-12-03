"""EM-16-011 promotional short links: off by default, no open redirect, re-checked per click, no IP stored, audited."""
from types import SimpleNamespace as NS
from app.db import SessionLocal
from app.promo_links import PromoLinkClick, allowed


def brand(c, admin, website="https://sweets.example.in", links=None):
    r = c.post("/admin/brands", json={"name": "Sweets Co", "ownership": "partner", "website": website, "links": links or {}}, headers=admin)
    assert r.status_code == 200, r.text; return r.json()["id"]


def test_switch_off_by_default_then_redirect_with_utm(client, admin):
    bid = brand(client, admin)
    lk = client.post("/admin/promo-links", json={"brandId": bid, "url": "https://shop.sweets.example.in/diwali?x=1", "utm": {"utm_campaign": "diwali", "bad": "no"}}, headers=admin).json()
    assert client.get(lk["path"], follow_redirects=False).status_code == 404          # switch off by default
    assert client.put("/admin/promo-links/settings", json={"enabled": True, "reason": "launch"}, headers=admin).json()["enabled"] is True
    r = client.get(lk["path"], follow_redirects=False, headers={"user-agent": "Mozilla/5.0 (iPhone)", "referer": "https://glow.example/p/1"})
    assert r.status_code == 302 and r.headers["location"] == "https://shop.sweets.example.in/diwali?x=1&utm_campaign=diwali"
    client.get(lk["path"], follow_redirects=False, headers={"user-agent": "Mozilla/5.0 (iPhone)"})
    client.get(lk["path"], follow_redirects=False, headers={"user-agent": "Googlebot"})   # bots not counted
    row = next(x for x in client.get("/admin/promo-links", headers=admin).json()["links"] if x["id"] == lk["id"])
    assert row["clicks"] == 2 and row["uniqueVisitorDays"] == 1
    with SessionLocal() as db:
        c = db.query(PromoLinkClick).filter(PromoLinkClick.link_id == lk["id"]).first()
        assert c.device == "ios" and len(c.visitor) == 24 and "testclient" not in c.visitor   # hashed, no raw IP column at all
    client.post(f"/admin/promo-links/{lk['id']}/deactivate", headers=admin)
    assert client.get(lk["path"], follow_redirects=False).status_code == 404


def test_no_open_redirect(client, admin):
    bid = brand(client, admin, links={"shop": "https://store.partner.example/", "instagram": "https://instagram.com/sweetsco"})
    for bad in ("http://sweets.example.in/x", "https://evil.example/x", "https://sweets.example.in.evil.example/", "https://user@sweets.example.in/", "javascript:alert(1)"):
        assert client.post("/admin/promo-links", json={"brandId": bid, "url": bad}, headers=admin).status_code == 400, bad
    # listed links are exact-URL only: a shared platform host is not a free pass
    assert client.post("/admin/promo-links", json={"brandId": bid, "url": "https://instagram.com/someoneelse"}, headers=admin).status_code == 400
    assert client.post("/admin/promo-links", json={"brandId": bid, "url": "https://store.partner.example/a"}, headers=admin).status_code == 400
    assert client.post("/admin/promo-links", json={"brandId": bid, "url": "https://instagram.com/sweetsco/"}, headers=admin).status_code == 200
    assert client.post("/admin/promo-links", json={"brandId": bid, "url": "https://shop.sweets.example.in/p"}, headers=admin).status_code == 200
    # a shared platform as the brand's website: exact profile URL only
    b3 = brand(client, admin, website="https://instagram.com/sweetsco")
    assert client.post("/admin/promo-links", json={"brandId": b3, "url": "https://instagram.com/someoneelse"}, headers=admin).status_code == 400
    assert client.post("/admin/promo-links", json={"brandId": b3, "url": "https://www.instagram.com/sweetsco/x"}, headers=admin).status_code == 400
    assert client.post("/admin/promo-links", json={"brandId": b3, "url": "https://instagram.com/sweetsco"}, headers=admin).status_code == 200
    # shorteners never, even as the brand's own website
    b2 = brand(client, admin, website="https://bit.ly")
    assert client.post("/admin/promo-links", json={"brandId": b2, "url": "https://bit.ly/abc"}, headers=admin).status_code == 400
    # brand changes its website → old link stops instead of redirecting elsewhere
    lk = client.post("/admin/promo-links", json={"brandId": bid, "url": "https://sweets.example.in/a"}, headers=admin).json()
    client.put("/admin/promo-links/settings", json={"enabled": True, "reason": "test"}, headers=admin)
    client.put(f"/admin/brands/{bid}", json={"name": "Sweets Co", "ownership": "partner", "website": "https://new.example", "links": {}}, headers=admin)
    assert client.get(lk["path"], follow_redirects=False).status_code == 404


def test_admin_only(client, riya):
    assert client.get("/admin/promo-links", headers=riya).status_code == 403
    assert client.post("/admin/promo-links", json={"brandId": "x", "url": "https://a.b"}, headers=riya).status_code == 403


def test_the_destination_is_exactly_the_brands():
    b = NS(website="https://www.kaapi.example", links={"insta": "https://instagram.com/kaapi"})
    for u in ("https://kaapi.example/offer?x=1", "https://shop.kaapi.example/a", "https://instagram.com/kaapi/"): assert allowed(b, u), u
    for u in ("https://instagram.com/other", "https://notkaapi.example", "https://kaapi.example@evil.example", "https://evil.example\\@kaapi.example", "https://kaapi.example:8443/", "https://bit.ly/x"): assert not allowed(b, u), u
    b.website = "https://www.amazon.in/stores/kaapi"; assert allowed(b, b.website) and not allowed(b, "https://www.amazon.in/stores/other")      # a page on a site of many
