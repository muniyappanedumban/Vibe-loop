"""L305: a push is sent in the person's language only while both switches are on and the pack is reviewed; otherwise English, unchanged."""
import pytest
from app import models as M, i18n_packs
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from app.push_lang import localise

PACK = {"meta": {"reviewed": True}, "strings": {}, "push": {"New message": "नया संदेश", "Your sign-in code": "आपका साइन-इन कोड"}}


@pytest.fixture()
def hi(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    from app import realtime   # these tests are about push_lang's rule, so the two switches come from BASE alone: a config layer or place rule
    monkeypatch.setattr(realtime, "feature", lambda db, u, k: BASE["features"].get(k) is True)   # left by an earlier test can't turn packs on
    from app import config_resolver as R; monkeypatch.setattr(R, "languages", lambda db: {"available": ["en", "hi"], "default": "en"})      # Hindi's own switch is on (owner, 13 Dec)
    monkeypatch.setattr(i18n_packs, "pack",lambda code: PACK if code == "hi" else {"meta": {}, "strings": {}})
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); was = u.settings; u.settings = {**(u.settings or {}), "lang": "hi"}; db.commit()
    yield monkeypatch
    with SessionLocal() as db: db.get(M.User, "usr_riya").settings = was; db.commit()
    cache.clear()


def say(title, body, kind="security"):
    with SessionLocal() as db: return localise(db, db.get(M.User, "usr_riya"), title, body, kind)


def test_off_by_default_stays_english(hi):
    assert BASE["features"]["pushInLanguage"] is False
    assert say("New message", "Your sign-in code") == ("New message", "Your sign-in code")


def test_on_with_a_reviewed_pack_translates_known_lines_only(hi):
    hi.setitem(BASE["features"], "pushInLanguage", True); hi.setitem(BASE["features"], "languagePacks", True); cache.clear()
    assert say("New message", "Riya sent a photo") == ("नया संदेश", "Riya sent a photo")


@pytest.mark.parametrize("why", ["packs off", "machine draft", "its own switch is off"])
def test_never_from_a_draft_or_while_packs_are_off(hi, why):
    hi.setitem(BASE["features"], "pushInLanguage", True); hi.setitem(BASE["features"], "languagePacks", why != "packs off"); cache.clear()
    if why == "machine draft": hi.setattr(i18n_packs, "pack", lambda code: {**PACK, "meta": {"reviewed": False}})
    from app import config_resolver as R
    if why == "its own switch is off": hi.setattr(R, "languages", lambda db: {"available": ["en"], "default": "en"})
    assert say("New message", "x") == ("New message", "x")


def test_a_persons_words_are_never_swapped_and_errors_fall_back(hi):
    hi.setitem(BASE["features"], "pushInLanguage", True); hi.setitem(BASE["features"], "languagePacks", True); cache.clear()
    assert say("New message", "New message", kind="message") == ("नया संदेश", "New message")
    hi.setattr(i18n_packs, "pack", lambda code: (_ for _ in ()).throw(RuntimeError("broken pack")))
    assert say("New message", "x") == ("New message", "x")
