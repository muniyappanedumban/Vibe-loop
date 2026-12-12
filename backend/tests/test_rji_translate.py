"""R192 preview #4/#11: translate + transliterate on the free local model; honest 'unavailable' when no model."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.rji_ai import ENGINES


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    def _on(off=()):
        for k in ("rji", "rjiTranslate", *ENGINES): monkeypatch.setitem(BASE["features"], k, k not in off)
    return _on


def test_off_without_switch(client, riya, on):
    on(off=("rjiTranslate",))
    assert client.post("/rji/translate", headers=riya, json={"text": "hi", "to": "hi"}).status_code == 404


def test_translate_uses_model(client, riya, on, monkeypatch):
    on()
    from app import rji_models
    monkeypatch.setattr(rji_models, "generate", lambda db, u, tier, msgs, prefer="auto": {"text": "नमस्ते", "model": "local"})
    r = client.post("/rji/translate", headers=riya, json={"text": "hello", "to": "hi-IN"}).json()
    assert r["available"] is True and r["text"] == "नमस्ते" and r["to"] == "hi"


def test_transliterate_rejects_english_and_runs(client, riya, on, monkeypatch):
    on()
    from app import rji_models
    assert client.post("/rji/transliterate", headers=riya, json={"text": "kaise ho", "to": "en"}).status_code == 422
    monkeypatch.setattr(rji_models, "generate", lambda db, u, tier, msgs, prefer="auto": {"text": "कैसे हो", "model": "local"})
    r = client.post("/rji/transliterate", headers=riya, json={"text": "kaise ho", "to": "hi"}).json()
    assert r["available"] is True and r["text"] == "कैसे हो"


def test_honest_unavailable_when_no_model(client, riya, on, monkeypatch):
    on()
    from app import rji_models
    monkeypatch.setattr(rji_models, "generate", lambda db, u, tier, msgs, prefer="auto": None)
    r = client.post("/rji/translate", headers=riya, json={"text": "hello", "to": "ta"}).json()
    assert r["available"] is False and r["text"] is None and "No language model" in r["note"]
