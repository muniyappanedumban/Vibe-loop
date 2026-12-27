"""IT Rules 2021 grievance redressal on Speak Up: SLA timers, overdue queue, public Grievance Officer endpoint."""
from app.db import SessionLocal
from app import models as M
from app.routes_speakup import HOUR

def _age(tid: str, hours: float):
    """Pretend a ticket was filed `hours` ago (shifts created-at and its first history entry)."""
    db = SessionLocal(); t = db.get(M.Ticket, tid); shift = int(hours * HOUR)
    t.at -= shift; t.history = [{**t.history[0], "at": t.history[0]["at"] - shift}, *t.history[1:]]; db.commit(); db.close()

def test_grievance_sla_windows(client, riya):
    g = client.post("/speakup", headers=riya, json={"category": "grievance", "details": "My post was removed without reason"}).json()
    s = g["sla"]; assert s["windowHours"] == 7 * 24 and s["ackDueAt"] - s["resolveDueAt"] == 24 * HOUR - 7 * 24 * HOUR
    assert s["ackAt"] is None and not s["ackOverdue"] and not s["resolveOverdue"] and "sos" not in g and g["priority"] == "normal"
    ii = client.post("/speakup", headers=riya, json={"category": "intimate_imagery", "targetType": "post", "targetId": "p5", "details": "morphed photo of me"}).json()
    assert ii["priority"] == "urgent" and ii["sla"]["windowHours"] == 2 and "sos" not in ii  # urgent, but SOS only when asked for
    rm = client.post("/speakup", headers=riya, json={"category": "harassment", "targetType": "post", "targetId": "p5", "details": "abusive"}).json()
    assert rm["sla"]["windowHours"] == 36
    gen = client.post("/speakup", headers=riya, json={"category": "harassment", "details": "general"}).json()
    assert gen["sla"]["windowHours"] == 7 * 24  # no target → not a removal request
    assert client.get("/speakup/mine", headers=riya).json()[0]["sla"]["windowHours"] in (24, 36, 168)

def test_overdue_queue_and_ack(client, admin, riya):
    t = client.post("/speakup", headers=riya, json={"category": "grievance", "details": "No reply to my appeal"}).json()
    q = client.get("/admin/speakup?overdue=true", headers=admin).json()
    assert t["id"] not in [x["id"] for x in q["items"]]
    _age(t["id"], 25)  # past the 24h acknowledgement window
    q = client.get("/admin/speakup?overdue=true", headers=admin).json()
    item = next(x for x in q["items"] if x["id"] == t["id"])
    assert item["sla"]["ackOverdue"] and not item["sla"]["resolveOverdue"] and q["overdue"] >= 1
    assert client.get("/admin/speakup", headers=admin).json()["items"][0]["sla"]["ackOverdue"] in (True, False)
    r = client.patch(f"/admin/speakup/{t['id']}", headers=admin, json={"status": "reviewing", "note": "on it"}).json()
    assert r["sla"]["ackAt"] and r["sla"]["ackOverdue"]  # acknowledged, but late — stays on record
    _age(t["id"], 15 * 24)
    assert client.get(f"/admin/speakup/{t['id']}", headers=admin).json()["sla"]["resolveOverdue"]
    r = client.patch(f"/admin/speakup/{t['id']}", headers=admin, json={"status": "closed", "message": "Resolved"}).json()
    assert r["sla"]["resolvedAt"] and t["id"] not in [x["id"] for x in client.get("/admin/speakup?overdue=true", headers=admin).json()["items"]]
    assert client.get("/admin/speakup?overdue=true", headers=riya).status_code == 403

def test_grievance_officer_page(client, admin):
    r = client.get("/speakup/grievance-officer").json()  # public, no sign-in
    assert r["configured"] is False and r["ackHours"] == 24 and r["resolveDays"] == 7 and r["removalHours"] == 36 and r["intimateImageryHours"] == 2 == r["impersonationHours"]
    body = {"slug": "grievance-officer", "module": "both", "kind": "page", "title": "Grievance Officer", "summary": "Who handles complaints",
            "body": "Write to our Grievance Officer.", "itemsKind": "contacts", "items": [{"label": "Email", "value": "grievance@example.com", "type": "email"}]}
    assert client.post("/admin/pages", headers=admin, json=body).status_code in (200, 201)
    assert client.get("/speakup/grievance-officer").json()["configured"] is False  # drafts stay private
    assert client.post("/admin/pages/grievance-officer/publish", headers=admin, json={"published": True}).status_code == 200
    r = client.get("/speakup/grievance-officer").json()
    assert r["configured"] is True and r["contacts"][0]["value"] == "grievance@example.com"


def test_every_time_the_website_promises_is_the_servers_own():
    """landing/src/pages/Legal.tsx: 7 days, 36 hours for urgent removals, 2 hours for intimate images and impersonation."""
    from app.routes_speakup import HOUR, resolve_window
    w = lambda cat, on="post": resolve_window(M.Ticket(category=cat, target_type=on)) // HOUR  # noqa: E731
    assert (w("other", "none"), w("harassment"), w("intimate_imagery"), w("impersonation"), w("impersonation", "none")) == (168, 36, 2, 2, 2)


def test_impersonation_is_urgent_and_never_refused_for_the_days_limit(client, riya, monkeypatch):
    from app import config
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["limits"], "speakupPerDay", 1)
    say = lambda cat: client.post("/speakup", headers=riya, json={"category": cat, "details": "Somebody uses my name and pictures"})  # noqa: E731
    r = say("impersonation"); assert r.status_code == 200 and r.json()["priority"] == "urgent" and "sos" not in r.json()
    assert say("harassment").status_code == 429 and say("impersonation").status_code == 200

def test_the_report_cuts_months_in_india(client, admin, riya):
    """00:30 in India on 1 January is still 31 December in UTC: that complaint belongs to January, and to the new half-year."""
    import datetime as dt
    from app.transparency import _span
    at = lambda *x: int(dt.datetime(*x, tzinfo=dt.timezone(dt.timedelta(hours=5, minutes=30))).timestamp() * 1000)   # noqa: E731
    ids = [client.post("/speakup", headers=riya, json={"category": "grievance", "details": f"Year change {i}"}).json()["id"] for i in range(2)]
    with SessionLocal() as db:
        for i, t in zip(ids, (at(2025, 12, 31, 23, 30), at(2026, 1, 1, 0, 30))): db.get(M.Ticket, i).at = t
        db.commit()
    for month in ("2025-12", "2026-01"): assert client.get(f"/admin/speakup/report?month={month}", headers=admin).json()["byCategory"]["grievance"]["received"] == 1, month
    assert _span("2025-H2")[1] == _span("2026-H1")[0] == at(2026, 1, 1)
