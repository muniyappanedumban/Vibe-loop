"""V2 release tests (HGV2-32, section 21) for hiring / organisations / meetings: cross-tenant access, replay, concurrency."""
import concurrent.futures as cf
from app import models as M, models_hiring as H
from app.db import SessionLocal
from tests.conftest import login
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # business, ads and hiring are for adults (Mac line); the seed's people have no date of birth
from tests.test_hiring import verified_employer, live_job, candidate, JOB
from tests.test_org import LEGAL, PNG
from tests.test_v4 import upload


def me(c, h): return c.get("/me", headers=h).json()

def second_employer(client, admin, email="u3@demo.vibeloop.app"):
    h = login(client, email)
    client.put("/admin/money/settings", json={"money": True, "ads": True, "reason": "test setup"}, headers=admin)
    client.post("/business/account", json={"businessName": "Other Co", "email": "o@b.co", "category": "tech"}, headers=h)
    oid = client.put("/org/legal", headers=h, json={**LEGAL, "legalName": "Other Co Pvt Ltd"}).json()["orgId"]
    client.post("/org/verify", headers=h, json={"evidence": [upload(client, h, "g.png", PNG)["url"]]})
    client.post(f"/admin/orgs/{oid}/verify", headers=admin, json={"decision": "verified", "note": "checked"})
    return h, oid


def test_cross_tenant_hiring_isolation(client, admin, riya):
    verified_employer(client, admin, riya); j = live_job(client, admin, riya)
    other, _ = second_employer(client, admin)
    u1 = candidate(client)
    a = client.post(f"/hiring/jobs/{j['id']}/apply", headers=u1, json={"answers": ["3"], "consent": True}).json()
    assert client.get(f"/hiring/jobs/{j['id']}/applications", headers=other).status_code == 404      # another org can't see applicants
    assert client.post(f"/hiring/applications/{a['id']}/status", headers=other, json={"status": "shortlisted"}).status_code == 404
    assert client.put(f"/hiring/jobs/{j['id']}", headers=other, json=JOB).status_code == 404
    assert client.post(f"/hiring/jobs/{j['id']}/close", headers=other).status_code == 404
    assert all(x["id"] != j["id"] for x in client.get("/hiring/employer/jobs", headers=other).json()["items"])
    assert "applicant" not in str(client.get(f"/hiring/jobs/{j['id']}", headers=other).json())      # public view only
    # another applicant can't read someone else's application
    u2 = candidate(client, "u2@demo.vibeloop.app")
    assert client.post(f"/hiring/applications/{a['id']}/withdraw", headers=u2).status_code == 404

def test_org_membership_cannot_be_forged(client, admin, riya):
    oid = verified_employer(client, admin, riya)
    other, other_oid = second_employer(client, admin)
    u1 = login(client, "u1@demo.vibeloop.app")
    assert client.post(f"/org/invites/{oid}/accept", headers=u1).status_code == 404                  # no invite, no seat
    client.post("/org/members", headers=riya, json={"handle": me(client, u1)["handle"], "role": "member"})
    assert client.post(f"/org/invites/{other_oid}/accept", headers=u1).status_code == 404            # an invite to org A doesn't open org B
    assert client.post(f"/org/invites/{oid}/accept", headers=u1).json()["status"] == "accepted"
    assert client.post(f"/org/invites/{oid}/accept", headers=u1).status_code == 404                  # invite can't be replayed
    assert client.post("/org/members", headers=u1, json={"handle": "@riya.makes", "role": "admin"}).status_code == 403   # members can't escalate

def test_parallel_applications_get_one_id(client, admin, riya):
    verified_employer(client, admin, riya); j = live_job(client, admin, riya)
    u1 = candidate(client)
    with cf.ThreadPoolExecutor(6) as ex:
        codes = list(ex.map(lambda _: client.post(f"/hiring/jobs/{j['id']}/apply", headers=u1, json={"answers": ["3"], "consent": True}).status_code, range(6)))
    assert codes.count(200) == 1 and set(codes) <= {200, 409}
    with SessionLocal() as db:
        assert db.query(H.Application).filter_by(job_id=j["id"]).count() == 1

def test_meeting_is_invisible_to_non_participants(client, riya):
    client.put("/me/account-mode", headers=riya, json={"mode": "professional"})
    import time
    u1 = login(client, "u1@demo.vibeloop.app"); u2 = login(client, "u2@demo.vibeloop.app")
    m = client.post("/meetings", headers=riya, json={"kind": "business", "title": "Vendor sync", "startsAt": int(time.time() * 1000) + 86_400_000,
                                                      "mode": "video", "place": "https://meet.example/x", "invite": [me(client, u1)["handle"]]}).json()
    for path, method, body in ((f"/meetings/{m['id']}", "get", None), (f"/meetings/{m['id']}/respond", "post", {"response": "accept"}),
                               (f"/meetings/{m['id']}/minutes", "post", {"minutes": "x"}), (f"/meetings/{m['id']}/cancel", "post", None)):
        r = getattr(client, method)(path, headers=u2, **({"json": body} if body else {}))
        assert r.status_code == 404, path
    assert client.post(f"/meetings/{m['id']}/cancel", headers=u1).status_code == 404                  # guests can't act as host
