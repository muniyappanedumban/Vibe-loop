"""Owner, 13 Dec: each language has its own ON/OFF, all OFF by default. English is always on and fills any missing text; a language that
is off is not offered and is not served, whatever a profile says. Needs the main switch (languagePacks) as well."""
import pytest
from app import config, models as M
from app import config_resolver as R
from app.db import SessionLocal

P = "/admin/languages"

@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)

@pytest.fixture
def reads_hindi(client, admin):
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "lang": "hi"}; db.commit()
    assert client.put("/admin/config/base", headers=admin, json={"features": {"languagePacks": True}}).status_code == 200

def langs(client, h): c = client.get("/app-config", headers=h).json(); return c["languages"]["available"], c["resolvedFor"]["lang"], c["languages"]["strings"]
def indic(s): return any("ऀ" <= ch <= "ൿ" for v in s.values() if isinstance(v, str) for ch in v)


def test_all_off_by_default_even_with_the_main_switch_on(client, admin, riya, reads_hindi):
    assert client.get(P, headers=admin).json() == {"available": ["en"], "default": "en"}
    av, lang, s = langs(client, riya); assert av == ["en"] and lang == "en" and not indic(s)

def test_one_on_one_off(client, admin, riya, reads_hindi):
    r = client.put(P + "/hi", headers=admin, json={"on": True}); assert r.status_code == 200 and r.json()["live"] is True
    av, lang, s = langs(client, riya); assert av == ["en", "hi"] and lang == "hi" and indic(s)
    assert client.get("/app-config?lang=ta").json()["resolvedFor"]["lang"] == "en"      # Tamil is still off
    assert client.put(P + "/ta", headers=admin, json={"on": True}).json()["available"] == ["en", "hi", "ta"]
    assert client.put(P + "/hi", headers=admin, json={"on": False}).json()["available"] == ["en", "ta"]
    av, lang, s = langs(client, riya); assert av == ["en", "ta"] and lang == "en" and not indic(s)      # the profile still says Hindi

def test_the_main_switch_still_rules(client, admin, riya, reads_hindi):
    client.put(P + "/hi", headers=admin, json={"on": True})
    client.put("/admin/config/base", headers=admin, json={"features": {"languagePacks": False}})
    assert client.put(P + "/hi", headers=admin, json={"on": True}).json()["live"] is False
    av, lang, _ = langs(client, riya); assert av == ["en"] and lang == "en"

def test_english_stays_and_bad_codes_are_refused(client, admin):
    assert client.put(P + "/en", headers=admin, json={"on": False}).status_code == 400
    assert client.put(P + "/xx", headers=admin, json={"on": True}).status_code == 404
    assert client.put(P, headers=admin, json={"available": ["hi"], "default": "hi"}).json()["available"] == ["en", "hi"]      # put back by the server
    assert client.put(P + "/hi", headers=admin, json={"on": False}).json() == {"available": ["en"], "default": "en", "live": False}      # the default went off

def test_only_staff(client, riya): assert client.put(P + "/hi", headers=riya, json={"on": True}).status_code in (401, 403)

def test_every_text_the_language_lacks_is_english(client, admin, riya, reads_hindi):
    client.put(P + "/hi", headers=admin, json={"on": True}); _, _, s = langs(client, riya)
    for k, v in R.EN_STRINGS.items(): assert s.get(k), k

def test_admin_sees_how_much_is_translated_and_checked(client, admin):
    o = client.get("/admin/i18n", headers=admin).json(); by = {x["lang"]: x for x in o["languages"]}
    assert set(by) == set(R.ALL_LANGS) - {"en"} and o["packsOn"] is False
    hi = by["hi"]; assert hi["on"] is False and hi["texts"] > 1000 and 0 < hi["translatedPct"] < 100 and hi["reviewedPct"] <= hi["translatedPct"]
    key = next(k for k in client.get("/admin/i18n/hi", headers=admin).json()["rows"])["key"]      # an OFF language can be worked on
    assert client.put("/admin/i18n/hi", headers=admin, json={"strings": {key: "जाँच"}, "status": {key: "reviewed"}}).status_code == 200
