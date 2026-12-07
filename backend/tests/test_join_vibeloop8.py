"""Joining the released version (vibeloop8): what its data and its screens still need from our server."""
from app import models as M, routes_media as RM, media_scope as MS
from app.db import SessionLocal
from app.ads_auction import seal, unseal
from tests.conftest import login
from tests.test_earn import on, adult, pay, approve, fake_provider  # noqa: F401
from tests.test_hardening import PNG


def test_members_only_files_marked_paid_open_for_members_and_never_for_everybody(client, riya):
    """As the released version left them: marked paid, published, and nobody recorded who they are for."""
    with SessionLocal() as db:
        mid, pid = M.nid("f").replace("_", ""), M.nid("p")
        db.add(M.MediaFile(id=mid, owner_id="usr_riya", mime="image/png", size=10, kind="image", public=True)); db.commit()
        db.add(M.Post(id=pid, author_id="usr_riya", kind="photo", text="For members", audience="members", media_url=f"/media/{mid}.png")); db.commit()
        db.execute(M.MediaUse.__table__.delete().where(M.MediaUse.media_id == mid)); db.execute(M.MediaFile.__table__.update().where(M.MediaFile.id == mid).values(scope=None))
        db.merge(M.KV(ns="paidMedia", key=mid, value={"why": f"post {pid}"}))
        if (k := db.get(M.KV, ("paidMedia", "_members"))): db.delete(k)
        db.commit()
    RM._PAID_READY = False
    with SessionLocal() as db:
        assert not RM.is_paid(db, mid); f = db.get(M.MediaFile, mid)
        assert f.scope == MS.AUDIENCE and not MS.is_open(db, f) and not MS.may_view(db, f, "u5")      # no membership: closed
        assert db.get(M.KV, ("paidMedia", "_members"))


def test_the_ad_token_carries_the_place():
    t = seal("c1", "u1", "cpc", 500, 1_000, "flicks"); assert unseal(t, "c1", "u1", 60, 2_000)["pl"] == "flicks"
    assert "pl" not in unseal(seal("c1", "u1", "cpc", 500, 1_000), "c1", "u1", 60, 2_000)


def test_a_paying_member_opens_an_old_members_only_file(client, admin, riya, monkeypatch):
    from tests.test_r105_members_posts import _admin; _admin(monkeypatch)
    on(client, admin); adult("usr_riya"); approve(client, admin, riya, "usr_riya", "memberships")
    t = client.post("/me/earn/tiers", json={"name": "Old club", "price": 9900}, headers=riya).json()
    url = client.post("/media", headers=riya, files={"file": ("a.png", PNG, "image/png")}).json()["url"]; mid = url[7:].split(".")[0]
    p = client.post("/posts", headers=riya, json={"kind": "photo", "text": "For members", "mediaUrl": url, "audience": "members"}).json()
    fan = login(client, "u4@demo.vibeloop.app"); o = client.post("/earn/memberships/join", json={"tierId": t["id"]}, headers=fan).json(); pay(o["orderId"])
    with SessionLocal() as db:      # as the released version left it
        db.execute(M.MediaUse.__table__.delete().where(M.MediaUse.media_id == mid)); db.execute(M.MediaFile.__table__.update().where(M.MediaFile.id == mid).values(scope=None))
        db.merge(M.KV(ns="paidMedia", key=mid, value={"why": f"post {p['id']}"})); k = db.get(M.KV, ("paidMedia", "_members"))
        if k: db.delete(k)
        db.commit()
    RM._PAID_READY = False
    assert client.get(url).status_code == 404                                                        # the first opening runs the step; it is closed to everybody else
    seen = client.get(f"/posts/{p['id']}", headers=fan).json(); assert client.get(seen["view"][url]).status_code == 200
    assert client.get(url, headers=login(client, "u5@demo.vibeloop.app")).status_code == 404


def test_the_fresh_feed_counts_what_it_shows(client, riya):
    from app.fsi_analytics import _day
    def n():
        with SessionLocal() as db: return sum(r.value["n"] for r in db.query(M.KV).filter(M.KV.ns == "feedImpressions", M.KV.key.like(f"{_day(M.now_ms())}:glow:fresh%")))
    client.post("/posts", json={"kind": "thought", "text": "counted"}, headers=riya); was = n()
    r = client.get("/feed/v2?mode=fresh", headers=riya); assert r.status_code == 200, r.text
    assert r.json()["items"] and n() == was + len(r.json()["items"])
