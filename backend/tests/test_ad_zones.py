"""HGV2-26: ZoneLock for paid campaigns — validation, fail closed by default, exclusions, evidence label, estimate."""
from app.db import SessionLocal
from app import models as M
from tests.conftest import login
from tests.test_adworks import on, business, fund, post, campaign, fake_provider  # noqa: F401
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # who buys and sells here is an adult; the seed's people have no date


def live(client, admin, riya, **targeting):
    on(client, admin, cpmRate=20000, maxPerUserDay=10)
    business(client, admin, riya); c = campaign(client, riya, post(client, riya), targeting=targeting); fund(client, riya, 200000)
    client.post(f"/business/campaigns/{c['id']}/submit", headers=riya)
    client.post(f"/admin/campaigns/{c['id']}/review", json={"action": "approve"}, headers=admin)
    return c

def state(uid, st, pin=None):
    with SessionLocal() as db:
        u = db.get(M.User, uid); u.state = st
        if pin: u.profile = {**(u.profile or {}), "pin": pin}
        db.commit()

def sees(client, h, cid):
    ad = client.get("/ads/slot?place=feed", headers=h).json()["ad"]
    return bool(ad) and ad.get("campaignId") == cid


def test_validation_and_label(client, admin, riya):
    on(client, admin); business(client, admin, riya); pid = post(client, riya)
    now = M.now_ms()
    r = client.post("/business/campaigns", headers=riya, json={"name": "Bad zone", "postId": pid, "budget": 100000, "startAt": now - 1000, "endAt": now + 86_400_000,
                                                              "targeting": {"zone": {"states": ["Tamil"]}}})
    assert r.status_code == 400 and "zone" in r.json()["detail"]
    c = campaign(client, riya, pid, targeting={"zone": {"states": ["tn"]}})
    assert c["targeting"]["zone"]["states"] == ["TN"] and c["targeting"]["zone"]["strict"] is True
    assert "self-declared" in c["zone"]["evidence"] and c["zone"]["note"] is None
    loose = campaign(client, riya, pid, targeting={"zone": {"states": ["TN"], "strict": False}})
    assert "don't know" in loose["zone"]["note"]


def test_fail_closed_and_exclusions(client, admin, riya):
    c = live(client, admin, riya, zone={"states": ["TN"], "excludePins": ["641001"]})
    v = login(client, "u4@demo.vibeloop.app")
    state("u4", "")
    assert not sees(client, v, c["id"])          # location unknown → strict → never served
    state("u4", "KA")
    assert not sees(client, v, c["id"])          # outside the zone
    state("u4", "TN", "641001")
    assert not sees(client, v, c["id"])          # excluded PIN wins
    state("u4", "TN", "600001")
    assert sees(client, v, c["id"])


def test_estimate_hides_small_counts(client, riya):
    r = client.post("/business/campaigns/estimate", headers=riya, json={"targeting": {"zone": {"states": ["TN"]}}}).json()
    assert r["estimate"] is None and r["atLeast"] == "fewer than 100" and r["zone"]["strict"]
    assert client.post("/business/campaigns/estimate", json={"targeting": {}}).status_code == 401
