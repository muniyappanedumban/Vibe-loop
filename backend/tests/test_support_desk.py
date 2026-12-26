"""EM-07 Vibe Desk: support tickets with module/subject/department, routing, conversation (internal notes hidden),
waiting/escalate/reopen/rate, duplicates, merge/link, multilingual canned replies, reports."""
from app.db import SessionLocal
from app import models as M
from tests.conftest import login
from tests.test_hardening import PNG

T = {"module": "glow", "category": "payment", "subject": "Charged twice for my plan", "details": "I paid twice for the same plan this morning."}


def test_create_route_converse_and_privacy(client, admin, riya):
    client.put("/admin/support/departments", headers=admin, json=[{"id": "billing", "name": "Billing"}, {"id": "tech", "name": "Tech"}])
    assert client.put("/admin/support/routing", headers=admin, json=[{"department": "nope"}]).status_code == 400
    client.put("/admin/support/routing", headers=admin, json=[{"department": "billing", "category": "payment"}, {"department": "tech", "keyword": "crash"}])
    voice = client.post("/media", headers=riya, files={"file": ("a.png", PNG, "image/png")}).json()["url"]
    t = client.post("/support/tickets", headers=riya, json={**T, "attachments": [voice]}).json()
    assert t["department"] == "billing" and t["priority"] == "high" and t["subject"] == T["subject"] and t["module"] == "glow"
    other = login(client, "u4@demo.vibeloop.app")
    assert client.get(f"/support/tickets/{t['id']}", headers=other).status_code == 404
    assert [x["ticket"] for x in client.get("/admin/support/queue?department=billing", headers=admin).json()] == [t["ticket"]]
    client.post(f"/admin/support/tickets/{t['id']}/reply", headers=admin, json={"text": "Card issuer contacted", "internal": True})
    client.post(f"/admin/support/tickets/{t['id']}/reply", headers=admin, json={"text": "Please send the payment ids", "waitForUser": True})
    mine = client.get(f"/support/tickets/{t['id']}", headers=riya).json()
    assert mine["status"] == "waiting" and [c["text"] for c in mine["conversation"]] == ["Please send the payment ids"]  # internal note hidden
    assert mine["conversation"][0]["by"] is None  # staff names aren't shown to users
    client.post(f"/support/tickets/{t['id']}/reply", headers=riya, json={"text": "pay_1 and pay_2"})
    assert client.get(f"/support/tickets/{t['id']}", headers=riya).json()["status"] == "reviewing"


def test_escalate_resolve_rate_reopen(client, admin, riya):
    t = client.post("/support/tickets", headers=riya, json=T).json()
    assert client.post(f"/support/tickets/{t['id']}/escalate", headers=riya).status_code == 409  # too early
    with SessionLocal() as db: db.get(M.Ticket, t["id"]).at = M.now_ms() - 3 * 86_400_000; db.commit()
    assert client.post(f"/support/tickets/{t['id']}/escalate", headers=riya).json()["status"] == "escalated"
    assert client.post(f"/support/tickets/{t['id']}/escalate", headers=riya).status_code == 409
    client.post(f"/admin/support/tickets/{t['id']}/set", headers=admin, json={"status": "actioned"})
    with SessionLocal() as db:  # the rating itself comes from Speak Up's /speakup/{id}/rate (#339); same history shape
        x = db.get(M.Ticket, t["id"]); x.history = [*(x.history or []), {"at": M.now_ms(), "rating": 4, "ratingNote": "quick"}]; db.commit()
    assert client.get(f"/support/tickets/{t['id']}", headers=riya).json()["rating"]["stars"] == 4
    assert client.post(f"/support/tickets/{t['id']}/reopen", headers=riya).json()["status"] == "reopened"
    r = client.get("/admin/support/reports?days=7", headers=admin).json()
    assert r["csat"]["average"] == 4.0 and r["tickets"] >= 1


def test_an_answer_after_resolved_brings_the_ticket_back_and_everybody_hears_about_it(client, admin, riya):
    """"Resolved. If it isn't, reply": the answer used to stay in a resolved ticket that no queue shows (26 Dec)."""
    me = client.get("/me", headers=admin).json()["handle"]; t = client.post("/support/tickets", headers=riya, json={**T, "subject": "My plan is missing"}).json()
    notes = lambda uid: _notes(uid, t["ticket"])  # noqa: E731
    with SessionLocal() as db: boss = db.query(M.User).filter(M.User.handle == me).one().id
    client.post(f"/admin/speakup/{t['id']}/assign", json={"handle": me}, headers=admin); assert notes(boss) == []           # taken by the person themselves: nothing to tell
    client.post(f"/admin/support/tickets/{t['id']}/reply", headers=admin, json={"text": "It is there now"})
    said = notes("usr_riya"); assert said == [(f"Support answered you ({t['ticket']})", "It is there now", "SupportTicket", {"id": t["id"]})]      # plain words, and a tap opens the ticket itself
    client.post(f"/admin/support/tickets/{t['id']}/set", headers=admin, json={"status": "actioned"}); assert notes("usr_riya")[-1][0] == f"Your request is solved ({t['ticket']})"
    r = client.post(f"/support/tickets/{t['id']}/reply", headers=riya, json={"text": "It is still missing"}).json()
    assert r["status"] == "reopened" and r["conversation"][-1]["text"] == "It is still missing" and t["id"] in [x["id"] for x in client.get("/admin/support/queue", headers=admin).json()]
    client.post(f"/support/tickets/{t['id']}/reply", headers=riya, json={"text": "And the bill too"})
    assert [n[0] for n in notes(boss)] == [f"A person answered on your ticket ({t['ticket']})"]                               # once, not for every line
    client.post(f"/admin/support/tickets/{t['id']}/reply", headers=admin, json={"text": "Which phone?", "waitForUser": True}); assert notes("usr_riya")[-1][0] == f"Support needs something from you ({t['ticket']})"
    client.post(f"/support/tickets/{t['id']}/reply", headers=riya, json={"text": "A realme"}); assert len(notes(boss)) == 2
    client.post(f"/admin/support/tickets/{t['id']}/set", headers=admin, json={"status": "actioned"})
    with SessionLocal() as db:
        x = db.get(M.Ticket, t["id"]); x.history = [{**h, "at": h["at"] - 30 * 86_400_000} for h in x.history]; db.commit()
    late = client.post(f"/support/tickets/{t['id']}/reply", headers=riya, json={"text": "Again"}); assert late.status_code == 409 and "open a new one" in late.json()["detail"]      # said plainly, not lost


def _notes(uid: str, code: str) -> list:
    with SessionLocal() as db: return [(n.title, n.body, n.route, n.params) for n in db.query(M.Notice).filter(M.Notice.user_id == uid, M.Notice.title.contains(code)).order_by(M.Notice.at, M.Notice.id)]


def test_duplicates_merge_link_and_canned(client, admin, riya):
    a = client.post("/support/tickets", headers=riya, json=T).json()
    b = client.post("/support/tickets", headers=riya, json={**T, "subject": "charged twice for plan", "details": "Same problem again, charged two times."}).json()
    assert b["possibleDuplicateOf"] == a["ticket"]
    m = client.post(f"/admin/support/tickets/{b['id']}/merge", headers=admin, json={"into": a["id"]}).json()
    assert any("Merged" in c["text"] for c in m["conversation"])
    gone = client.get(f"/support/tickets/{b['id']}", headers=riya).json()
    assert gone["status"] == "closed" and gone["mergedInto"] == a["ticket"]
    assert client.post(f"/support/tickets/{b['id']}/reopen", headers=riya).status_code == 409
    other = client.post("/support/tickets", headers=login(client, "u4@demo.vibeloop.app"), json=T).json()
    assert client.post(f"/admin/support/tickets/{other['id']}/merge", headers=admin, json={"into": a["id"]}).status_code == 400  # different people
    assert a["ticket"] in client.post(f"/admin/support/tickets/{other['id']}/link", headers=admin, json={"other": a["id"]}).json()["related"]
    client.put("/admin/speakup/canned", headers=admin, json=[{"id": "thanks", "title": "Thanks", "text": "Thanks for waiting", "texts": {"ta": "காத்திருந்ததற்கு நன்றி"}}])
    r = client.post(f"/admin/support/tickets/{a['id']}/reply", headers=admin, json={"cannedId": "thanks", "lang": "ta"}).json()
    assert r["conversation"][-1]["text"] == "காத்திருந்ததற்கு நன்றி"
    assert client.post(f"/admin/support/tickets/{a['id']}/reply", headers=riya, json={"text": "x"}).status_code == 403


def test_report_as_a_file(client, admin, riya, monkeypatch):
    """R67: OFF by default, staff only, numbers without anybody's words, and the download is audited."""
    url = "/admin/support/reports.csv?days=7"; t = client.post("/support/tickets", headers=riya, json=T).json()
    client.post(f"/admin/support/tickets/{t['id']}/reply", headers=admin, json={"text": "Looking into it"})
    assert client.get(url, headers=riya).status_code == 403 and client.get(url, headers=admin).status_code == 404
    assert client.get("/admin/support/reports?days=7", headers=admin).json()["file"] is False
    assert client.put("/admin/config/base", headers=admin, json={"features": {"supportReportFile": True}}).status_code == 200
    r = client.get(url, headers=admin); lines = r.text.splitlines(); n = client.get("/admin/support/reports?days=7", headers=admin).json()
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv") and lines[0].startswith("part,name,tickets") and n["file"] is True
    assert lines[1].startswith(f"All tickets,,{n['tickets']},") and any(x.startswith("Staff member,") for x in lines)
    assert T["subject"] not in r.text and T["details"] not in r.text
    assert "support.report_export" in client.get("/admin/audit.csv?q=support.report_export", headers=admin).text
    assert n["onlyNewest"] is None and "Only the newest" not in r.text
    from app import support_desk
    client.post("/support/tickets", headers=riya, json={**T, "subject": "Another question"}); monkeypatch.setattr(support_desk, "REPORT_MAX", 1)
    n = client.get("/admin/support/reports?days=7", headers=admin).json()
    assert (n["tickets"], n["onlyNewest"]) == (1, 1) and "Only the newest 1 tickets are counted" in client.get(url, headers=admin).text
