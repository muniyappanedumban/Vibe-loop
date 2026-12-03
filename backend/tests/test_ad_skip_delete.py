"""EM-16-014 skip event (never charged, needs an impression, once a day) + EM-16-043 delete a draft that never ran."""
from tests.conftest import login
from tests.test_campaign_reports import live, ev
from tests.test_adworks import business, campaign, on, post, fake_provider  # noqa: F401
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # who buys and sells here is an adult; the seed's people have no date


def test_skip_event(client, admin, riya):
    c = live(client, admin, riya); v = login(client, "u4@demo.vibeloop.app")
    tok = client.get("/ads/slot?place=feed", headers=v).json()["ad"]["token"]
    assert ev(client, c, v, "skip", tok)["counted"] is False          # no impression yet
    assert ev(client, c, v, "impression", tok, "s1")["counted"]
    s = ev(client, c, v, "skip", tok); assert s["counted"] and s["cost"] == 0
    assert ev(client, c, v, "skip", tok)["counted"] is False          # once per day
    r = client.get(f"/business/campaigns/{c['id']}/report", headers=riya).json(); assert r["skips"] == 1


def test_delete_only_unrun_drafts(client, admin, riya):
    c = live(client, admin, riya)  # approved → can't delete
    assert client.delete(f"/business/campaigns/{c['id']}", headers=riya).status_code == 409
    d = campaign(client, riya, post(client, riya))
    assert client.delete(f"/business/campaigns/{d['id']}", headers=login(client, "u4@demo.vibeloop.app")).status_code == 404  # not yours
    assert client.delete(f"/business/campaigns/{d['id']}", headers=riya).json() == {"ok": True}
    assert d["id"] not in [x["id"] for x in client.get("/business/campaigns", headers=riya).json()]


def test_a_draft_that_was_reviewed_once_keeps_its_records(client, admin, riya):
    """An edited rejected campaign is a draft again: its review history isn't deletable."""
    from app import models as M
    from app.db import SessionLocal
    on(client, admin); business(client, admin, riya); d = campaign(client, riya, post(client, riya))
    with SessionLocal() as db:
        k = db.get(M.KV, ("adCampaignVersions", d["id"])); k.value = [*k.value, {"n": 2, "action": "reject", "by": "x", "role": "staff"}, {"n": 3, "action": "edit", "by": "x"}]; db.commit()
    assert client.delete(f"/business/campaigns/{d['id']}", headers=riya).status_code == 409
    with SessionLocal() as db: assert len(db.get(M.KV, ("adCampaignVersions", d["id"])).value) == 3
