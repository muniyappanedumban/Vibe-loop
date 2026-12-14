"""R193 sign-up ID proof (signup_id.py): OFF by default; a new account made while ON waits for one accepted ID proof."""
import pytest
from app import models as M, signup_id as SI
from app.db import SessionLocal
from app.trust_models import TrustDoc

pytestmark = pytest.mark.usefixtures("dated")


def switch(c, admin, on: bool, kinds=None):
    body = {"features": {"trust": True, "trustVault": True, "signupId": on}}
    if kinds is not None: body["safety"] = {"signupIdKinds": kinds}
    assert c.put("/admin/config/base", headers=admin, json=body).status_code == 200
    SI._cache["at"] = 0.0


def waiting(uid="usr_riya", on=True):
    with SessionLocal() as db:
        u = db.get(M.User, uid); p = dict(u.profile or {})
        if on: p["idPending"] = True
        else: p.pop("idPending", None)
        u.profile = p; db.commit()


@pytest.fixture
def clean():
    yield
    waiting(on=False)
    with SessionLocal() as db:
        for d in db.query(TrustDoc).filter(TrustDoc.user_id == "usr_riya").all(): db.delete(d)
        db.commit()
    SI._cache["at"] = 0.0


def test_off_by_default(client, riya):
    r = client.get("/me/signup-id", headers=riya).json()
    assert r["on"] is False and r["state"] == "open"


def test_waiting_account_is_stopped_outside_the_open_paths(client, admin, riya, clean):
    switch(client, admin, True); waiting()
    assert client.get("/me/signup-id", headers=riya).json()["state"] == "pending"
    r = client.get("/feed", headers=riya)
    assert r.status_code == 403 and r.json()["code"] == "id_pending"
    assert client.get("/me", headers=riya).status_code == 200
    assert client.get("/me/export", headers=riya).status_code != 403
    assert client.get("/me/consents", headers=riya).status_code == 200      # Terms and Privacy are asked before an ID is uploaded


def test_accepted_proof_opens_the_account(client, admin, riya, clean):
    switch(client, admin, True); waiting()
    with SessionLocal() as db: db.add(TrustDoc(user_id="usr_riya", kind="pan", status="in_review")); db.commit()
    assert client.get("/me/signup-id", headers=riya).json()["state"] == "in_review"
    with SessionLocal() as db: d = db.query(TrustDoc).filter(TrustDoc.user_id == "usr_riya").one(); d.status = "accepted"; db.commit()
    assert client.get("/me/signup-id", headers=riya).json()["state"] == "open"
    assert client.get("/feed", headers=riya).status_code != 403
    with SessionLocal() as db: assert "idPending" not in (db.get(M.User, "usr_riya").profile or {})


def test_only_the_admin_chosen_kinds_count(client, admin, riya, clean):
    switch(client, admin, True, kinds=["passport"]); waiting()
    with SessionLocal() as db: db.add(TrustDoc(user_id="usr_riya", kind="pan", status="accepted")); db.commit()
    assert client.get("/me/signup-id", headers=riya).json() == {"on": True, "state": "pending", "kinds": ["passport"]}


def test_switch_off_opens_every_waiting_account(client, admin, riya, clean):
    switch(client, admin, True); waiting(); switch(client, admin, False)
    assert client.get("/feed", headers=riya).status_code != 403


def test_checker_reports_what_it_can_check_and_never_approves(client, admin, riya, clean):
    import json
    from app import crypto_store as C
    switch(client, admin, True); waiting()
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); birth = (u.profile or {}).get("birthDate")
        db.add(TrustDoc(user_id="usr_riya", kind="aadhaar", status="in_review", last4="1234", files_enc=[{"blob": "x", "mime": "image/jpeg"}],
                        fields_enc=C.encrypt(json.dumps({"name": "Riya Kapoor", "yob": (birth or "2000")[:4]})))); db.commit()
    r = client.get("/me/signup-id", headers=riya).json()
    assert r["state"] == "in_review"
    got = {c["check"]: c["ok"] for c in r["checks"]}
    assert got["photo"] and got["aadhaar_masked"] and got["name_matches"]
    assert set(got) >= {"photo", "aadhaar_masked", "name_matches", "dob_matches", "old_enough"}


def test_same_name():
    assert SI._same_name("RIYA KAPOOR", "Riya Kapoor") and SI._same_name("Riya S. Kapoor", "Riya Kapoor")
    assert not SI._same_name("Amit Shah", "Riya Kapoor") and not SI._same_name("", "Riya")


def test_teen_signup_needs_both_switches(client, admin):
    from app.routes_trust import check_age
    from datetime import date
    sixteen = f"{date.today().year - 16}-01-01"
    with SessionLocal() as db:
        with pytest.raises(Exception): check_age(db, sixteen)            # default: 18
    assert client.put("/admin/config/base", headers=admin, json={"features": {"teenSignup": True}}).status_code == 200
    try:
        with SessionLocal() as db:
            with pytest.raises(Exception): check_age(db, sixteen)        # guardian consent still off: 18
        assert client.put("/admin/config/base", headers=admin, json={"features": {"teenSignup": True}, "safety": {"parentalConsent": True}}).status_code == 200
        with SessionLocal() as db:
            assert check_age(db, sixteen) == 16
            with pytest.raises(Exception): check_age(db, f"{date.today().year - 15}-12-31")
    finally:
        assert client.put("/admin/config/base", headers=admin, json={"features": {"teenSignup": False}, "safety": {"parentalConsent": False}}).status_code == 200


def test_a_phone_photo_fits_and_a_returned_paper_says_why(client, admin, riya, clean):
    """vibeloop9's look, 14 Dec: the app-wide 1 MB body limit refused every real phone photo, and the waiting page hid the reason."""
    from tests.test_trust import jpeg_with_gps
    switch(client, admin, True); waiting()
    big = jpeg_with_gps()[:-2] + b"\x00" * 4_000_000 + b"\xff\xd9"
    r = client.post("/me/trust/files", headers=riya, files={"file": ("id.jpg", big, "image/jpeg")}); assert r.status_code == 200, r.text
    assert client.post("/me/trust/files", headers=riya, files={"file": ("id.jpg", big + b"\x00" * 7_000_000, "image/jpeg")}).status_code == 413
    d = client.post("/me/trust/docs", headers=riya, json={"kind": "pan", "number": "ABCDE1234F", "fields": {"name": "Riya"}, "files": [r.json()["fileId"]]}); assert d.status_code == 200, d.text
    assert "reason" not in client.get("/me/signup-id", headers=riya).json()
    with SessionLocal() as db: x = db.query(TrustDoc).filter(TrustDoc.user_id == "usr_riya").one(); x.status, x.reason = "reupload", "The 4th letter is wrong"; db.commit()
    s = client.get("/me/signup-id", headers=riya).json()
    assert s["state"] == "refused" and "4th letter" in s["reason"]


def test_staff_see_who_waits_and_the_list_empties_as_they_decide(client, admin, riya, clean):
    """A sign-up sends a document, not a check, so the check queue never showed it: staff had to know the person's id."""
    up = lambda h=admin: client.get("/admin/trust/signups", headers=h)      # noqa: E731
    assert up().json() == {"on": False, "items": [], "next": None} and up(riya).status_code == 403
    switch(client, admin, True); doc = lambda: client.post("/me/trust/docs", headers=riya, json={"kind": "voter_id", "number": "ABC1234567", "fields": {"name": "Somebody Else"}}).json()["id"]      # noqa: E731
    did = doc(); assert up().json()["items"] == []      # an old account that keeps a document isn't waiting
    waiting(); x = up().json()["items"]; assert [(i["docId"], i["userId"], i["kind"]) for i in x] == [(did, "usr_riya", "voter_id")]
    assert {c["check"]: c["ok"] for c in x[0]["checks"]}["name_matches"] is False and "Somebody" not in str(x) and "4567" not in str(x)
    seen = client.get("/admin/trust/docs?user=usr_riya", headers=admin).json()[0]["seen"]
    assert client.post(f"/admin/trust/docs/{did}/decide", headers=admin, json={"action": "refuse", "reason": "The name is not yours", "seen": seen}).status_code == 200 and up().json()["items"] == []
    again = doc(); assert [i["docId"] for i in up().json()["items"]] == [again]
    assert client.post(f"/admin/trust/docs/{again}/decide", headers=admin, json={"action": "accept", "reason": "", "seen": 1}).status_code == 200 and up().json()["items"] == [] and client.get("/me/signup-id", headers=riya).json()["state"] == "open"
