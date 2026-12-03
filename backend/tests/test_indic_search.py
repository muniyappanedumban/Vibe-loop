"""A word in an Indian script also finds its Latin spelling, while features.indicSearch is ON."""
import pytest
from app import indic_search as I

@pytest.mark.parametrize("word,spelling", [("रिया", "riya"), ("राज", "raj"), ("नमस्ते", "namaste"), ("प्रिया", "priya"), ("मुंबई", "mumbai"), ("दिल्ली", "dilli"), ("மதுரை", "madurai"), ("கோவை", "kovai"),
    ("சென்னை", "chennai"), ("ಬೆಂಗಳೂರು", "bengaluru"), ("కృష్ణ", "krishna"), ("ਸਿੰਘ", "singh"), ("ગુજરાત", "gujarat"), ("ଓଡ଼ିଶା", "odisha"), ("കേരള", "kerala")])
def test_spelling(word, spelling): assert I.latin(word)[0] == spelling

def test_other_text_is_left_alone():
    assert I.latin("riya") == I.latin("рия") == I.latin("") == [] and I.spellings("riya") == [] and I.spellings("रिया 2026") == ["riya 2026"]

def test_only_while_on_and_never_a_blocked_word(client, riya, monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); ask = lambda: client.get("/search/v3", params={"q": "रिया", "type": "people"}, headers=riya).json()["expandedWith"]   # noqa: E731
    cache.clear(); assert ask() == []
    monkeypatch.setitem(I.BASE["features"], "indicSearch", True); cache.clear(); assert ask() == ["riya"]
    monkeypatch.setattr("app.search_v3.restricted", lambda db, m: ["riya"]); assert ask() == []
