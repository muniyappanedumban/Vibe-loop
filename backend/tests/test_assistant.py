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
    did = client.delete("/assistant/conversations", headers=riya).json(); assert did["deleted"] == 1
    c2 = conv(client, riya)
    with SessionLocal() as db:
        r = db.get(M.KV, ("assistantConv", c2["id"])); r.value = {**r.value, "at": 1}; db.commit()
    assert client.get("/assistant/conversations", headers=riya).json() == []
    client.put("/admin/assistant/settings", headers=admin, json={"enabled": False})
    assert client.post("/assistant/conversations", headers=riya, json={}).status_code == 403


def test_claude_answers_only_when_both_switches_are_on(client, admin, riya, monkeypatch):
    """Owner 5 Dec: Claude Haiku 5.5 behind features.saathiClaude AND the admin's AI plug; caps and the stop in front; a refusal is no answer."""
    from types import SimpleNamespace as NS
    from app import claude_ai, routes_integrations
    from app.config_resolver import BASE
    sent = []
    class Fake:
        def __init__(self, stop="end_turn"): self.stop = stop; self.messages = self
        def create(self, **kw):
            sent.append(kw); return NS(stop_reason=self.stop, content=[NS(type="text", text="Open Settings, then Privacy.")])
    c = conv(client, riya)
    monkeypatch.setattr(claude_ai, "_client", lambda key: Fake()); monkeypatch.setattr("app.paid_ai.on", lambda db: True)      # the owner's paid-AI lock is its own test (test_paid_ai); here it is open
    assert not say(client, riya, c["id"], "zxqv blorp wibble").get("ai") and not sent                  # switch OFF: nothing is called
    monkeypatch.setitem(BASE["features"], "saathiClaude", True)
    assert not say(client, riya, c["id"], "zxqv blorp wibble").get("ai") and not sent                  # the plug is off
    monkeypatch.setattr(routes_integrations, "get_config", lambda db, name: {"enabled": True, "provider": "anthropic", "apiKey": "k", "model": ""})
    r = say(client, riya, c["id"], "how to hide my likes 9876543210")
    assert r["ai"] and "Privacy" in r["text"] and r["offerHandover"]
    kw = sent[-1]
    assert kw["model"] == "claude-haiku-5-5" and kw["output_config"] == {"effort": "low"} and "temperature" not in kw
    assert "9876543210" not in kw["messages"][0]["content"]                                             # masked before it leaves
    monkeypatch.setattr(claude_ai, "_client", lambda key: Fake("refusal"))
    assert not say(client, riya, c["id"], "zxqv blorp wibble").get("ai")                               # a refusal is no answer


def test_talk_mode_reaches_saathi_only_when_switched_on(client, admin, riya, monkeypatch):
    """L1621 regional conversation modes (features.regionalTalkModes, OFF): the person's settings.talkMode shapes Saathi's reply style."""
    from types import SimpleNamespace as NS
    from app import claude_ai, routes_integrations
    from app.config_resolver import BASE
    sent = []
    class Fake:
        def __init__(self): self.messages = self
        def create(self, **kw): sent.append(kw); return NS(stop_reason="end_turn", content=[NS(type="text", text="Settings kholo.")])
    monkeypatch.setattr(claude_ai, "_client", lambda key: Fake()); monkeypatch.setitem(BASE["features"], "saathiClaude", True); monkeypatch.setattr("app.paid_ai.on", lambda db: True)
    monkeypatch.setattr(routes_integrations, "get_config", lambda db, name: {"enabled": True, "provider": "anthropic", "apiKey": "k", "model": ""})
    assert BASE["features"]["regionalTalkModes"] is False
    assert client.put("/settings", headers=riya, json={"talkMode": "hinglish"}).status_code == 200
    assert client.put("/settings", headers=riya, json={"talkMode": "klingon"}).json().get("talkMode") != "klingon"
    c = conv(client, riya)
    say(client, riya, c["id"], "zxqv blorp wibble")
    assert "Hinglish" not in sent[-1]["messages"][0]["content"]                                          # switch OFF: no style line
    monkeypatch.setitem(BASE["features"], "regionalTalkModes", True)
    say(client, riya, c["id"], "zxqv blorp wibble")
    assert "casual Hinglish" in sent[-1]["messages"][0]["content"]
    assert sent[-1]["system"][0]["text"] == claude_ai.HELP_SYSTEM                                         # the cached system prompt is unchanged


def test_long_text_cannot_slow_the_mask():
    import time
    from app.assistant import SECRET_RE
    t = time.perf_counter()
    for w in ("pin" + " " * 20000, "pin" + ":" * 20000 + " ", "pin" + " " * 9000 + ":" * 9000 + " -"): SECRET_RE.sub("", w)
    assert time.perf_counter() - t < 1
    for w in ("pin is 4321", "otp: 123456", "password=x", "pin :: 9"): assert SECRET_RE.sub("", w) == ""
    assert SECRET_RE.search("pin code 600001") is None
