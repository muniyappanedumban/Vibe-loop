"""R192 preview #6 Elder mode: a per-user RJI setting (bigger text + slower voice + double-confirm).
The app reads it; the server also slows the spoken voice. Admin-off of RJI still gates it."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.rji_ai import ENGINES


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    def _on():
        for k in ("rji", *ENGINES): monkeypatch.setitem(BASE["features"], k, True)
    return _on


def test_elder_mode_saves_and_shows(client, riya, on):
    on()
    assert client.get("/rji/settings", headers=riya).json().get("elderMode") in (False, None)
    s = client.put("/rji/settings", headers=riya, json={"elderMode": True}).json()
    assert s["elderMode"] is True
    assert client.get("/rji/settings", headers=riya).json()["elderMode"] is True


def test_elder_mode_slows_voice(client, riya, on, monkeypatch):
    on()
    import app.rji_voice as V
    seen = {}
    monkeypatch.setattr(V, "speech_for", lambda db, u, text, lang, rate: seen.setdefault("rate", rate) or {"engine": "none"})
    import app.speech as SP
    monkeypatch.setattr(SP, "clip_to_text", lambda db, u, url, lang, mx: ("Vanakkam", "ta"))
    from app import rji_chat
    monkeypatch.setattr(rji_chat, "respond", lambda *a, **k: {"reply": {"text": "ok", "lang": "ta"}})
    client.put("/rji/settings", headers=riya, json={"switches": {"microphone": True}, "elderMode": True, "speechRate": 1.5})
    client.post("/rji/voice/turn", headers=riya, json={"url": "/media/x.wav", "speak": True})
    assert seen["rate"] == 0.85     # capped slower despite speechRate 1.5
