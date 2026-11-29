"""Vibe Reach one-press emergency stop: promotions killed, running ads paused, campaign sends held; resume is scoped."""
from app.db import SessionLocal
from app import models as M, models_ads as A
from tests.test_campaigns import mkt


def ad(status):
    with SessionLocal() as db:
        c = A.Campaign(advertiser_id="adv_x", name=status, budget=100000, start_at=0, end_at=M.now_ms() + 86_400_000, status=status)
        db.add(c); db.commit(); return c.id


def test_stop_and_resume(client, admin):
    live, already = ad("active"), ad("paused")
    assert client.post("/admin/reach/stop", json={"reason": "x"}, headers=admin).status_code == 422
    s = client.post("/admin/reach/stop", json={"reason": "bad creative wave"}, headers=admin).json()
    assert s["stopped"] and s["pausedCampaigns"] == [live]
    assert client.post("/admin/reach/stop", json={"reason": "again please"}, headers=admin).json()["at"] == s["at"]  # idempotent
    assert client.get("/app-config").json()["promotions"]["killedAt"]
    c = client.post("/admin/campaigns", json={"title": "Held", "body": "should not go"}, headers=admin).json()
    assert client.post(f"/admin/campaigns/{c['id']}/approve", headers=mkt(client)).json()["status"] == "scheduled"  # held, not sent
    r = client.post("/admin/reach/resume", headers=admin).json()
    assert r["resumedCampaigns"] == 1 and r["promotionsKilled"]
    with SessionLocal() as db:
        assert db.get(A.Campaign, live).status == "active" and db.get(A.Campaign, already).status == "paused"
        assert db.query(M.Audit).filter_by(action="reach.stop").count() == 1
    assert client.post("/admin/reach/resume", headers=admin).status_code == 409

def test_members_cannot_stop(client, riya):
    assert client.post("/admin/reach/stop", json={"reason": "member try"}, headers=riya).status_code == 403
