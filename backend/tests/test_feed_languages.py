"""R71: the language of a post, and the languages a person says they read (feedLanguages, OFF)."""
import time
from app import config, models as M, ranking as RK
from app.config_resolver import BASE
from app.text_lang import language


def test_the_language_of_a_post():
    for text, want in (("This is the best day of my life and I love it", "en"), ("yaar kya baat hai bahut accha laga", "hi"), ("machan enna panra romba nalla irukku", "ta"), ("nenu ela unnaru chala bagundi", "te"),
                       ("நான் இன்று வந்தேன்", "ta"), ("मी आज आलो आहे", "mr"), ("मैं आज आया हूँ", "hi"), ("वे खुश होते हैं", "hi"), ("వంట చేసాను", "te"), ("Riya Kapoor", ""), ("Taj Mahal Agra India", ""), ("", ""), (None, ""), ("#love @riya https://x.in/is-the-and", "")):
        assert language(text) == want, text
    t = time.perf_counter(); [language(f"{i} இன்று நான் வந்தேன் " * 20) for i in range(600)]; assert time.perf_counter() - t < 1      # a whole feed's candidates


def _f(ctx, text): return RK.features(M.Post(id="x", author_id="u2", kind="thought", text=text, at=M.now_ms()), {"friends": {}, "follows": set(), "chosen": set(), "likedInterests": {}, "interactions": {}, **ctx}, {}, {}, M.now_ms(), RK.DEFAULTS)["language"]


def test_only_other_languages_sink():
    assert _f({"langs": {"ta"}}, "நான் இன்று வந்தேன்") == 1 and _f({"langs": {"ta"}}, "मैं आज आया हूँ") == 0 and _f({"langs": {"ta"}}, "") == 1 and _f({}, "मैं आज आया हूँ") == 0


def test_a_person_chooses_and_the_place_choice_stays(client, riya, monkeypatch):
    from app.db import SessionLocal
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); put = lambda **b: client.put("/me/discovery", headers=riya, json=b)   # noqa: E731
    assert BASE["features"]["feedLanguages"] is False and put(langs=["ta"]).status_code == 403
    for k in ("feedLanguages", "locationDiscovery"): monkeypatch.setitem(BASE["features"], k, True)
    assert put(langs=["xx"]).status_code == 422 and put(useLocation=True, state="TN").status_code == 200
    r = put(langs=["ta", "en"]).json(); assert r["langs"] == ["en", "ta"] and r["useLocation"] is True and r["state"] == "TN" and {"code": "ta", "name": "Tamil"} in r["languages"]
    r = put(useLocation=False).json(); assert r["langs"] == ["en", "ta"] and r["useLocation"] is False                               # an older app sends only the place
    with SessionLocal() as db: assert RK.user_context(db, db.get(M.User, "usr_riya"))["langs"] == {"ta", "en"}
    monkeypatch.setitem(BASE["features"], "feedLanguages", False)
    with SessionLocal() as db: assert RK.user_context(db, db.get(M.User, "usr_riya"))["langs"] == set()
    assert put(langs=[]).json()["langs"] == []


def test_the_feed_page_knows_which_state_is_used(client, riya):
    """Seen on a phone: "More posts from my state" could be on for somebody whose state nobody knows."""
    d = client.get("/me/discovery", headers=riya).json()
    from app.db import SessionLocal
    with SessionLocal() as db: assert d["profileState"] == db.get(M.User, "usr_riya").state
