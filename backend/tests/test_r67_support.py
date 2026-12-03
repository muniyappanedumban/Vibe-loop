"""R67 part 2: the owner's status names on the ONE ticket system, checked transitions, reply templates (on/off, language, placeholders,
versions), a reasons list, and the Speak Up SLA + assignment shown for support tickets."""


def a_ticket(client, riya):
    r = client.post("/support/tickets", headers=riya, json={"module": "glow", "category": "technical", "subject": "App crashes on open", "details": "It closes at once"})
    assert r.status_code == 200, r.text; return r.json()["id"]


def test_names_and_transitions(client, riya, admin):
    tid = a_ticket(client, riya)
    v = client.get(f"/admin/support/tickets/{tid}/view", headers=admin).json(); assert v["statusLabel"] == "New" and "sla" in v and "assignee" in v
    assert client.post(f"/admin/support/tickets/{tid}/set", headers=admin, json={"status": "Waiting admin"}).json()["status"] == "internal"
    assert client.post(f"/admin/support/tickets/{tid}/set", headers=admin, json={"status": "Resolved"}).json()["statusLabel"] == "Resolved"
    assert client.post(f"/admin/support/tickets/{tid}/set", headers=admin, json={"status": "New"}).status_code == 409    # never back to New
    assert client.post(f"/admin/support/tickets/{tid}/set", headers=admin, json={"status": "whatever"}).status_code == 422
    assert client.get(f"/support/tickets/{tid}", headers=riya).json()["statusLabel"] == "Resolved"


def test_templates_placeholders_switch_and_versions(client, riya, admin):
    tid = a_ticket(client, riya)
    items = [{"id": "hello", "title": "Hello", "text": "Hi {name}, about {ticket}: {agent} here.", "texts": {"ta": "வணக்கம் {name}"}},
             {"id": "old", "title": "Old", "text": "Old reply", "on": False}]
    assert client.put("/admin/speakup/canned", headers=admin, json=items).status_code == 200
    r = client.post(f"/admin/support/tickets/{tid}/reply", headers=admin, json={"cannedId": "hello"}).json()
    msg = [m for m in r["conversation"] if m.get("from") == "staff"][-1]["text"]
    assert "{name}" not in msg and "{ticket}" not in msg and r["ticket"] in msg
    assert client.post(f"/admin/support/tickets/{tid}/reply", headers=admin, json={"cannedId": "old"}).status_code == 409
    client.put("/admin/speakup/canned", headers=admin, json=items[:1])
    from app.db import SessionLocal
    from app import models as M
    with SessionLocal() as db: v = db.get(M.KV, ("support", "canned")).value; assert v["version"] == 2 and v["history"][0]["items"]


def test_reasons(client, riya, admin):
    tid = a_ticket(client, riya)
    assert client.put("/admin/support/reasons", headers=admin, json=[{"id": "bug", "label": "App bug"}]).status_code == 200
    assert client.post(f"/admin/support/tickets/{tid}/reply", headers=admin, json={"text": "Looking", "reasonId": "nope"}).status_code == 400
    assert client.post(f"/admin/support/tickets/{tid}/reply", headers=admin, json={"text": "Looking", "reasonId": "bug"}).status_code == 200
    assert client.put("/admin/support/reasons", headers=riya, json=[]).status_code == 403
