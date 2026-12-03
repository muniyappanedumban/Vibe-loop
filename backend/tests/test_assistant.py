"""EM-09 Saathi: grounded answers, ticket status (own only), hours, handover with consent, secret masking, retention, delete, report."""
from app.db import SessionLocal
from app import models as M
from tests.conftest import login
import pytest


@pytest.fixture(autouse=True)
def chatbot_on(monkeypatch):
    """R44 item 10: Saathi sits under the chatbot master switch (OFF by default); these cases are about Saathi itself."""
    from app import config
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "chatbot", True); monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)


def conv(client, h, **kw): return client.post("/assistant/conversations", headers=h, json=kw).json()
def say(client, h, cid, text): return client.post(f"/assistant/conversations/{cid}/messages", headers=h, json={"text": text}).json()


def test_answers_only_from_approved_content(client, admin, riya):
    client.post("/admin/pages", headers=admin, json={"slug": "reset-password", "kind": "guide", "title": "Reset your password", "body": "Use Forgot password.", "published": True})
    c = conv(client, riya)
    assert c["automated"] and "Saathi" in c["label"]
    r = say(client, riya, c["id"], "how do I reset password")
    assert r["automated"] and r["articles"][0]["slug"] == "reset-password" and r["intent"] == "help"
    r = say(client, riya, c["id"], "zxqv blorp wibble")
    assert r["offerHandover"] and "approved answer" in r["text"]


def test_secrets_masked_and_tickets_are_own(client, riya):
    c = conv(client, riya, lang="ta")
    r = say(client, riya, c["id"], "my otp is 482913 please help")
    assert "OTP" in r["text"] or "கடவுச்சொல்" in r["text"]
    stored = client.get("/assistant/conversations", headers=riya).json()[0]["messages"]
    assert "482913" not in str(stored)
    client.post("/speakup", headers=riya, json={"category": "complaint", "details": "app crashes"})
    r = say(client, riya, c["id"], "ticket enna aachu")  # Tanglish
    assert r["intent"] == "ticket" and "SU-" in r["text"]
    other = login(client, "u4@demo.vibeloop.app")
    assert client.post(f"/assistant/conversations/{c['id']}/messages", headers=other, json={"text": "hi"}).status_code == 404


def test_hours_handover_feedback_delete_retention(client, admin, riya):
    c = conv(client, riya)
    assert say(client, riya, c["id"], "support hours?")["intent"] == "hours"
    assert say(client, riya, c["id"], "I want to talk to a human")["offerHandover"]
    assert client.post(f"/assistant/conversations/{c['id']}/handover", headers=riya, json={"consent": False}).status_code == 400
    t = client.post(f"/assistant/conversations/{c['id']}/handover", headers=riya, json={"consent": True}).json()
    assert t["ticket"].startswith("SU-")
    with SessionLocal() as db: assert "Saathi" in db.get(M.Ticket, t["id"]).details
    client.post(f"/assistant/conversations/{c['id']}/feedback", headers=riya, json={"helpful": True})
    rep = client.get("/admin/assistant/report", headers=admin).json()
    assert rep["handedToHuman"] == 1 and rep["helpful"] == 1 and rep["provider"] is None
    assert client.get("/admin/assistant/report", headers=riya).status_code == 403
    assert client.delete("/assistant/conversations", headers=riya).json()["deleted"] == 1
    c2 = conv(client, riya)
    with SessionLocal() as db:
        r = db.get(M.KV, ("assistantConv", c2["id"])); r.value = {**r.value, "at": 1}; db.commit()
    assert client.get("/assistant/conversations", headers=riya).json() == []
    client.put("/admin/assistant/settings", headers=admin, json={"enabled": False})
    assert client.post("/assistant/conversations", headers=riya, json={}).status_code == 403
