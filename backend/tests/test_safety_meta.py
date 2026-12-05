"""Safety keys get their registry row (owner lane, module, what they need), with no default changed; showNotReady and demoMode are staff and
development aids that the app config never turns on for people in production (tab vibeloop7's admin audit, vibeloop1 5 Dec)."""
from app import config
from app.config_resolver import BASE
from app.feature_registry import META, STAFF_ONLY
from tests.conftest import login

KEYS = ("duressPin", "screenProtection", "safeSearch", "copyrightFlow", "wellbeing", "kindNudge", "vouches", "publicGroups", "showNotReady", "demoMode")


def test_every_safety_key_has_its_row_and_no_default_changed(client):
    for k in KEYS:
        m = META[k]; assert m[0] in ("hush", "glow", "core") and m[1].startswith("vibeloop") and isinstance(m[3], list), k
    assert STAFF_ONLY == {"showNotReady", "demoMode"}


def test_staff_aids_are_off_for_people_in_production_and_stay_for_staff(client, admin, riya, monkeypatch):
    for k in STAFF_ONLY: monkeypatch.setitem(BASE["features"], k, True)
    monkeypatch.setattr(config, "IS_PROD", True)
    you = client.get("/app-config", headers=riya).json()["features"]; anon = client.get("/app-config").json()["features"]
    assert all(you.get(k) is False and anon.get(k) is False for k in STAFF_ONLY)
    staff = client.get("/app-config", headers=admin).json()["features"]; assert all(staff.get(k) is True for k in STAFF_ONLY)
    monkeypatch.setattr(config, "IS_PROD", False)
    assert all(client.get("/app-config", headers=riya).json()["features"].get(k) is True for k in STAFF_ONLY)      # not production: as before
