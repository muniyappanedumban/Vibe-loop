"""R90 (vibeloop8) jobs + credits over HTTP. Needs a database. Switch keys: features.jobs, features.credits (both OFF by default)."""
import time
import pytest
from tests.conftest import login
from app.db import SessionLocal
from app import models as M
pytestmark = pytest.mark.usefixtures("dated")   # jobs and credits are for known adults

def u(c, id): return login(c, f"{id}@demo.vibeloop.app")
def cfg(c, admin, **f): r = c.put("/admin/config/base", headers=admin, json={"features": f}); assert r.status_code == 200, r.text


def test_off_by_default_and_404(client, riya):
    for m, p in (("get", "/jobs"), ("post", "/jobs"), ("get", "/me/credits")):
        assert getattr(client, m)(p, headers=riya, **({"json": {"title": "Cook"}} if m == "post" else {})).status_code == 404


def test_post_apply_review_interview_withdraw(client, riya, admin):
    cfg(client, admin, jobs=True); a = u(client, "u1"); b = u(client, "u2")
    j = client.post("/jobs", headers=a, json={"title": "Weekend cook", "district": "TN:dharmapuri", "pay": "per day", "kind": "part", "open": True})
    assert j.status_code == 200, j.text; jid = j.json()["id"]
    assert any(x["id"] == jid for x in client.get("/jobs?district=TN:dharmapuri", headers=b).json()["items"])
    assert client.post(f"/jobs/{jid}/apply", headers=b, json={"note": "call me on 9840000000"}).status_code == 422   # contact goes in contact, not the note
    r = client.post(f"/jobs/{jid}/apply", headers=b, json={"note": "I can cook", "contact": "98400 00000"}); assert r.status_code == 200, r.text
    aid = r.json()["id"]; assert r.json()["contact"] == "98400 00000"
    assert client.post(f"/jobs/{jid}/apply", headers=b, json={}).status_code == 409
    assert client.post(f"/jobs/{jid}/apply", headers=a, json={}).status_code == 400            # own job
    db = SessionLocal()
    try: assert db.get(M.JobApplication, aid).contact_enc.startswith("enc:")                       # encrypted at rest
    finally: db.close()
    assert client.get(f"/jobs/{jid}/applications", headers=b).status_code == 404                 # applicant isn't the poster
    apps = client.get(f"/jobs/{jid}/applications", headers=a).json()["items"]; assert apps[0]["contact"] == "98400 00000"
    third = u(client, "u3")
    assert client.get(f"/jobs/{jid}/applications", headers=third).status_code == 404
    assert client.post(f"/jobs/applications/{aid}/status", headers=b, json={"status": "hired"}).status_code == 404
    at = int(time.time() * 1000) + 86_400_000
    r = client.post(f"/jobs/applications/{aid}/interview", headers=a, json={"at": at}); assert r.status_code == 200, r.text
    assert r.json()["status"] == "interview"
    assert any(n["title"] == "Interview scheduled" and "IST" in n["body"] for n in client.get("/notices?kind=jobs", headers=b).json()["items"])      # it stays after the push is gone
    db = SessionLocal()
    try:
        from app.call_links import link_allows
        assert not link_allows(db, db.get(M.User, "u2"), db.get(M.User, "u1"))                  # not yet: opens 15 min before
    finally: db.close()
    assert client.post(f"/jobs/applications/{aid}/withdraw", headers=b).json()["status"] == "withdrawn"
    db = SessionLocal()
    try: a_ = db.get(M.JobApplication, aid); assert a_.contact_enc is None and a_.call_link_id is None
    finally: db.close()


def test_closed_and_draft_jobs_are_hidden(client, riya, admin):
    cfg(client, admin, jobs=True); a = u(client, "u1"); b = u(client, "u2")
    jid = client.post("/jobs", headers=a, json={"title": "Draft job"}).json()["id"]
    assert client.get(f"/jobs/{jid}", headers=b).status_code == 404 and client.get(f"/jobs/{jid}", headers=a).status_code == 200
    client.patch(f"/jobs/{jid}", headers=a, json={"status": "open"}); assert client.get(f"/jobs/{jid}", headers=b).status_code == 200
    client.patch(f"/jobs/{jid}", headers=a, json={"status": "closed"}); assert client.get(f"/jobs/{jid}", headers=b).status_code == 404


def test_credits_points_only_and_never_below_zero(client, riya, admin):
    cfg(client, admin, credits=True)
    me = client.get("/me/credits", headers=riya).json(); assert me["isMoney"] is False and me["balance"] == 0
    uid = client.get("/me", headers=riya).json()["id"]
    assert client.post("/admin/credits/grant", headers=riya, json={"userId": uid, "amount": 5, "reason": "thanks", "requestId": "req-riya-0001"}).status_code in (401, 403)
    r = client.post("/admin/credits/grant", headers=admin, json={"userId": uid, "amount": 50, "reason": "welcome", "requestId": "req-welc-0001"}); assert r.status_code == 200, r.text
    assert r.json()["balance"] == 50
    assert client.post("/admin/credits/grant", headers=admin, json={"userId": uid, "amount": -60, "reason": "fix", "requestId": "req-fix-00001"}).status_code == 409
    assert client.get("/me/credits", headers=riya).json()["balance"] == 50
    cfg(client, admin, credits=False)
    assert client.post("/admin/credits/grant", headers=admin, json={"userId": uid, "amount": 1, "reason": "while off", "requestId": "req-off-00001"}).status_code == 404


def test_two_jobs_one_applicant_keep_their_own_interview(client, riya, admin):
    """vibeloop2 MED: one grant row per (poster, applicant); a second live interview is refused, and ending one never removes the other's."""
    cfg(client, admin, jobs=True); a = u(client, "u1"); b = u(client, "u2")
    j1, j2 = (client.post("/jobs", headers=a, json={"title": t, "open": True}).json()["id"] for t in ("Cook", "Driver"))
    a1 = client.post(f"/jobs/{j1}/apply", headers=b, json={}).json()["id"]; a2 = client.post(f"/jobs/{j2}/apply", headers=b, json={}).json()["id"]
    at = int(time.time() * 1000) + 86_400_000
    assert client.post(f"/jobs/applications/{a1}/interview", headers=a, json={"at": at}).status_code == 200
    assert client.post(f"/jobs/applications/{a2}/interview", headers=a, json={"at": at + 3_600_000}).status_code == 409
    assert client.post(f"/jobs/applications/{a2}/withdraw", headers=b).status_code == 200      # a2 never held the grant
    db = SessionLocal()
    try: assert (db.get(M.KV, ("calllink", "grant:u1:u2")).value or {}).get("job") == a1             # a1's grant survives
    finally: db.close()


def test_moderator_hold_and_text_checks(client, riya, admin):
    cfg(client, admin, jobs=True); a = u(client, "u1"); b = u(client, "u2")
    assert client.post("/jobs", headers=a, json={"title": "Easy money, call 9840000000"}).status_code == 422
    jid = client.post("/jobs", headers=a, json={"title": "Tailor", "open": True}).json()["id"]
    assert client.post(f"/admin/jobs/{jid}/hold", headers=a, json={"hold": True, "reason": "scam"}).status_code in (401, 403)
    assert client.post(f"/admin/jobs/{jid}/hold", headers=admin, json={"hold": True, "reason": "reported"}).json()["status"] == "held"
    assert client.get(f"/jobs/{jid}", headers=b).status_code == 404
    assert client.patch(f"/jobs/{jid}", headers=a, json={"status": "open"}).status_code == 409


def test_credit_grants_no_self_and_once_per_click(client, admin, riya):
    cfg(client, admin, credits=True)
    me_admin = client.get("/me", headers=admin).json()["id"]; uid = client.get("/me", headers=riya).json()["id"]
    assert client.post("/admin/credits/grant", headers=admin, json={"userId": me_admin, "amount": 5, "reason": "self", "requestId": "req-self-1"}).status_code == 403
    body = {"userId": uid, "amount": 7, "reason": "thanks", "requestId": "req-dbl-0001"}
    assert client.post("/admin/credits/grant", headers=admin, json=body).json()["balance"] == 7
    again = client.post("/admin/credits/grant", headers=admin, json=body).json(); assert again["balance"] == 7 and again["repeat"]
    r = client.put("/admin/config/base", headers=admin, json={"features": {"credits": True}, "limits": {"creditsMaxBalance": 10}}); assert r.status_code == 200, r.text   # PUT replaces the base layer
    assert client.post("/admin/credits/grant", headers=admin, json={**body, "requestId": "req-cap-0001", "amount": 5}).status_code == 409


def test_credit_grant_policy_adults_active_not_restricted(client, admin, riya):
    """vibeloop1 4 Dec: only confirmed adults, active, not restricted; never restricted, suspended, leaving or erased."""
    cfg(client, admin, credits=True)
    def grant(uid, rid): return client.post("/admin/credits/grant", headers=admin, json={"userId": uid, "amount": 5, "reason": "policy", "requestId": rid})
    assert grant("u1", "req-pol-adult1").status_code == 200                                   # dated adult
    db = SessionLocal()
    try:
        x = db.get(M.User, "u2"); x.profile = {**(x.profile or {}), "birthDate": None}; db.commit()     # no confirmed age
        y = db.get(M.User, "u3"); y.settings = {**(y.settings or {}), "restrictedUntil": M.now_ms() + 3_600_000}; db.commit()
        z = db.get(M.User, "u4"); z.suspended = True; db.commit()
        w = db.get(M.User, "u6"); w.settings = {**(w.settings or {}), "deleteAt": M.now_ms() + 86_400_000}; db.commit()  # leaving
    finally: db.close()
    for uid in ("u2", "u3", "u4", "u6"): assert grant(uid, f"req-pol-{uid}-x").status_code == 409, uid
    assert client.post("/admin/credits/grant", headers=admin, json={"userId": "u1", "amount": -5, "reason": "fix", "requestId": "req-pol-down1"}).status_code == 200   # a correction down still works


def test_admin_hold_refuses_members_before_the_switch(client, riya, admin):
    """FULL r213: a staff route answers a member 401/403 first, whether jobs is on or off; the OFF 404 is for member routes only."""
    r = client.post("/admin/jobs/job_x/hold", headers=riya, json={"hold": True, "reason": "test hold"})
    assert r.status_code in (401, 403), r.status_code
    assert client.post("/admin/jobs/job_x/hold", headers=admin, json={"hold": True, "reason": "test hold"}).status_code == 404   # staff: no such job


def test_lists_name_the_job_and_the_applicant_also_after_it_closes(client, riya, admin):
    """vibeloop4/vibeloop3: an applicant with an interview lost the job's name and whom to call once the employer closed the post."""
    cfg(client, admin, jobs=True); a, b = u(client, "u1"), u(client, "u2")
    jid = client.post("/jobs", headers=a, json={"title": "Night guard", "district": " Dharmapuri ", "open": True}).json()["id"]
    assert jid in [x["id"] for x in client.get("/jobs?district=dharmapuri", headers=b).json()["items"]]
    assert client.post(f"/jobs/{jid}/apply", headers=b, json={"note": "I can start on Monday"}).status_code == 200
    me = client.get("/me", headers=b).json()
    it = client.get(f"/jobs/{jid}/applications", headers=a).json()["items"][0]
    assert (it["applicantName"], it["applicantHandle"]) == (me["name"], me["handle"])
    assert client.patch(f"/jobs/{jid}", headers=a, json={"status": "closed"}).status_code == 200 and client.get(f"/jobs/{jid}", headers=b).status_code == 404
    mine = next(x for x in client.get("/jobs/applied", headers=b).json()["items"] if x["jobId"] == jid)
    assert mine["jobTitle"] == "Night guard" and mine["ownerId"] == client.get("/me", headers=a).json()["id"]
    client.post(f"/users/{mine['ownerId']}/block", headers=b)
    with __import__("app.db", fromlist=["SessionLocal"]).SessionLocal() as db:
        from app import models as M
        if not db.get(M.Edge, ("u2", "block", "u1")): db.add(M.Edge(user_id="u2", kind="block", target="u1")); db.commit()
    assert next(x for x in client.get("/jobs/applied", headers=b).json()["items"] if x["jobId"] == jid)["ownerId"] is None


def test_without_a_date_of_birth_one_can_still_close_ones_own_job(client, admin):
    cfg(client, admin, jobs=True); a = u(client, "u1"); j = client.post("/jobs", headers=a, json={"title": "Weekend cook", "open": True}).json()["id"]
    with SessionLocal() as db: x = db.get(M.User, "u1"); x.profile = {**x.profile, "birthDate": None}; db.commit()
    assert client.patch(f"/jobs/{j}", headers=a, json={"status": "closed", "title": "Other"}).status_code == 403
    assert client.patch(f"/jobs/{j}", headers=a, json={"status": "closed"}).json()["status"] == "closed"
    assert client.patch(f"/jobs/{j}", headers=a, json={"status": "open"}).status_code == 403
