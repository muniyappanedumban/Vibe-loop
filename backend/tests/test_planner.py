from app import planner as P, catalog10k as C
from app.db import SessionLocal

def test_calendar_tasks_timers(client, riya, admin):
    t0 = P.now_ms()
    e = client.post("/me/planner/events", json={"title": "Chai meetup", "at": t0 + 600000, "alertMin": 15, "location": "Coimbatore", "guests": ["u1"], "countdown": True}, headers=riya).json()
    assert e["guests"] == ["u1"]
    assert client.post("/me/planner/events", json={"title": "Amma", "kind": "birthday", "at": t0}, headers=riya).json()["yearly"] is True
    ev = client.get("/me/planner/events", headers=riya).json()["items"]; assert len(ev) == 2 and any(x["countdownMs"] for x in ev)
    ics = client.get("/me/planner/events.ics", headers=riya); assert "BEGIN:VEVENT" in ics.text and "LOCATION:Coimbatore" in ics.text
    tp = client.post("/me/planner/templates", json={"name": "Trip", "items": ["Tickets", "Charger"]}, headers=riya).json()
    tk = client.post("/me/planner/tasks", json={"title": "Pack", "templateId": tp["id"], "due": t0, "repeat": "daily", "priority": "high", "remindAt": t0 - 1}, headers=riya).json()
    assert [c["text"] for c in tk["checklist"]] == ["Tickets", "Charger"]
    db = SessionLocal()
    try: assert P.remind_due(db) >= 2  # task reminder + event alert (10 min away, alert 15 min before)
    finally: db.close()
    r = client.patch(f"/me/planner/tasks/usr_riya/{tk['id']}", json={"done": True, "note": "all set"}, headers=riya).json()
    assert r["done"] and r["note"] == "all set"
    items = client.get("/me/planner/tasks", headers=riya).json()["items"]
    assert any(not x["done"] and x["due"] == t0 + 86400000 for x in items)  # recurring rolled
    assert client.get("/me/planner/tasks?q=charger", headers=riya).json()["items"]
    for x in items: assert client.delete(f"/me/planner/tasks/{x['id']}", headers=riya).status_code == 200
    assert client.get("/me/planner/tasks", headers=riya).json()["items"] == [] and client.delete(f"/me/planner/tasks/{tk['id']}", headers=riya).status_code == 404
    client.post("/me/planner/timers", json={"kind": "focus", "minutes": 25, "sound": "rain"}, headers=riya)
    client.put("/me/planner/goal", json={"dailyMin": 20}, headers=riya)
    w = client.get("/me/planner/weekly", headers=riya).json(); assert w["totalMin"] == 25 and w["daysMetGoal"] == 1
    # admin turns Tasks module section "Personal task" off everywhere -> server refuses
    client.put("/admin/catalog10k/switch", json={"changes": [{"key": "M036.A01", "app": "global", "on": False}]}, headers=admin)
    r = client.get("/me/planner/tasks", headers=riya); assert r.status_code == 403
    assert r.json()["detail"] == "This part is turned off right now." and r.headers["X-Catalogue-Entry"] == "03501"      # people read no number of ours
    from app.error_codes import code_for; assert code_for(403, r.json()["detail"]) == "feature_off"
    assert client.post("/me/planner/events", json={"title": "x", "at": 1, "kind": "nope"}, headers=riya).status_code == 400

def test_a_task_is_removed_for_everybody_and_only_by_its_owner(client, riya):
    from tests.conftest import login
    u1 = login(client, "u1@demo.vibeloop.app"); new = lambda: client.post("/me/planner/tasks", json={"title": "Buy milk", "shared": ["u1"]}, headers=riya).json()["id"]  # noqa: E731
    t = new(); assert client.post(f"/me/planner/invites/usr_riya/{t}", json={"accept": True}, headers=u1).status_code == 200
    assert client.delete(f"/me/planner/tasks/{t}", headers=u1).status_code == 404
    assert client.delete(f"/me/planner/tasks/{t}", headers=riya).status_code == 200 and client.delete(f"/me/planner/tasks/{t}", headers=riya).status_code == 404
    assert not [x for h in (riya, u1) for x in client.get("/me/planner/tasks", headers=h).json()["items"] if x["title"] == "Buy milk"]
    with SessionLocal() as db: assert not [x for x in P.SI.refs(db, P.IN, "u1") if x.get("id") == t]
