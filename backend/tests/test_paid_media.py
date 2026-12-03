"""Paid content media: raw /media URLs refused for non-owners; signed links work; members-only post media signed."""
import pytest
from app.db import SessionLocal
from app import models as M
from app import routes_media as RM
from tests.conftest import login
from tests.test_earn import on, adult, pay, approve, fake_provider  # noqa: F401
from tests.test_hardening import PNG


@pytest.fixture(autouse=True)
def members_posts_on(monkeypatch):      # the admin's own switch for members-only posts (off by default)
    from app import config
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("membersPosts", "glow.membersPosts", "earn"): monkeypatch.setitem(BASE["features"], k, True)


def test_members_post_media_is_signed_only(client, admin, riya):
    RM._PAID_READY = False
    on(client, admin); adult("usr_riya"); approve(client, admin, riya, "usr_riya", "memberships")
    t = client.post("/me/earn/tiers", json={"name": "Club", "price": 9900}, headers=riya).json()
    url = client.post("/media", headers=riya, files={"file": ("a.png", PNG, "image/png")}).json()["url"]
    p = client.post("/posts", headers=riya, json={"kind": "photo", "text": "For members", "mediaUrl": url, "audience": "members"}).json()
    assert "sig=" in p["mediaUrl"]
    fan = login(client, "u4@demo.vibeloop.app")
    o = client.post("/earn/memberships/join", json={"tierId": t["id"]}, headers=fan).json(); pay(o["orderId"])
    seen = client.get(f"/posts/{p['id']}", headers=fan).json()
    assert client.get(seen["mediaUrl"]).status_code == 200            # the member's signed link opens
    assert client.get(url).status_code == 404                          # the raw URL doesn't
    assert client.get(url, headers=fan).status_code == 404             # not even for a member without the signature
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
