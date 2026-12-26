"""R192 RAJI lead replies: off by default; a draft only for answers that arrive after the owner's own switch; sent only on the owner's tap,
through the chat door; never to a disputed lead; the admin's daily cap holds."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.test_lead_forms import person, setup

pytestmark = pytest.mark.usefixtures("dated")


@pytest.fixture()
def on(client, admin, monkeypatch):
    from app import config, rji_models
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setattr(rji_models, "generate", lambda *a, **k: None)
    def _on(**f): assert client.put("/admin/config/base", headers=admin, json={"features": {"rji": True, "rjiAutomation": True, "rjiMessaging": True, "leadForms": True, "rjiLeads": True, **f}}).status_code == 200
    return _on

def answer(client, code, who, name):
    assert client.post(f"/f/{code['web']}", json={"values": {"name": name, "phone": "98765 43210", "guests": "40"}, "consent": True}, headers=person(who)).json()["submitted"]

def run():
    from app.rji_leads import run_leads
    with SessionLocal() as db: return run_leads(db)

def msgs():
    with SessionLocal() as db: return db.query(M.ChatMsg).count()


def test_off_by_default_then_own_switch_then_draft_and_tap(client, admin, riya, on):
    f, code = setup(client, admin, riya)
    assert client.get("/rji/leads", headers=riya).status_code == 404          # admin switch off
    on(); r0 = client.get("/rji/leads", headers=riya).json(); assert r0["me"]["on"] is False and r0["spend"]["leads"] == 0 and r0["spend"]["spentPaise"] == 0
    answer(client, code, "rl_old", "Old Lead"); assert run() == 0             # own switch off: nothing
    client.put("/rji/leads", headers=riya, json={"on": True, "text": "We reply within an hour."})
    assert run() == 0                                                          # the answer from before the switch is left alone
    answer(client, code, "rl_new", "Asha Rao"); base = msgs()
    assert run() == 1 and run() == 0 and msgs() == base                        # one draft, once, nothing sent
    it = [x for x in client.get("/rji/inbox", headers=riya).json()["items"] if x["kind"] == "lead"]
    assert len(it) == 1 and it[0]["source"] == "template" and "rl_new" in it[0]["draft"] and "We reply within an hour." in it[0]["draft"] and "98765" not in it[0]["draft"]
    client.put("/rji/settings", headers=riya, json={"switches": {"autoReply": True, "messaging": True}})
    r = client.post(f"/rji/inbox/{it[0]['id']}/send", headers=riya); assert r.status_code == 200, r.text
    assert r.json()["status"] == "sent" and r.json()["convId"] and msgs() == base + 1
    assert client.get("/rji/leads", headers=riya).json()["draftsToday"] == 1


def test_disputed_lead_is_not_written_to_and_own_off_wins(client, admin, riya, on):
    f, code = setup(client, admin, riya); on()
    client.put("/rji/leads", headers=riya, json={"on": True}); client.put("/rji/settings", headers=riya, json={"switches": {"autoReply": True, "messaging": True}})
    answer(client, code, "rl_d1", "Dev"); assert run() == 1
    it = [x for x in client.get("/rji/inbox", headers=riya).json()["items"] if x["kind"] == "lead"][-1]
    from app.routes_leadforms import LeadResponse
    with SessionLocal() as db: db.get(LeadResponse, it["respId"]).status = "disputed"; db.commit()
    assert client.post(f"/rji/inbox/{it['id']}/send", headers=riya).status_code == 409
    with SessionLocal() as db: db.get(LeadResponse, it["respId"]).status = "new"; db.commit()
    client.put("/rji/leads", headers=riya, json={"on": False})
    assert client.post(f"/rji/inbox/{it['id']}/send", headers=riya).status_code == 403
    answer(client, code, "rl_d2", "Esha"); assert run() == 0


def test_admin_daily_cap(client, admin, riya, on):
    f, code = setup(client, admin, riya); on()
    assert client.put("/admin/rji/leads", headers=admin, json={"perDay": 1}).json()["settings"]["perDay"] == 1
    client.put("/rji/leads", headers=riya, json={"on": True})
    answer(client, code, "rl_c1", "One"); answer(client, code, "rl_c2", "Two")
    assert run() == 1 and run() == 0
    assert client.get("/admin/rji/leads", headers=admin).json()["people"] >= 1
    assert client.put("/admin/rji/leads", headers=riya, json={"perDay": 5}).status_code in (401, 403)
