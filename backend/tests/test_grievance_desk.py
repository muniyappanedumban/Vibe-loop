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
    with SessionLocal() as db: month = dt.datetime.fromtimestamp(db.get(M.Ticket, t["id"]).at / 1000, dt.timezone.utc).strftime("%Y-%m")   # the month it now stands in: aged 25 days, early in a month that is the month before
    r = client.get(f"/admin/speakup/report?month={month}", headers=admin).json()
    g = r["byCategory"]["grievance"]; assert g["received"] >= 1 and g["resolved"] >= 1 and r["totals"]["received"] >= 1
    csv = client.get(f"/admin/speakup/report?month={month}&format=csv", headers=admin)
    assert csv.status_code == 200 and csv.text.startswith("category,received") and "TOTAL" in csv.text
    assert client.put("/admin/speakup/canned", json=[{"id": "ack", "title": "Ack", "text": "We got it"}] * 2, headers=admin).status_code == 400
    assert client.put("/admin/speakup/canned", json=[{"id": "ack", "title": "Ack", "text": "We got it"}], headers=admin).status_code == 200
    assert client.get("/admin/speakup/canned", headers=admin).json()[0]["id"] == "ack"
    db = SessionLocal(); acts = {a.action for a in db.query(M.Audit).filter(M.Audit.action.like("speakup.%"))}; db.close()
    assert {"speakup.assign", "speakup.report", "speakup.canned"} <= acts

def test_template_versions(client, admin):
    put = lambda text, **q: client.put("/admin/speakup/canned", params=q, json=[{"id": "ack", "title": "Ack", "text": text}], headers=admin).status_code  # noqa: E731
    see = lambda: client.get("/admin/speakup/canned/history", headers=admin).json()  # noqa: E731
    assert put("first") == 200; n = see()["version"]
    assert put("second", was=n) == 200 and put("late", was=n) == 409                          # somebody saved in between
    h = see(); assert (h["version"], h["current"][0]["text"], h["earlier"][0]["version"], h["earlier"][0]["items"][0]["text"]) == (n + 1, "second", n, "first")

def test_rbac(client, admin, riya):
    db = SessionLocal(); u = db.get(M.User, "u5"); u.role = "marketing_admin"; db.commit(); email = u.email; db.close()
    h = login(client, email)
    for path in ("/admin/speakup/queue", "/admin/speakup/report?month=2026-11", "/admin/speakup/canned"):
        assert client.get(path, headers=h).status_code == 403
        assert client.get(path, headers=riya).status_code == 403


def test_rate_resolved_ticket(client, admin, riya):
    """EM-17-127: the reporter rates a resolved ticket; rating doesn't move SLA timers; only the reporter, only after resolution."""
    t = client.post("/speakup", headers=riya, json={"category": "grievance", "details": "Rating test ticket"}).json()
    assert client.post(f"/speakup/{t['id']}/rate", headers=riya, json={"stars": 5}).status_code == 409
    client.patch(f"/admin/speakup/{t['id']}", headers=admin, json={"status": "closed", "message": "Resolved"})
    before = next(x for x in client.get("/speakup/mine", headers=riya).json() if x["id"] == t["id"])["sla"]
    r = client.post(f"/speakup/{t['id']}/rate", headers=riya, json={"stars": 4, "note": "quick"}).json()
    assert r["rating"]["stars"] == 4 and r["sla"]["ackAt"] == before["ackAt"] and r["sla"]["resolvedAt"] == before["resolvedAt"]
    from tests.test_v2 import u
    assert client.post(f"/speakup/{t['id']}/rate", headers=u(client, "u1"), json={"stars": 1}).status_code == 404


def test_the_half_yearly_report_covers_six_months(client, admin, riya):
    t = client.post("/speakup", headers=riya, json={"category": "grievance", "details": "Half-year report check"}).json()
    with SessionLocal() as db: db.get(M.Ticket, t["id"]).at = int(dt.datetime(2031, 11, 5, tzinfo=dt.timezone.utc).timestamp() * 1000); db.commit()
    n = lambda **q: client.get("/admin/speakup/report", headers=admin, params=q).json()["totals"]["received"]
    assert n(month="2032-04") == 0 and n(month="2032-04", months=6) == 1 and n(month="2032-05", months=6) == 0      # November to April, across a year end
    assert client.get("/admin/speakup/report", headers=admin, params={"month": "2032-04", "months": 7}).status_code == 422
