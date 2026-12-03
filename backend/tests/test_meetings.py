"""HGV2-21 official meetings: who may host, interviews from applications (candidates never pay), responses → confirmed,
reschedule resets answers, attendance window, minutes, private interviewer feedback, recording consent, reminders, 1-year retention."""
from app import models as M, models_hiring as H
from app.db import SessionLocal
from app.routes_meetings import remind_meetings, prune_meetings, KEEP_MS
from tests.conftest import login
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # business, hiring and meetings are for adults (Mac line); the seed's people have no date of birth
@pytest.fixture(autouse=True)
def _ads_manager(monkeypatch):
    """verified_employer() opens a business account (POST /business/account), which the Ads Manager switch gates (R67, Mac line)."""
    from app.config_resolver import BASE; monkeypatch.setitem(BASE["features"], "adsManager", True)
from tests.test_hiring import verified_employer, live_job, candidate

HOUR = 3_600_000
def me(c, h): return c.get("/me", headers=h).json()
def later(h=24): return M.now_ms() + h * HOUR

def set_start(mid, ms):
    with SessionLocal() as db: db.get(H.Meeting, mid).starts_at = ms; db.commit()


def test_hosting_rules(client, riya):
    u1 = login(client, "u1@demo.vibeloop.app")
    body = {"kind": "business", "title": "Vendor sync", "startsAt": later(), "mode": "video", "place": "https://meet.example/x", "invite": [me(client, u1)["handle"]]}
    assert client.post("/meetings", headers=riya, json=body).status_code == 403                       # general account
    client.put("/me/account-mode", headers=riya, json={"mode": "professional"})
    assert client.post("/meetings", headers=riya, json={**body, "feeInr": 500}).status_code == 409    # paid needs checkout
    assert client.post("/meetings", headers=riya, json={**body, "kind": "recruitment", "feeInr": 500}).status_code == 400
    assert client.post("/meetings", headers=riya, json={**body, "startsAt": M.now_ms()}).status_code == 400
    m = client.post("/meetings", headers=riya, json={**body, "recording": True}).json()
    assert m["code"].startswith("VLM-") and m["status"] == "scheduled" and m["recordingAllowed"] is False
    r = client.post(f"/meetings/{m['id']}/respond", headers=u1, json={"response": "accept", "recordingConsent": True}).json()
    assert r["status"] == "confirmed" and r["recordingAllowed"] is True
    assert client.get(f"/meetings/{m['id']}", headers=login(client, "u2@demo.vibeloop.app")).status_code == 404   # not a participant
    v = client.post(f"/meetings/{m['id']}/reschedule", headers=riya, json={"startsAt": later(48)}).json()
    assert v["status"] == "scheduled" and all(p["response"] == "pending" for p in v["participants"] if p["role"] != "host")
    with SessionLocal() as db:
        db.get(H.Meeting, m["id"]).status = "confirmed"; db.get(H.Meeting, m["id"]).starts_at = M.now_ms() + 30 * 60_000; db.commit()
        assert remind_meetings(db) == 1 and remind_meetings(db) == 0

def test_interview_flow(client, admin, riya):
    verified_employer(client, admin, riya); j = live_job(client, admin, riya)
    u1 = candidate(client)
    a = client.post(f"/hiring/jobs/{j['id']}/apply", headers=u1, json={"answers": ["3"], "consent": True}).json()
    body = {"kind": "interview", "title": "Android interview", "startsAt": later(), "mode": "video", "place": "https://meet.example/i", "applicationId": a["id"]}
    assert client.post("/meetings", headers=riya, json=body).status_code == 409                        # shortlist first
    client.post(f"/hiring/applications/{a['id']}/status", headers=riya, json={"status": "shortlisted"})
    m = client.post("/meetings", headers=riya, json=body).json()
    assert any(p["role"] == "candidate" and p["userId"] == me(client, u1)["id"] for p in m["participants"])
    assert client.get("/hiring/me/applications", headers=u1).json()["items"][0]["status"] == "interview"
    cand_view = client.get(f"/meetings/{m['id']}", headers=u1).json(); assert cand_view["applicationId"] is None
    assert client.post(f"/meetings/{m['id']}/join", headers=u1).status_code == 409                    # too early
    set_start(m["id"], M.now_ms() - 60_000)
    assert client.post(f"/meetings/{m['id']}/join", headers=u1).json()["participants"]
    uid = me(client, u1)["id"]
    client.post(f"/meetings/{m['id']}/feedback", headers=riya, json={"userId": uid, "rating": 4, "notes": "strong Kotlin", "recommend": "hire"})
    assert "feedback" not in str(client.get(f"/meetings/{m['id']}", headers=u1).json()["participants"])   # never shown to the candidate
    assert any(p.get("feedback") for p in client.get(f"/meetings/{m['id']}", headers=riya).json()["participants"])
    client.post(f"/meetings/{m['id']}/minutes", headers=riya, json={"minutes": "Discussed projects", "actionItems": [{"text": "Send offer", "due": "2026-12-05"}]})
    assert client.post(f"/meetings/{m['id']}/minutes", headers=u1, json={"minutes": "x"}).status_code == 404
    assert client.post(f"/meetings/{m['id']}/complete", headers=riya).json()["status"] == "completed"
    set_start(m["id"], M.now_ms() - KEEP_MS - HOUR)
    with SessionLocal() as db:
        assert prune_meetings(db) >= 1
        x = db.get(H.Meeting, m["id"]); assert x.minutes == "" and x.action_items == [] and db.get(H.MeetingParticipant, (m["id"], uid)).feedback is None
