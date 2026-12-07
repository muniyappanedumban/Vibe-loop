"""EM-15-001 professional hub: real counts and only eligible next steps."""
from tests.test_hiring import verified_employer, live_job, candidate
from tests.test_dpdp import make_teen
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # business, ads and hiring are for adults (Mac line); the seed's people have no date of birth


def test_hub_for_candidate_and_employer(client, admin, riya):
    h = client.get("/pro/home", headers=riya).json()
    assert h["profile"]["exists"] is False and any(s["id"] == "create_profile" for s in h["nextSteps"])
    verified_employer(client, admin, riya); j = live_job(client, admin, riya)
    u1 = candidate(client)
    client.post(f"/hiring/jobs/{j['id']}/apply", headers=u1, json={"answers": ["3"], "consent": True})
    e = client.get("/pro/home", headers=riya).json()
    assert e["hiring"]["employer"]["canPost"] and e["hiring"]["employer"]["byStatus"] == {"open": 1} and e["organisation"]["verified"] and e["organisation"]["owner"]
    c = client.get("/pro/home", headers=u1).json()
    assert c["hiring"]["candidate"]["byStatus"] == {"applied": 1} and c["profile"]["optIn"] and not c["organisation"]["owner"]
    assert not any(s["id"] == "post_job" for s in c["nextSteps"])

def test_hub_for_teen(client, riya):
    make_teen()
    h = client.get("/pro/home", headers=riya).json()
    assert h["adult"] is False and [s["id"] for s in h["nextSteps"]] == ["adults_only"]
