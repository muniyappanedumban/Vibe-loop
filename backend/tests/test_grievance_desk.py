import datetime as dt
from app.db import SessionLocal
from app import models as M
from tests.test_grievance import _age
from tests.conftest import login


def test_assign_queue_report_canned(client, admin, riya):
    t = client.post("/speakup", headers=riya, json={"category": "grievance", "details": "No reply to my appeal"}).json()
    me = client.get("/me", headers=admin).json()["handle"]
    assert client.post(f"/admin/speakup/{t['id']}/assign", json={"handle": "riya"}, headers=admin).status_code == 400  # not staff
    assert client.post(f"/admin/speakup/{t['id']}/assign", json={"handle": me}, headers=admin).json()["assignee"] == me
    q = client.get("/admin/speakup/queue?mine=true", headers=admin).json()
    item = next(x for x in q if x["id"] == t["id"]); assert item["assignee"] == me and item["sla"]["ackAt"] is None  # assigning ≠ acknowledging
    _age(t["id"], 25)
    assert t["id"] in [x["id"] for x in client.get("/admin/speakup/queue?overdue=true", headers=admin).json()]
    client.patch(f"/admin/speakup/{t['id']}", headers=admin, json={"status": "closed", "message": "Resolved"})
    month = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m")
    r = client.get(f"/admin/speakup/report?month={month}", headers=admin).json()
    g = r["byCategory"]["grievance"]; assert g["received"] >= 1 and g["resolved"] >= 1 and r["totals"]["received"] >= 1
    csv = client.get(f"/admin/speakup/report?month={month}&format=csv", headers=admin)
    assert csv.status_code == 200 and csv.text.startswith("category,received") and "TOTAL" in csv.text
    assert client.put("/admin/speakup/canned", json=[{"id": "ack", "title": "Ack", "text": "We got it"}] * 2, headers=admin).status_code == 400
    assert client.put("/admin/speakup/canned", json=[{"id": "ack", "title": "Ack", "text": "We got it"}], headers=admin).status_code == 200
    assert client.get("/admin/speakup/canned", headers=admin).json()[0]["id"] == "ack"
    db = SessionLocal(); acts = {a.action for a in db.query(M.Audit).filter(M.Audit.action.like("speakup.%"))}; db.close()
    assert {"speakup.assign", "speakup.report", "speakup.canned"} <= acts

def test_rbac(client, admin, riya):
    db = SessionLocal(); u = db.get(M.User, "u5"); u.role = "marketing_admin"; db.commit(); email = u.email; db.close()
    h = login(client, email)
    for path in ("/admin/speakup/queue", "/admin/speakup/report?month=2026-11", "/admin/speakup/canned"):
        assert client.get(path, headers=h).status_code == 403
        assert client.get(path, headers=riya).status_code == 403
