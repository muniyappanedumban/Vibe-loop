"""EM-11-012 local jobs (home state first, then remote) and EM-11-017 regional business directory (state from verified GSTIN)."""
from app import models as M
from app.db import SessionLocal
from tests.conftest import login
from tests.test_hiring import verified_employer, live_job, JOB
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # business, ads and hiring are for adults (Mac line); the seed's people have no date of birth

def set_state(client, h, st):
    with SessionLocal() as db: db.get(M.User, client.get("/me", headers=h).json()["id"]).state = st; db.commit()

def test_local_jobs_and_state_codes(client, admin, riya):
    oid = verified_employer(client, admin, riya)
    tn = live_job(client, admin, riya)                                             # JOB is onsite in TN
    rem = live_job(client, admin, riya, workMode="remote", state="", title="Remote Kotlin dev")
    ka = live_job(client, admin, riya, state="Karnataka", title="Bengaluru Android dev")
    assert client.get(f"/hiring/jobs/{ka['id']}", headers=riya).json()["state"] == "KA"   # full name → code
    assert client.post("/hiring/jobs", headers=riya, json={**JOB, "state": "Atlantis"}).status_code == 400
    u1 = login(client, "u1@demo.vibeloop.app")
    assert client.get("/hiring/jobs/local", headers=u1).json()["needsRegion"] in (True, False)
    set_state(client, u1, "TN")
    r = client.get("/hiring/jobs/local", headers=u1).json()
    ids = [j["id"] for j in r["items"]]
    assert r["state"] == "TN" and ids[0] == tn["id"] and rem["id"] in ids and ka["id"] not in ids
    assert [j["id"] for j in client.get("/hiring/jobs?state=tamil nadu", headers=u1).json()["items"]] == [tn["id"]]

def test_business_directory(client, admin, riya):
    oid = verified_employer(client, admin, riya); live_job(client, admin, riya)
    u1 = login(client, "u1@demo.vibeloop.app")
    tn = client.get("/companies?state=TN", headers=u1).json()
    assert [c["id"] for c in tn["items"]] == [oid] and tn["items"][0]["openJobs"] == 1 and tn["items"][0]["state"] == "TN"
    assert client.get("/companies?state=KA", headers=u1).json()["items"] == []
    assert "gstin" not in str(tn).lower()
