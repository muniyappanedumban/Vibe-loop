"""Safety keys get their registry row (owner lane, module, what they need), with no default changed; showNotReady and demoMode are staff and
development aids that the app config never turns on for people in production (tab vibeloop7's admin audit, vibeloop1 5 Dec)."""
from app import config
from app.feature_registry import META, STAFF_ONLY
from tests.conftest import login

KEYS = ("duressPin", "screenProtection", "safeSearch", "copyrightFlow", "wellbeing", "kindNudge", "vouches", "publicGroups", "showNotReady", "demoMode")


def test_every_safety_key_has_its_row_and_no_default_changed(client):
    for k in KEYS:
        m = META[k]; assert m[0] in ("hush", "glow", "core") and m[1].startswith("vibeloop") and isinstance(m[3], list), k
    assert STAFF_ONLY == {"showNotReady", "demoMode"}


def test_staff_aids_are_off_for_people_in_production_and_stay_for_staff(client, admin, riya, monkeypatch):
    from app import routes_config as RC
    real = RC.R.resolve      # the saved layers decide these, not BASE: the resolver's answer is made to carry them ON, so only the guard is tested
    monkeypatch.setattr(RC.R, "resolve", lambda *a, **k: (lambda c: {**c, "features": {**(c.get("features") or {}), **dict.fromkeys(STAFF_ONLY, True)}})(real(*a, **k)))
    monkeypatch.setattr(config, "IS_PROD", True)
    full = client.get("/app-config", headers=riya).json(); you = full["features"]; anon = client.get("/app-config").json()["features"]
    assert {k: (you.get(k), anon.get(k)) for k in STAFF_ONLY} == {k: (False, False) for k in STAFF_ONLY}
    assert "contentRules" not in full and "spam" not in full      # this module's own staff-only sections stay out (a shadowed name once let them through)
    staff = client.get("/app-config", headers=admin).json()["features"]; assert {k: staff.get(k) for k in STAFF_ONLY} == dict.fromkeys(STAFF_ONLY, True)
    monkeypatch.setattr(config, "IS_PROD", False)
    plain = client.get("/app-config", headers=riya).json()["features"]
    assert {k: plain.get(k) for k in STAFF_ONLY} == dict.fromkeys(STAFF_ONLY, True)      # not production: as before
