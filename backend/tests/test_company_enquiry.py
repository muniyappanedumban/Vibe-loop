"""EM-15-011 business enquiry form: verified orgs only, inbox for owner/admins, contact shared only on opt-in, 90-day retention."""
from app import models as M
from app.db import SessionLocal
from app.routes_company_enquiry import prune, KEEP_MS, NS
from tests.conftest import login
from tests.test_hiring import verified_employer
import pytest
from tests.test_v5 import set_features
pytestmark = pytest.mark.usefixtures("dated")   # business, ads and hiring are for adults (Mac line); the seed's people have no date of birth

E = {"subject": "Bulk order", "message": "We'd like 200 units next month.", "topic": "sales"}

def test_enquiry_flow(client, admin, riya):
    assert client.post("/companies/adv_nope/enquiries", headers=riya, json=E).status_code == 404
    oid = verified_employer(client, admin, riya)
    assert client.post(f"/companies/{oid}/enquiries", headers=riya, json=E).status_code == 400            # own org
    u1 = login(client, "u1@demo.vibeloop.app")
    a = client.post(f"/companies/{oid}/enquiries", headers=u1, json=E).json()
    client.post(f"/companies/{oid}/enquiries", headers=u1, json={**E, "shareContact": True})
    assert client.get("/org/enquiries", headers=u1).status_code == 404                                  # not a member
    box = client.get("/org/enquiries", headers=riya).json()["items"]
    assert len(box) == 2 and sum("email" in i["from"] for i in box) == 1                                 # contact only on opt-in
    r = client.post(f"/org/enquiries/{a['id']}", headers=riya, json={"status": "replied"}).json()
    assert r["status"] == "replied" and len(client.get("/org/enquiries", headers=riya).json()["items"]) == 1
    client.post(f"/companies/{oid}/enquiries", headers=u1, json=E); client.post(f"/companies/{oid}/enquiries", headers=u1, json=E)
    assert client.post(f"/companies/{oid}/enquiries", headers=u1, json=E).status_code == 429              # 3 open max

def test_enquiry_retention(client, admin, riya):
    oid = verified_employer(client, admin, riya)
    a = client.post(f"/companies/{oid}/enquiries", headers=login(client, "u1@demo.vibeloop.app"), json=E).json()
    with SessionLocal() as db:
        assert prune(db, oid) == 0
        r = db.get(M.KV, (NS, f"{oid}:{a['id']}")); r.value = {**r.value, "at": M.now_ms() - KEEP_MS - 1}; db.commit()
    assert client.get("/org/enquiries?status=all", headers=riya).json()["items"] == []


def test_who_may_ask_and_who_is_shown(client, admin, riya):
    """Lost when two versions were joined: adults only, no links or phone numbers, not across a block, and nobody who is leaving or suspended."""
    oid = verified_employer(client, admin, riya); u1, u3 = login(client, "u1@demo.vibeloop.app"), login(client, "u3@demo.vibeloop.app"); ask = lambda h, **k: client.post(f"/companies/{oid}/enquiries", headers=h, json={**E, **k}).status_code  # noqa: E731
    assert ask(u1, message="Call me on 98765 43210 today please") == 422 and ask(u1) == 200
    with SessionLocal() as db: p = db.get(M.User, "u3"); was = p.profile; p.profile = {**(was or {}), "teen": True}; db.commit()
    assert ask(u3) == 403
    with SessionLocal() as db: db.get(M.User, "u3").profile = was; db.commit()
    assert ask(u3) == 200 and len(client.get("/org/enquiries", headers=riya).json()["items"]) == 2
    with SessionLocal() as db: db.add(M.Edge(user_id=client.get("/me", headers=riya).json()["id"], target="u3", kind="block")); db.commit()
    assert ask(u3) == 404 and client.get(f"/companies/{oid}", headers=u3).status_code == 404 and client.get("/companies", headers=u3).json()["total"] == 0
    assert client.get("/companies", headers=u1).json()["total"] == 1 and len(client.get("/org/enquiries", headers=riya).json()["items"]) == 1
    with SessionLocal() as db: db.get(M.User, "u1").suspended = True; db.commit()
    assert client.get("/org/enquiries", headers=riya).json()["items"] == []
    set_features(client, admin, businessPages=False); h = login(client, "u4@demo.vibeloop.app")      # staff can close it
    assert [client.get(p, headers=h).status_code for p in ("/companies", f"/companies/{oid}")] == [404, 404] and ask(h) == 404


def test_the_business_writes_back_and_the_person_reads_it(client, admin, riya):
    """Seen on a phone: "they reply through LoopVib", but the business could only mark a question as replied."""
    oid = verified_employer(client, admin, riya); u1 = login(client, "u1@demo.vibeloop.app")
    a = client.post(f"/companies/{oid}/enquiries", headers=u1, json=E).json()
    assert client.get(f"/companies/{oid}/enquiries", headers=u1).json()["items"][0]["reply"] is None
    assert client.post(f"/org/enquiries/{a['id']}", headers=riya, json={"status": "replied", "reply": "Call me on 98765 43210"}).status_code == 422      # the same word check as the question
    r = client.post(f"/org/enquiries/{a['id']}", headers=riya, json={"status": "replied", "reply": " Yes, we deliver on Sundays. "}).json()
    assert r["status"] == "replied" and r["reply"] == "Yes, we deliver on Sundays."
    got = client.get(f"/companies/{oid}/enquiries", headers=u1).json()["items"]
    assert got[0]["reply"] == "Yes, we deliver on Sundays." and client.get(f"/companies/{oid}/enquiries", headers=login(client, "u3@demo.vibeloop.app")).json()["items"] == []
    with SessionLocal() as db:
        n = [x for x in db.query(M.Notice).filter(M.Notice.user_id == "u1", M.Notice.route == "CompanyEnquiry")]
        assert len(n) == 1 and n[0].body == "Yes, we deliver on Sundays."
