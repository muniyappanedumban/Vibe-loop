"""Audit B-33: official meetings. Who may host, answers, the new time, attendance, minutes, private feedback, the interview's time, people who leave, the clean-up."""
import pytest
from app import models as M
from app.db import SessionLocal
from app.meetings import KEEP, Meeting, MeetingPerson, tick
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")
H = 3_600_000


def later(h=24): return M.now_ms() + h * H
def u(c, i): return login(c, f"{i}@demo.vibeloop.app")
def start(mid, ms):
    with SessionLocal() as db: db.get(Meeting, mid).starts_at = ms; db.commit()

@pytest.fixture()
def host(client, admin, riya):
    assert client.put("/admin/config/base", headers=admin, json={"features": {"officialMeetings": True, "jobs": True}}).status_code == 200
    with SessionLocal() as db: db.merge(M.KV(ns="acct_mode", key="usr_riya", value={"mode": "professional"})); db.commit()
    return riya

def body(client, *who, **k): return {"kind": "business", "title": "Vendor sync", "agenda": "Prices", "startsAt": later(), "mode": "video", "invite": [client.get("/me", headers=w).json()["handle"] for w in who], **k}


def test_off_by_default(client, riya):
    assert client.get("/meetings", headers=riya).status_code == 404 and client.post("/meetings", headers=riya, json={}).status_code == 404


def test_a_meeting(client, host):
    g, other = u(client, "u1"), u(client, "u2"); b = body(client, g, recording=True)
    assert client.post("/meetings", headers=g, json=body(client, host)).status_code == 403            # a general account
    assert client.post("/meetings", headers=host, json={**b, "startsAt": M.now_ms()}).status_code == 400
    assert client.post("/meetings", headers=host, json={**b, "mode": "in_person"}).status_code == 400
    r = client.post("/meetings", headers=host, json=b); assert r.status_code == 200, r.text
    m = r.json(); url = f"/meetings/{m['id']}"
    assert m["code"].startswith("VLM-") and m["startsIst"].endswith("IST") and (m["status"], m["recordingAllowed"]) == ("scheduled", False)
    assert client.get(url, headers=other).status_code == 404 and client.post(url + "/cancel", headers=g).status_code == 404
    r = client.post(url + "/respond", headers=g, json={"response": "accept", "recordingConsent": True}).json()
    assert (r["status"], r["recordingAllowed"]) == ("confirmed", True) and [x["id"] for x in client.get("/meetings", headers=g).json()["items"]] == [m["id"]]
    r = client.post(url + "/reschedule", headers=host, json={"startsAt": later(48)}).json()
    assert r["status"] == "scheduled" and {p["role"]: p["response"] for p in r["participants"]} == {"host": "accepted", "guest": "pending"}
    assert client.post(url + "/join", headers=g).status_code == 409 and client.post(url + "/minutes", headers=host, json={"minutes": "x"}).status_code == 409
    client.post(url + "/respond", headers=g, json={"response": "accept"}); start(m["id"], M.now_ms() + H // 2)
    with SessionLocal() as db: assert (tick(db)["reminded"], tick(db)["reminded"]) == (1, 0)
    start(m["id"], M.now_ms() - 60_000); assert client.post(url + "/join", headers=g).status_code == 200
    assert client.post(url + "/minutes", headers=host, json={"minutes": "Agreed", "actionItems": [{"text": "Send offer", "due": "2026-12-05"}]}).json()["actionItems"][0]["text"] == "Send offer"
    assert client.post(url + "/feedback", headers=host, json={"userId": "u1", "rating": 4, "recommend": "hire"}).status_code == 409      # not a candidate
    assert client.post(url + "/complete", headers=host).json()["status"] == "completed" and client.post(url + "/cancel", headers=host).status_code == 409


def test_interview_follows_the_job(client, host):
    c = u(client, "u2"); jid = client.post("/jobs", headers=host, json={"title": "Weekend cook", "open": True}).json()["id"]
    aid = client.post(f"/jobs/{jid}/apply", headers=c, json={"note": "I can cook"}).json()["id"]
    b = body(client, kind="interview", title="Cook interview"); assert client.post("/meetings", headers=host, json=b).status_code == 400
    r = client.post("/meetings", headers=host, json={**b, "applicationId": aid}); assert r.status_code == 200, r.text
    mid = r.json()["id"]; url = f"/meetings/{mid}"; t = later(72)
    assert client.post("/meetings", headers=host, json={**b, "applicationId": aid}).status_code == 409
    client.post(f"/jobs/applications/{aid}/interview", headers=host, json={"at": t}); assert client.get(url, headers=c).json()["startsAt"] == t
    t = later(96); assert client.post(url + "/reschedule", headers=host, json={"startsAt": t}).json()["startsAt"] == t
    with SessionLocal() as db: assert db.get(M.JobApplication, aid).interview_at == t
    start(mid, M.now_ms() - 60_000)
    assert client.post(url + "/feedback", headers=host, json={"userId": "u2", "rating": 4, "notes": "good", "recommend": "hire"}).status_code == 200
    assert "feedback" in client.get(url, headers=host).text and "feedback" not in client.get(url, headers=c).text and "applicationId" not in client.get(url, headers=c).json()
    start(mid, M.now_ms() - KEEP - H)
    with SessionLocal() as db: assert tick(db)["pruned"] == 1 and db.get(MeetingPerson, (mid, "u2")).feedback is None
    start(mid, later()); client.post(f"/jobs/applications/{aid}/withdraw", headers=c); assert client.get(url, headers=host).json()["status"] == "cancelled"


def test_blocked_and_leaving_people(client, host):
    a, b = u(client, "u1"), u(client, "u2"); mid = client.post("/meetings", headers=host, json=body(client, a, b)).json()["id"]; url = f"/meetings/{mid}"
    seen = lambda h: {p["userId"] for p in client.get(url, headers=h).json()["participants"]}
    assert seen(a) == {"usr_riya", "u1", "u2"}
    with SessionLocal() as db: db.add(M.Edge(user_id="u1", target="u2", kind="block")); db.commit()
    assert seen(a) == {"usr_riya", "u1"} and seen(b) == {"usr_riya", "u2"} and seen(host) == {"usr_riya", "u1", "u2"}
    with SessionLocal() as db: db.get(M.User, "u2").suspended = True; db.add(M.Edge(user_id="u1", target="usr_riya", kind="block")); db.commit()
    assert seen(host) == {"usr_riya"} and client.get(url, headers=a).status_code == 404 and client.get("/meetings", headers=a).json()["items"] == []      # the host is blocked
    assert client.post("/meetings", headers=host, json=body(client, a)).status_code == 400


def test_an_interview_that_took_place_stays(client, host):
    c = u(client, "u2"); jid = client.post("/jobs", headers=host, json={"title": "Weekend cook", "open": True}).json()["id"]
    aid = client.post(f"/jobs/{jid}/apply", headers=c, json={"note": "I can cook"}).json()["id"]; b = body(client, kind="interview", title="Cook interview", applicationId=aid)
    one = "/meetings/" + client.post("/meetings", headers=host, json=b).json()["id"]; t = M.now_ms() - 60_000; start(one[10:], t)
    assert client.post(one + "/reschedule", headers=host, json={"startsAt": later()}).status_code == client.post(one + "/cancel", headers=host).status_code == 409
    r = client.post("/meetings", headers=host, json={**b, "startsAt": later(48)}); assert r.status_code == 200, r.text      # the second round is a new meeting
    two = "/meetings/" + r.json()["id"]; r = client.get(one, headers=host).json(); assert (r["status"], r["startsAt"]) == ("completed", t)
    start(two[10:], t); assert client.post(f"/jobs/applications/{aid}/status", headers=host, json={"status": "rejected"}).status_code == 200
    assert client.get(two, headers=host).json()["status"] == "completed" and client.post(two + "/minutes", headers=host, json={"minutes": "Notes"}).status_code == 200


def test_who_can_be_invited_and_one_who_declines(client, host):
    a, b = u(client, "u1"), u(client, "u2"); mid = client.post("/meetings", headers=host, json=body(client, a, b)).json()["id"]; url = f"/meetings/{mid}/respond"
    assert client.post(url, headers=a, json={"response": "decline"}).json()["status"] == "scheduled" and client.post(url, headers=b, json={"response": "accept"}).json()["status"] == "confirmed"
    with SessionLocal() as db: x = db.get(M.User, "u1"); x.profile = {**(x.profile or {}), "who_can_message": "nobody"}; db.commit()
    assert client.post("/meetings", headers=host, json=body(client, a)).status_code == 400
