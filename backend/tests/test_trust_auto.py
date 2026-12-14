"""Owner 12 Dec: automatic proof check (features.trustAutoDecide). A wrong GSTIN/PAN is asked again; a genuine one is accepted only when the
provider says so; a number on another account waits for staff; OFF changes nothing."""
from app import trust_auto as TA, trust_providers as TP
from tests.conftest import login
from tests.test_trust import on, upload, pytestmark, blob_dir  # noqa: F401


def test_check_digits():
    assert TA.gstin_ok("27AAPFU0939F1ZV") and not TA.gstin_ok("27AAPFU0939F1ZX")
    assert TA.pan_ok("ABCPE1234F") and not TA.pan_ok("ABCDE1234F")


def test_auto_decide(client, admin, riya, monkeypatch):
    on(client, admin)
    add = lambda h, kind, num: client.post("/me/trust/docs", headers=h, json={"kind": kind, "number": num, "fields": {"name": "Riya"} if kind == "pan" else {"legalName": "Biz"}, "files": [upload(client, h).json()["fileId"]]}).json()
    assert add(riya, "pan", "ABCPE1234F")["status"] == "added"                       # OFF: as before
    on(client, admin, trustAutoDecide=True)
    assert add(riya, "gstin", "27AAPFU0939F1ZX")["status"] == "reupload"             # bad check digit: asked again
    assert add(login(client, "u6@demo.vibeloop.app"), "pan", "ABCDE1234F")["status"] == "reupload"   # D is not a holder type
    other = login(client, "u4@demo.vibeloop.app")
    assert add(other, "pan", "ABCPE1234F")["status"] == "added"                      # same number as riya: waits for staff
    monkeypatch.setattr(TP, "verify", lambda k, n, f: {"result": "genuine", "match": True})
    me = login(client, "u5@demo.vibeloop.app")
    assert add(me, "pan", "XYZPK1234L")["status"] == "accepted"                      # provider says genuine: opens by itself
