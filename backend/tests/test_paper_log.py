"""Decisions about papers (owner 17 Dec, part C): needed and optional papers, the reviewer's name, the history, the final yes as its own right."""
import pytest
from sqlalchemy import select
from app import models as M, paper_log as PL
from app.db import SessionLocal
from app.kvutil import kv_put
from app.trust_models import TrustDoc
from tests.conftest import login
from tests.test_trust import STAFF_ID, blob_dir, notice, on, staff, upload  # noqa: F401

pytestmark = pytest.mark.usefixtures("dated", "blob_dir")

@pytest.fixture
def checker(client):
    """Opens papers and decides about them, but has no right to the final yes."""
    with SessionLocal() as db:
        u = db.get(M.User, "u5"); keep = u.role; u.role = "custom"; kv_put(db, "custom_role", "def:paper_checker", {"label": "x", "perms": ["trust_docs.read", "trust_docs.write", "finance.read", "finance.write"], "groups": []}); kv_put(db, "custom_role", "user:u5", {"name": "paper_checker"}); db.commit()
    yield login(client, "u5@demo.vibeloop.app")
    with SessionLocal() as db: db.get(M.User, "u5").role = keep; db.commit()

def doc(c, h, kind="passport", number="K1234567"): return c.post("/me/trust/docs", headers=h, json={"kind": kind, "number": number, "files": [upload(c, h).json()["fileId"]]}).json()
def decide(c, h, d, action="accept", **more): return c.post(f"/admin/trust/docs/{d['id']}/decide", headers=h, json={"action": action, "seen": next(x["seen"] for x in c.get("/admin/trust/docs", headers=h, params={"user": "usr_riya"}).json() if x["id"] == d["id"]), **more})
def log(c, h, **q): return c.get("/admin/papers/decisions", headers=h, params=q).json()["items"]

def test_needed_blocks_optional_never_and_the_final_yes_is_its_own_right(client, admin, riya, staff, checker):
    on(client, admin)
    assert client.put("/admin/papers/me", headers=checker, json={"name": "Anita Rao"}).json()["final"] is False
    for bad in ("9", "Rao 12", "<b>"): assert client.put("/admin/papers/me", headers=checker, json={"name": bad}).status_code == 422
    a, b = doc(client, riya), doc(client, riya, "driving_licence", "TN0120200001234")
    k = client.post("/me/trust/checks", headers=riya, json={"kind": "realmark", "docs": [a["id"], b["id"]], "consent": True, "noticeVersion": notice(client)}).json(); assert k.get("id"), k
    yes = lambda h: client.post(f"/admin/trust/checks/{k['id']}/decide", headers=h, json={"action": "approve", "seen": 1})  # noqa: E731
    assert yes(staff).status_code == 409 and "passport" in yes(staff).text
    assert decide(client, checker, a, remark="Looked at both sides, call 98765 43210").status_code == 200
    assert yes(checker).status_code == 403 and "driving licence" in yes(staff).text
    assert client.put("/admin/trust/rules", headers=admin, json={"checkPapers": {"realmark": {"selfie": "maybe"}}}).status_code == 400
    assert client.put("/admin/trust/rules", headers=admin, json={"checkPapers": {"realmark": {"driving_licence": "optional", "selfie": "needed"}}}).status_code == 200
    assert "selfie" in yes(staff).text and "driving" not in yes(staff).text
    assert client.put("/admin/trust/rules", headers=admin, json={"checkPapers": {"realmark": {"driving_licence": "optional"}}}).status_code == 200
    assert yes(staff).json()["status"] == "approved"
    rows = log(client, staff, of="usr_riya"); last, first = rows[0], rows[-1]
    assert (last["step"], last["decision"], last["kind"]) == ("final", "yes", "realmark") and [x["step"] for x in rows] == ["final", "paper"]
    assert (first["by"], first["decision"], first["kind"], first["needed"]) == ("Anita Rao", "yes", "passport", True) and "98765" not in first["remark"] and first["at"]
    client.put("/admin/papers/me", headers=checker, json={"name": "Anita Kumar"}); decide(client, checker, b, "refuse", reason="The photo is not clear")
    rows = log(client, staff, of="usr_riya", step="paper"); assert [x["by"] for x in rows] == ["Anita Kumar", "Anita Rao"] and rows[0]["reason"] == "The photo is not clear"
    assert client.get("/admin/papers/decisions", headers=riya).status_code == 403

def test_the_log_only_grows_and_shows_each_desk_its_own(client, admin, riya, staff, checker):
    with SessionLocal() as db:
        me = db.get(M.User, STAFF_ID)
        for area, who in (("store", "usr_riya"), ("payout", "usr_riya"), ("trust", "u5")): PL.add(db, me, area, "final", who, "yes", ref=who)
        db.commit(); x = db.scalar(select(PL.PaperDecision).limit(1)); x.reason = "other"
        with pytest.raises(RuntimeError): db.commit()
        db.rollback(); db.delete(db.scalar(select(PL.PaperDecision).limit(1)))
        with pytest.raises(RuntimeError): db.commit()
        db.rollback()
    assert [x["area"] for x in log(client, checker)] == ["Payout details"]      # no right to stores, nothing about themselves
    assert len(log(client, staff)) == 3

def test_payout_details_and_opening_a_file(client, admin, riya, staff, checker):
    from tests.test_payouts_kyc import KYC
    on(client, admin); assert client.put("/me/kyc", headers=riya, json=KYC).status_code == 200
    assert client.post("/admin/kyc/usr_riya", headers=checker, json={"status": "verified"}).status_code == 403
    assert client.post("/admin/kyc/usr_riya", headers=staff, json={"status": "verified", "remark": "Name agrees"}).status_code == 200
    rows = log(client, staff, of="usr_riya"); assert rows[0]["step"] == "final" and {"pan"} <= {x["kind"] for x in rows} and KYC["pan"] not in str(rows)
    d = doc(client, riya); assert client.post(f"/admin/trust/docs/{d['id']}/file/0", headers=staff, json={"reason": "Checking the name on it"}).status_code == 200
    assert log(client, staff, step="opened")[0]["remark"] == "Checking the name on it"

def test_the_same_file_twice_and_a_pdf_with_a_program(client, admin, riya, staff, checker):
    on(client, admin); two = login(client, "u3@demo.vibeloop.app")
    with SessionLocal() as db: u = db.get(M.User, "u3"); u.profile = {**(u.profile or {}), "dob": "1990-01-01"}; db.commit()
    doc(client, riya); r = doc(client, two, number="L7654321"); assert r.get("id"), r
    assert client.get("/admin/trust/docs", headers=staff, params={"user": "u3"}).json()[0]["sameFile"] == 1
    assert upload(client, riya, b"%PDF-1.4 1 0 obj <</S /JavaScript /JS (x)>>").status_code == 400 and upload(client, riya, b"%PDF-1.4 plain").status_code == 200
