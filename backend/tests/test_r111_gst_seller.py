"""R111b (owner): GST documents name the seller by its GST-registered name, a finance setting (gstLegalName, default the registered name),
separate from the brand on pages; each document keeps the seller it was made with (never rewritten)."""
from app.db import SessionLocal
from app import models as M, gst


def test_seller_is_the_gst_name_and_kept_per_document(client, admin):
    with SessionLocal() as db:
        assert gst.seller_now(db)["legalName"] == gst.DEFAULTS["gstLegalName"]
        db.merge(M.KV(ns="money", key="gst", value={"enabled": True, "rateBps": 1800, "gstin": "33ABCDE1234F1Z5", "gstLegalName": "First Reg Name"})); db.commit()
        t = gst.snapshot(db, "sale", "sale:r111a", 11800, "usr_riya"); db.commit()
        assert t and gst.seller_for(db, t.ref)["legalName"] == "First Reg Name"
    r = client.put("/admin/gst/settings", headers=admin, json={"enabled": True, "gstin": "33ABCDE1234F1Z5", "stateCode": "33", "gstLegalName": "Second Reg Name"})
    assert r.status_code == 200, r.text
    with SessionLocal() as db:
        assert gst.seller_for(db, "sale:r111a")["legalName"] == "First Reg Name"     # the old document keeps its seller
        assert gst.seller_now(db)["legalName"] == "Second Reg Name"
        gst.keep_seller(db, "sale:r111a"); db.commit()                                # writing again never overwrites
        assert gst.seller_for(db, "sale:r111a")["legalName"] == "First Reg Name"


def test_gst_name_is_finance_only(client, riya):
    assert client.put("/admin/gst/settings", headers=riya, json={"enabled": False, "gstLegalName": "X Co"}).status_code in (401, 403)


def test_a_change_never_reprints_older_documents(client, admin):
    """vibeloop2 MED 1: documents made before keep_seller existed are frozen with the old seller before any change."""
    with SessionLocal() as db:
        db.merge(M.KV(ns="money", key="gst", value={"enabled": True, "rateBps": 1800, "gstin": "33ABCDE1234F1Z5", "gstLegalName": "Old Reg Name"})); db.commit()
        t = gst.snapshot(db, "sale", "sale:r111old", 11800, "usr_riya"); db.flush()
        db.query(M.KV).filter(M.KV.ns == gst.SELLER_NS, M.KV.key == t.ref).delete(); db.commit()      # as if made before R111
    assert client.put("/admin/gst/settings", headers=admin, json={"enabled": True, "gstin": "33ABCDE1234F1Z5", "stateCode": "33", "gstLegalName": "New Reg Name"}).status_code == 200
    with SessionLocal() as db: assert gst.seller_for(db, "sale:r111old")["legalName"] == "Old Reg Name"


def test_leaving_the_name_out_keeps_it(client, admin):
    """vibeloop2 MED 2: a PUT without gstLegalName never resets it."""
    client.put("/admin/gst/settings", headers=admin, json={"enabled": False, "stateCode": "33", "gstLegalName": "Kept Reg Name"})
    assert client.put("/admin/gst/settings", headers=admin, json={"enabled": False, "stateCode": "33"}).status_code == 200
    assert client.get("/admin/gst/settings", headers=admin).json()["gstLegalName"] == "Kept Reg Name"
