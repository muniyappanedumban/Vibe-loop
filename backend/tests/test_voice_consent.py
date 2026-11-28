from app.config_resolver import BASE


def test_voice_switch_off_by_default(client, riya):
    assert BASE["features"]["saathiVoice"] is False
    assert "voice" not in client.get("/me/consents", headers=riya).json()["documents"]
    assert client.post("/me/consents", headers=riya, json={"document": "voice", "version": "2026-11-28", "accepted": True}).status_code == 404
    assert client.get("/assistant/voice", headers=riya).json() == {"switch": False, "provider": False, "consent": None, "allowed": False}


def test_voice_consent_give_and_withdraw(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "saathiVoice", True)
    d = client.get("/me/consents", headers=riya).json()["documents"]["voice"]
    assert d["accepted"] is False and d["needsConsent"] is False  # optional: never blocks the app
    v = d["current"]
    assert client.post("/me/consents", headers=riya, json={"document": "voice", "version": v, "accepted": True}).json()["documents"]["voice"]["accepted"] is True
    s = client.get("/assistant/voice", headers=riya).json()
    assert s["consent"]["accepted"] is True and s["provider"] is False and s["allowed"] is False  # no provider: still never allowed
    assert client.post("/me/consents", headers=riya, json={"document": "voice", "version": v, "accepted": False}).json()["documents"]["voice"]["accepted"] is False
    assert client.get("/assistant/voice", headers=riya).json()["consent"]["accepted"] is False
