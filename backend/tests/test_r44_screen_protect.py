"""R44 item 3: screenshot protection per mode. Off (not offered) by default; optional lets each person choose; always is on for everyone.
The server never promises more than a phone can do (iPhone can't block)."""
import pytest
from app import config
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M


@pytest.fixture(autouse=True)
def fresh(monkeypatch): monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)


def set_mode(monkeypatch, module, v):
    d = BASE.setdefault("defaults", {}); m = dict(d.get(module) or {}); m["screenshotProtection"] = v
    monkeypatch.setitem(d, module, m)


def test_off_by_default_and_not_offered(client, riya):
    from app.user_app import BY_PATH
    assert BY_PATH["defaults.hush.screenshotProtection"]["default"] == "off" and BY_PATH["defaults.glow.screenshotProtection"]["default"] == "off"
    r = client.get("/me/screen-protection", headers=riya).json()
    assert r["hush"] is False and r["glow"] is False and r["modes"] == {"hush": "off", "glow": "off"} and "iPhone" in r["limits"]["ios"]
    assert client.patch("/me/hush-settings", headers=riya, json={"blockScreenshots": True}).status_code == 403
    assert client.put("/me/screen-protection", headers=riya, json={"glow": True}).status_code == 403


def test_optional_is_each_persons_choice(client, riya, monkeypatch):
    set_mode(monkeypatch, "hush", "optional"); set_mode(monkeypatch, "glow", "optional")
    assert client.patch("/me/hush-settings", headers=riya, json={"blockScreenshots": True}).status_code == 200
    assert client.put("/me/screen-protection", headers=riya, json={"glow": True}).status_code == 200
    r = client.get("/me/screen-protection", headers=riya).json(); assert r["hush"] is True and r["glow"] is True
    assert client.patch("/me/hush-settings", headers=riya, json={"blockScreenshots": False}).status_code == 200   # turning it off is always allowed
    assert client.get("/me/screen-protection", headers=riya).json()["hush"] is False


def test_always_is_on_for_everyone_and_off_again_means_off(client, riya, monkeypatch):
    set_mode(monkeypatch, "hush", "always")
    assert client.get("/me/screen-protection", headers=riya).json()["hush"] is True
    set_mode(monkeypatch, "hush", "off")
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); s = dict(u.settings or {}); s["hush"] = {**(s.get("hush") or {}), "blockScreenshots": True}; u.settings = s; db.commit()
    assert client.get("/me/screen-protection", headers=riya).json()["hush"] is False     # a stored yes doesn't outlive the admin's off


def test_an_unknown_mode_counts_as_off():
    from types import SimpleNamespace
    from app import screen_protect as SP
    import app.user_app as UA
    keep = UA.setting
    try:
        UA.setting = lambda db, path, user=None: "maybe"
        assert SP.mode(None, None, "hush") == "off"
    finally: UA.setting = keep
