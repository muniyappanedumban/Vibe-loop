"""L1648: my Drops' moods over time (features.moodTimeline, OFF): week by week, my own Drops only."""
import pytest


@pytest.fixture
def on(monkeypatch):
    from app import config
    from app.cache import cache
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    def set_(k, v=True): monkeypatch.setitem(BASE["features"], k, v); cache.clear()
    return set_


def test_mood_timeline(client, riya, on):
    assert client.get("/me/moods/timeline", headers=riya).status_code == 403          # OFF
    on("moodTimeline")
    for mood in ("Funny", "Funny", "Relaxing"):
        assert client.post("/posts", headers=riya, json={"kind": "thought", "text": f"a {mood} day", "mood": mood}).status_code == 200
    j = client.get("/me/moods/timeline?weeks=4", headers=riya).json()
    assert len(j["weeks"]) == 4 and j["weeks"][-1]["moods"].get("Funny", 0) >= 2 and j["totals"].get("Relaxing", 0) >= 1
