"""Joining the released version (vibeloop8): what its data and its screens still need from our server."""
from app import models as M, routes_media as RM, media_scope as MS
from app.db import SessionLocal
from app.ads_auction import seal, unseal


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
