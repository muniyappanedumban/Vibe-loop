"""R100 (owner, 2 Dec): English only for the first release. While features.languagePacks is OFF (the default), the app config offers only
English and serves English strings even to a profile set to another language, and Saathi answers in English. An admin who turns the
switch on in the base layer gets the other languages back."""
from app import config, models as M
from app.config_resolver import BASE, ALL_LANGS
from app.db import SessionLocal


def _cfg(client, h):
    r = client.get("/app-config", headers=h); assert r.status_code == 200, r.text; return r.json()


def test_english_only_by_default(client, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    assert BASE["features"]["languagePacks"] is False and BASE["languages"]["available"] == ["en"] and "hi" in ALL_LANGS
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "lang": "hi"}; db.commit()
    c = _cfg(client, riya)
    assert c["languages"]["available"] == ["en"] and c["languages"]["default"] == "en", c["languages"].get("available")
    assert not any("ऀ" <= ch <= "෿" for v in c["languages"]["strings"].values() if isinstance(v, str) for ch in v)   # no Indic text


def test_saathi_answers_in_english(client, riya, monkeypatch):
    from app import assistant as A
    monkeypatch.setattr(A, "_on", lambda db, u: None); real = A.settings; monkeypatch.setattr(A, "settings", lambda db: {**real(db), "enabled": True})
    r = client.post("/assistant/conversations", headers=riya, json={"lang": "hi"})
    assert r.status_code == 200, r.text; assert r.json()["messages"][0]["text"] == A._t("hello", "en")


def test_an_admin_turns_the_other_languages_on(client, admin, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    assert client.put("/admin/config/base", headers=admin, json={"features": {"languagePacks": True}}).status_code == 200
    from app.config_resolver import ALL_LANGS; assert client.put("/admin/languages", headers=admin, json={"available": ALL_LANGS, "default": "en"}).status_code == 200      # each language has its own switch, OFF by default (owner, 13 Dec)
    assert len(client.get("/app-config?lang=hi").json()["languages"]["available"]) > 1
