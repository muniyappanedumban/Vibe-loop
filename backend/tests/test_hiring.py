"""HGV2-19/20 hiring: who may post, review before live, candidate never pays, one application id across platforms,
pipeline transitions, reports auto-pause, employer dashboard, 180-day resume retention."""
from app import models as M, models_hiring as H
from app.db import SessionLocal
from app.routes_hiring import prune_closed, RESUME_KEEP_MS
from tests.conftest import login
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # business, hiring and meetings are for adults (Mac line); the seed's people have no date of birth
@pytest.fixture(autouse=True)
def _ads_manager(monkeypatch):
    """verified_employer() opens a business account (POST /business/account), which the Ads Manager switch gates (R67, Mac line)."""
    from app.config_resolver import BASE; monkeypatch.setitem(BASE["features"], "adsManager", True)
from tests.test_org import biz, LEGAL, PNG
from tests.test_v4 import upload

JOB = {"title": "Android developer", "category": "it", "description": "Build and ship our Kotlin app used across Tamil Nadu. " * 2,
       "skills": ["Kotlin"], "salaryMin": 3_000_000, "salaryMax": 6_000_000, "expMin": 1, "workMode": "hybrid", "location": "Dharmapuri",
       "state": "TN", "screening": [{"q": "Years of Kotlin?", "required": True}], "platform": "both"}

def me(c, h): return c.get("/me", headers=h).json()

def verified_employer(client, admin, riya):
    biz(client, admin, riya); oid = client.put("/org/legal", headers=riya, json=LEGAL).json()["orgId"]
    client.post("/org/verify", headers=riya, json={"evidence": [upload(client, riya, "gst.png", PNG)["url"]]})
    client.post(f"/admin/orgs/{oid}/verify", headers=admin, json={"decision": "verified", "note": "GST checked"})
    return oid

def candidate(client, email="u1@demo.vibeloop.app", opt=True):
    h = login(client, email)
    client.put("/me/pro-profile", headers=h, json={"headline": "Dev", "skills": ["Kotlin"], "jobApplicationsOptIn": opt})
    return h

def live_job(client, admin, riya, **kw):
    j = client.post("/hiring/jobs", headers=riya, json={**JOB, **kw}).json(); assert j["status"] == "pending_review", j
    assert client.post(f"/admin/hiring/jobs/{j['id']}/review", headers=admin, json={"decision": "approve", "note": "looks real"}).json()["status"] == "open"
    return j


def test_who_can_post_and_rules(client, admin, riya):
    assert client.post("/hiring/jobs", headers=riya, json=JOB).status_code == 403          # no verified workspace / profile yet
    verified_employer(client, admin, riya)
    assert client.post("/hiring/jobs", headers=riya, json={**JOB, "description": JOB["description"] + " Pay a registration fee of 500."}).status_code == 400
    assert client.post("/hiring/jobs", headers=riya, json={**JOB, "salaryMin": 100, "salaryMax": 50_000}).status_code == 400
    assert client.post("/hiring/jobs", headers=riya, json={**JOB, "location": ""}).status_code == 400
    j = client.post("/hiring/jobs", headers=riya, json=JOB).json(); assert j["status"] == "pending_review" and j["orgId"]
    u1 = candidate(client)
    assert client.get("/hiring/jobs", headers=u1).json()["items"] == []                    # not live until reviewed
    assert client.get(f"/hiring/jobs/{j['id']}", headers=u1).status_code == 404

def test_apply_once_pipeline_and_dashboard(client, admin, riya):
    verified_employer(client, admin, riya); j = live_job(client, admin, riya)
    u1 = candidate(client)
    assert client.get("/hiring/jobs?q=kotlin", headers=u1).json()["items"][0]["id"] == j["id"]
    assert client.post(f"/hiring/jobs/{j['id']}/apply", headers=u1, json={"answers": [], "consent": True}).status_code == 400      # required answer
    assert client.post(f"/hiring/jobs/{j['id']}/apply", headers=u1, json={"answers": ["3"], "consent": False}).status_code == 400  # consent
    a = client.post(f"/hiring/jobs/{j['id']}/apply", headers=u1, json={"answers": ["3"], "consent": True, "source": "hush"}).json()
    dup = client.post(f"/hiring/jobs/{j['id']}/apply", headers=u1, json={"answers": ["3"], "consent": True, "source": "glow"})
    assert dup.status_code == 409 and dup.json()["detail"]["applicationId"] == a["id"]     # one application id across Hush + Glow
    no = candidate(client, "u2@demo.vibeloop.app", opt=False)
    assert client.post(f"/hiring/jobs/{j['id']}/apply", headers=no, json={"answers": ["1"], "consent": True}).status_code == 403
    assert client.post(f"/hiring/applications/{a['id']}/status", headers=riya, json={"status": "hired"}).status_code == 409   # skip steps
    for st in ("shortlisted", "interview", "offer"):
        assert client.post(f"/hiring/applications/{a['id']}/status", headers=riya, json={"status": st, "note": "private", "messageToCandidate": "hi"}).status_code == 200
    mine = client.get("/hiring/me/applications", headers=u1).json()["items"][0]
    assert mine["status"] == "offer" and all("privateNote" not in h and "by" not in h for h in mine["history"])
    assert client.post(f"/hiring/applications/{a['id']}/status", headers=u1, json={"status": "hired"}).status_code == 404   # candidate can't move it
    d = client.get("/hiring/employer/dashboard", headers=riya).json()
    assert d["totals"]["offer"] == 1 and d["openJobs"] == 1 and d["medianFirstResponseHours"] is not None
    assert client.post(f"/hiring/applications/{a['id']}/withdraw", headers=u1).json()["status"] == "withdrawn"

def test_reports_pause_and_admin_remove(client, admin, riya):
    verified_employer(client, admin, riya); j = live_job(client, admin, riya)
    for i in (1, 2, 3): client.post(f"/hiring/jobs/{j['id']}/report", headers=login(client, f"u{i}@demo.vibeloop.app"), json={"reason": "fee_asked"})
    assert client.get(f"/hiring/jobs/{j['id']}", headers=riya).json()["status"] == "paused"
    assert client.post(f"/hiring/jobs/{j['id']}/resume", headers=riya).status_code == 409      # waits for review
    assert client.get("/admin/hiring/jobs?status=reported", headers=admin).json()["items"][0]["id"] == j["id"]
    assert client.post(f"/admin/hiring/jobs/{j['id']}/review", headers=admin, json={"decision": "remove", "note": "asked candidates for fees"}).json()["status"] == "removed"

def test_staff_never_reopen_what_the_employer_stopped(client, admin, riya):
    verified_employer(client, admin, riya); j = live_job(client, admin, riya); url = f"/admin/hiring/jobs/{j['id']}/review"; ok = {"decision": "approve", "note": "fine now"}
    for i in (1, 2, 3): client.post(f"/hiring/jobs/{j['id']}/report", headers=login(client, f"u{i}@demo.vibeloop.app"), json={"reason": "other"})
    assert client.post(url, headers=admin, json=ok).json()["status"] == "open"          # paused by reports: staff put it back
    for step in ("pause", "close"):
        assert client.post(f"/hiring/jobs/{j['id']}/{step}", headers=riya).status_code == 200
        assert client.post(url, headers=admin, json=ok).status_code == 409

def test_resume_retention_180_days(client, admin, riya):
    verified_employer(client, admin, riya); j = live_job(client, admin, riya)
    u1 = candidate(client); cv = upload(client, u1, "cv.png", PNG)["url"]
    a = client.post(f"/hiring/jobs/{j['id']}/apply", headers=u1, json={"answers": ["3"], "consent": True, "resumeUrl": cv}).json()
    client.post(f"/hiring/jobs/{j['id']}/close", headers=riya)
    with SessionLocal() as db:
        assert prune_closed(db) == 0                                           # closed just now: kept
        db.get(H.Job, j["id"]).closed_at = M.now_ms() - RESUME_KEEP_MS - 1; db.commit()
        assert prune_closed(db) == 1
        x = db.get(H.Application, a["id"]); assert x.resume_url is None and x.answers == [] and x.pruned and x.status == "applied"

def test_staff_hold_a_job_while_they_check_it(client, admin, riya):
    verified_employer(client, admin, riya); j = live_job(client, admin, riya); u1 = candidate(client)
    say = lambda d: client.post(f"/admin/hiring/jobs/{j['id']}/review", headers=admin, json={"decision": d, "note": "checking a complaint"})  # noqa: E731
    assert say("hold").json()["status"] == "held" and say("hold").status_code == 409
    assert client.get("/hiring/jobs", headers=u1).json()["items"] == [] and client.post(f"/hiring/jobs/{j['id']}/resume", headers=riya).status_code == 409
    assert [x["id"] for x in client.get("/admin/hiring/jobs?status=held", headers=admin).json()["items"]] == [j["id"]]
    assert client.put(f"/hiring/jobs/{j['id']}", headers=riya, json=JOB).status_code == 409 and client.post(f"/hiring/jobs/{j['id']}/close", headers=riya).status_code == 409      # no way out of it for the employer
    with SessionLocal() as db: db.get(H.Job, j["id"]).closed_at = 1; db.commit()      # it was closed once, long ago
    assert say("approve").json()["status"] == "open"
    with SessionLocal() as db: assert db.get(H.Job, j["id"]).closed_at is None
    client.post(f"/hiring/jobs/{j['id']}/pause", headers=riya); assert say("hold").status_code == 409      # the employer paused it: ending a hold would reopen it

def test_company_page(client, admin, riya):
    oid = verified_employer(client, admin, riya); j = live_job(client, admin, riya)
    c = client.get(f"/companies/{oid}", headers=login(client, "u1@demo.vibeloop.app")).json()
    assert c["verified"] and c["registrations"] == {"cin": True, "udyam": False, "gstin": True} and c["openJobs"][0]["id"] == j["id"]
    assert "33ABCDE" not in str(c)                                                    # registration numbers aren't published
    assert client.get("/companies/adv_nope", headers=riya).status_code == 404

def test_erasure_covers_hiring(client, admin, riya):
    """Generic purge (every user-FK table) removes a poster's jobs (applications cascade) and an applicant's applications."""
    from app.routes_trust import purge_user
    verified_employer(client, admin, riya); j = live_job(client, admin, riya)
    u1 = candidate(client)
    a = client.post(f"/hiring/jobs/{j['id']}/apply", headers=u1, json={"answers": ["3"], "consent": True}).json()
    with SessionLocal() as db:
        purge_user(db, db.get(M.User, me(client, u1)["id"]), "test"); db.commit()
        assert db.get(H.Application, a["id"]) is None
        purge_user(db, db.get(M.User, me(client, riya)["id"]), "test"); db.commit()
        assert db.get(H.Job, j["id"]) is None

def test_internships(client, admin, riya):
    verified_employer(client, admin, riya)
    assert client.post("/hiring/jobs", headers=riya, json={**JOB, "jobType": "internship"}).status_code == 400    # needs duration
    j = client.post("/hiring/jobs", headers=riya, json={**JOB, "jobType": "internship", "durationMonths": 6}).json()
    client.post(f"/admin/hiring/jobs/{j['id']}/review", headers=admin, json={"decision": "approve", "note": "ok internship"})
    u1 = candidate(client)
    items = client.get("/hiring/jobs?type=internship", headers=u1).json()["items"]
    assert [x["id"] for x in items] == [j["id"]] and items[0]["durationMonths"] == 6
    assert client.get("/hiring/jobs?type=full_time", headers=u1).json()["items"] == []

def test_the_employer_sees_the_test_results_an_applicant_shows(client, admin, riya):
    from app.assessments import AssessmentAttempt
    from tests.test_r78_assessments import on
    verified_employer(client, admin, riya); j = live_job(client, admin, riya); u1 = candidate(client); uid = client.get("/me", headers=u1).json()["id"]
    a = client.post(f"/hiring/jobs/{j['id']}/apply", headers=u1, json={"answers": ["3"], "consent": True}).json()["id"]
    with SessionLocal() as db:
        for score, shown in ((80, True), (20, False)): db.add(AssessmentAttempt(user_id=uid, area="logic", level=1, items=[], score=score, shown=shown, expires_at=M.now_ms(), finished_at=M.now_ms()))
        db.commit()
    seen = lambda: [x["score"] for x in client.get(f"/hiring/jobs/{j['id']}/applications", headers=riya).json()["items"][0]["tests"]]  # noqa: E731
    assert seen() == []                                        # the Assessment Centre is OFF
    on(client, admin); assert seen() == [80]                   # never the one they keep private
    client.post(f"/hiring/applications/{a}/withdraw", headers=u1); assert seen() == []
