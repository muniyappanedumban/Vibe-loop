"""R44 item 10: the chatbot section is Saathi under one master switch (features.chatbot, OFF by default), with an admin FAQ matched first. No AI provider is called."""
import pytest
from app import config
from app.config_resolver import BASE


@pytest.fixture()
def fresh(monkeypatch): monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)


def test_off_by_default(): assert BASE["features"]["chatbot"] is False


def test_off_refuses_starting_and_talking_but_your_own_stay_yours(client, riya, fresh, monkeypatch):
    monkeypatch.setitem(BASE["features"], "chatbot", True)
    c = client.post("/assistant/conversations", headers=riya, json={}).json()
    monkeypatch.setitem(BASE["features"], "chatbot", False)
    assert client.post("/assistant/conversations", headers=riya, json={}).status_code == 403
    assert client.post(f"/assistant/conversations/{c['id']}/messages", headers=riya, json={"text": "hi"}).status_code == 403
    assert client.post(f"/assistant/conversations/{c['id']}/handover", headers=riya, json={"consent": True}).status_code == 403
    assert [x["id"] for x in client.get("/assistant/conversations", headers=riya).json()] == [c["id"]]   # seeing your own never needs the switch
    assert client.delete(f"/assistant/conversations/{c['id']}", headers=riya).status_code == 200          # nor deleting it


def test_the_admins_faq_is_answered_first(client, riya, admin, fresh, monkeypatch):
    monkeypatch.setitem(BASE["features"], "chatbot", True)
    assert client.put("/admin/assistant/faq", headers=riya, json={"items": []}).status_code == 403
    r = client.put("/admin/assistant/faq", headers=admin, json={"items": [{"keywords": ["refund window"], "answer": "Refunds can be asked within 7 days.", "route": "SpeakUp", "label": "Ask"}]})
    assert r.status_code == 200 and client.get("/admin/assistant/faq", headers=admin).json()["items"][0]["keywords"] == ["refund window"]
    c = client.post("/assistant/conversations", headers=riya, json={}).json()
    a = client.post(f"/assistant/conversations/{c['id']}/messages", headers=riya, json={"text": "what is the Refund Window?"}).json()
    assert a["intent"] == "faq" and "7 days" in a["text"] and a["actions"] == [{"label": "Ask", "route": "SpeakUp"}]
    b = client.post(f"/assistant/conversations/{c['id']}/messages", headers=riya, json={"text": "zxqv blorp"}).json()
    assert b["intent"] == "help" and b.get("offerHandover")


def test_its_own_rate_bucket():
    from app.ratelimit import WRITE_LIMITS
    import inspect
    from app import assistant
    assert "assistant" in WRITE_LIMITS and 'enforce_write("assistant"' in inspect.getsource(assistant.message)


def test_no_ai_provider_is_imported():
    import inspect
    from app import assistant
    src = inspect.getsource(assistant).lower()
    assert not any(w in src for w in ("openai", "anthropic", "httpx", "requests.post", "urlopen"))
