"""A word in an Indian script also finds its Latin spelling, while features.indicSearch is ON."""
import pytest
from app import indic_search as I

@pytest.mark.parametrize("word,spelling", [("रिया", "riya"), ("राज", "raj"), ("नमस्ते", "namaste"), ("प्रिया", "priya"), ("मुंबई", "mumbai"), ("दिल्ली", "dilli"), ("மதுரை", "madurai"), ("கோவை", "kovai"),
    ("சென்னை", "chennai"), ("ಬೆಂಗಳೂರು", "bengaluru"), ("కృష్ణ", "krishna"), ("ਸਿੰਘ", "singh"), ("ગુજરાત", "gujarat"), ("ଓଡ଼ିଶା", "odisha"), ("കേരള", "kerala")])
def test_spelling(word, spelling): assert I.latin(word)[0] == spelling

def test_other_text_is_left_alone():
    assert I.latin("riya") == I.latin("рия") == I.latin("") == [] and I.spellings("riya") == [] and I.spellings("रिया 2026") == ["riya 2026"]

@pytest.fixture
def ask(client, riya, monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(I.BASE["features"], "indicSearch", True); cache.clear()
    return lambda q: client.get("/search/v3", params={"q": q, "type": "people"}, headers=riya).json()["expandedWith"]

def test_only_while_on(ask, monkeypatch):
    from app.cache import cache
    assert ask("रिया") == ["riya"]; monkeypatch.setitem(I.BASE["features"], "indicSearch", False); cache.clear(); assert ask("रिया") == []

def test_one_blocked_spelling_drops_both(ask, monkeypatch):
    monkeypatch.setattr("app.search_v3.synonyms", lambda db, m: []); assert ask("மதுரை") == ["madurai", "maturai"]
    for w in ("madurai", "maturai"): monkeypatch.setattr("app.search_v3.restricted", lambda db, m, w=w: [w]); assert ask("மதுரை") == []

def test_a_word_group_never_reaches_a_blocked_word(ask, monkeypatch):
    monkeypatch.setattr("app.search_v3.synonyms", lambda db, m: [["ooty", "ootacamund", "Bad Place"]]); assert ask("ooty") == ["ootacamund", "Bad Place"]
    monkeypatch.setattr("app.search_v3.restricted", lambda db, m: ["bad place"]); assert ask("ooty") == ["ootacamund"]

def test_safe_search_holds_in_every_script(ask, monkeypatch):
    """A teen: safe search can't be turned off for them."""
    monkeypatch.setattr("app.safe_search.sensitive_terms", lambda db: ["riya", "bad place"]); monkeypatch.setattr("app.search_v3.synonyms", lambda db, m: [["ooty", "bad place"]])
    assert ask("रिया") == ["riya"] and ask("ooty") == ["bad place"]      # safe search is off
    monkeypatch.setitem(I.BASE["features"], "safeSearch", True); monkeypatch.setattr("app.safe_search.is_teen", lambda u: True); __import__("app.cache", fromlist=["cache"]).cache.clear()
    assert ask("रिया") == [] and ask("ooty") == []
