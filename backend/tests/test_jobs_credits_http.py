"""R90 (vibeloop8) jobs + credits over HTTP. Needs a database. Switch keys: features.jobs, features.credits (both OFF by default)."""
import time
from tests.conftest import login
from app.db import SessionLocal
from app import models as M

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
