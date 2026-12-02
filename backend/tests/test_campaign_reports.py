"""HGV2-28: completions, invalid traffic (counted, never charged), breakdowns with small groups folded, CSV export,
and byDay no longer counts views as clicks."""
from app.db import SessionLocal
from app import models as M
from tests.conftest import login
from tests.test_adworks import on, business, fund, post, campaign, fake_provider  # noqa: F401
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # who buys and sells here is an adult; the seed's people have no date


def live(client, admin, riya):
    on(client, admin, cpmRate=20000, maxPerUserDay=10)
    business(client, admin, riya); c = campaign(client, riya, post(client, riya)); fund(client, riya, 200000)
    client.post(f"/business/campaigns/{c['id']}/submit", headers=riya)
    client.post(f"/admin/campaigns/{c['id']}/review", json={"action": "approve"}, headers=admin)
    return c

def ev(client, c, h, t, tok, session=""):
    return client.post(f"/ads/campaigns/{c['id']}/event", json={"type": t, "token": tok, "session": session}, headers=h).json()


def test_completions_invalid_and_breakdowns(client, admin, riya):
    c = live(client, admin, riya)
    v = login(client, "u4@demo.vibeloop.app")
    with SessionLocal() as db: db.get(M.User, "u4").state = "TN"; db.commit()
    tok = client.get("/ads/slot?place=feed", headers=v).json()["ad"]["token"]
    assert ev(client, c, v, "complete", tok)["counted"] is False          # no impression yet → invalid
    assert ev(client, c, v, "impression", "bad-token")["counted"] is False  # → invalid (token)
    assert ev(client, c, v, "impression", tok, "s1")["counted"]
    assert ev(client, c, v, "impression", tok, "s1")["counted"] is False    # duplicate → invalid
    assert ev(client, c, v, "complete", tok)["reason"] == "no view"
    assert ev(client, c, v, "view", tok)["counted"]
    done = ev(client, c, v, "complete", tok); assert done["counted"] and done["cost"] == 0  # never charged
    assert ev(client, c, v, "complete", tok)["counted"] is False             # once per day
    r = client.get(f"/business/campaigns/{c['id']}/report", headers=riya).json()
    assert r["views"] == 1 and r["completions"] == 1 and r["completionRate"] == 1.0
    assert r["byDay"][0]["clicks"] == 0 and r["byDay"][0]["views"] == 1 and r["byDay"][0]["completions"] == 1  # views aren't clicks
    assert r["invalid"]["byReason"] == {"no_impression": 1, "token": 1, "duplicate": 1, "no_view": 1}  # two duplicates in the same hour = one row
    assert r["impressions"] == 1 and r["reach"] == 1
    assert r["breakdowns"]["state"] == [{"key": "other", "viewers": 1}]  # one viewer: folded, never named
    # the same refusal within the hour is stored once
    ev(client, c, v, "impression", "bad-token"); ev(client, c, v, "impression", "bad-token")
    assert client.get(f"/business/campaigns/{c['id']}/report", headers=riya).json()["invalid"]["byReason"]["token"] == 1


def test_csv_export_owner_and_admin_only(client, admin, riya):
    c = live(client, admin, riya)
    r = client.get(f"/business/campaigns/{c['id']}/report.csv", headers=riya)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv") and "invalid_total" in r.text
    assert client.get(f"/business/campaigns/{c['id']}/report.csv", headers=login(client, "u4@demo.vibeloop.app")).status_code in (403, 404)
    assert client.get(f"/admin/campaigns/{c['id']}/report.csv", headers=admin).status_code == 200
