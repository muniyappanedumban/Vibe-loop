"""Paid content media: raw /media URLs refused for non-owners; signed links work; members-only post media signed."""
from app.db import SessionLocal
from app import models as M
from app import routes_media as RM
from tests.conftest import login
from tests.test_earn import on, adult, pay, approve, fake_provider  # noqa: F401
from tests.test_hardening import PNG


def test_members_post_media_is_signed_only(client, admin, riya, monkeypatch):
    RM._PAID_READY = False
    from tests.test_r105_members_posts import _admin; _admin(monkeypatch)   # R114 port: members posts are R105, OFF by default
    on(client, admin); adult("usr_riya"); approve(client, admin, riya, "usr_riya", "memberships")
    t = client.post("/me/earn/tiers", json={"name": "Club", "price": 9900}, headers=riya).json()
    url = client.post("/media", headers=riya, files={"file": ("a.png", PNG, "image/png")}).json()["url"]
    p = client.post("/posts", headers=riya, json={"kind": "photo", "text": "For members", "mediaUrl": url, "audience": "members"}).json()
    assert p["audience"] == "members" and "sig=" not in p["mediaUrl"]   # R114 port: R105 hands each viewer a signed link in "view"
    fan = login(client, "u4@demo.vibeloop.app")
    o = client.post("/earn/memberships/join", json={"tierId": t["id"]}, headers=fan).json(); pay(o["orderId"])
    seen = client.get(f"/posts/{p['id']}", headers=fan).json()
    assert client.get(seen["view"][url]).status_code == 200            # the member's signed link opens
    assert client.get(url).status_code == 404                          # the raw URL doesn't
    assert client.get(url, headers=login(client, "u5@demo.vibeloop.app")).status_code == 404   # nor for a signed-in non-member (R105: a member is re-asked per viewer)
    assert client.get(url, headers=riya).status_code == 200            # the owner always
    client.patch(f"/posts/{p['id']}", headers=riya, json={"audience": "public"})
    assert client.get(url).status_code == 200                          # made public again → normal file


def test_backfill_marks_existing_paid_products(client):
    with SessionLocal() as db:
        mid = M.nid("f").replace("_", ""); db.add(M.MediaFile(id=mid, owner_id="u4", mime="image/png", size=10, kind="image"))
        db.add(M.Product(id="prd_old_paid", creator_id="u4", title="Old", price=9900, media_url=f"/media/{mid}.png"))
        k = db.get(M.KV, ("paidMedia", "_backfilled"))
        if k: db.delete(k)
        db.commit()
        RM._PAID_READY = False
        assert RM.is_paid(db, mid)


def test_a_free_file_made_paid_closes(client, admin, riya):
    """R114 port: a Kiosk file that was public while free stops opening from its raw URL once the item has a price."""
    RM._PAID_READY = False
    client.put("/admin/money/settings", headers=admin, json={"money": True, "store": True})
    url = client.post("/media", headers=riya, files={"file": ("a.png", PNG, "image/png")}).json()["url"]
    pid = client.post("/store/products", json={"title": "Free LUT", "price": 0, "mediaUrl": url}, headers=riya).json()["id"]
    assert client.get(url).status_code == 200                          # free: a normal public file
    assert client.patch(f"/store/products/{pid}", json={"price": 9900, "rightsDeclared": True}, headers=riya).status_code == 200
    assert client.get(url).status_code == 404                          # sold now: the raw URL no longer opens
    assert client.get(url, headers=login(client, "u4@demo.vibeloop.app")).status_code == 404
    assert client.get(url, headers=riya).status_code == 200            # the owner always
    client.patch(f"/store/products/{pid}", json={"price": 0}, headers=riya)
    assert client.get(url).status_code == 200                          # free again
