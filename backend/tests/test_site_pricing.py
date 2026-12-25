"""The price page of the website: only while plans are on in admin, with the plans on sale; the blog is there once a post is."""
from app import models as M, money_pauses
from app.db import SessionLocal
from conftest import plans_on


def test_price_page_follows_the_switch(client, admin, monkeypatch):
    assert client.get("/_site/pricing").status_code == 404
    plans_on(client, admin); assert client.put("/admin/money/settings", headers=admin, json={"money": True, "subscriptions": True}).status_code == 200
    monkeypatch.setattr(money_pauses, "shown", lambda db, u, k: True)
    r = client.get("/_site/pricing"); assert r.status_code == 200 and "Plans and prices" in r.text and "₹99" in r.text


def test_blog_opens_with_its_first_post(client):
    with SessionLocal() as db:
        for p in db.query(M.Page).filter(M.Page.kind.in_(("blog", "news"))): p.published = False
        db.commit()
    assert client.get("/_site/blog").status_code == 404
    with SessionLocal() as db: db.add(M.Page(slug="first-post", kind="blog", title="First post", summary="Hello", body="Hello", published=True)); db.commit()
    assert "First post" in client.get("/_site/blog").text
