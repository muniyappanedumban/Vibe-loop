"""L1621 extended to RJI AI: with features.regionalTalkModes on, the person's own settings.talkMode shapes RJI's free-model reply; off, nothing changes."""
import pytest
from app.config_resolver import BASE
from app.rji_ai import ENGINES
from app import rji_models


@pytest.fixture()
def seen(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("rji", *ENGINES): monkeypatch.setitem(BASE["features"], k, True)
    got = []
    monkeypatch.setattr(rji_models, "generate", lambda db, u, tier, messages, prefer="auto": (got.append(messages[0]["text"]), {"text": "ok", "model": "stub", "source": "server"})[1])
    return got


def test_rji_follows_talk_mode_only_when_switch_on(client, riya, seen, monkeypatch):
    monkeypatch.setitem(BASE["features"], "saathiClaude", True); monkeypatch.setitem(BASE["features"], "regionalTalkModes", True)      # the style switch sits under saathiClaude
    assert client.put("/settings", headers=riya, json={"talkMode": "tanglish"}).status_code == 200
    assert client.put("/rji/settings", headers=riya, json={"enabled": True}).status_code == 200
    assert client.post("/rji/chat", headers=riya, json={"text": "tell me a nice thought for today"}).status_code == 200
    assert "Tanglish" in seen[-1]
    monkeypatch.setitem(BASE["features"], "regionalTalkModes", False)
    assert client.post("/rji/chat", headers=riya, json={"text": "tell me one more nice thought"}).status_code == 200
    assert "Tanglish" not in seen[-1]
