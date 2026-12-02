"""EM-15-011 business enquiry form: verified orgs only, inbox for owner/admins, contact shared only on opt-in, 90-day retention."""
from app import models as M
from app.db import SessionLocal
from app.routes_company_enquiry import prune, KEEP_MS, NS
from tests.conftest import login
from tests.test_hiring import verified_employer
import pytest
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
