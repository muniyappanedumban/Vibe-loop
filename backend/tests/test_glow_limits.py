"""Glow limits an admin can set (HARDCODED_AUDIT_7DEC rows B1-B7): defaults equal the old constants, the admin's value wins,
a bad value falls back to the default, and the app gets them in app-config "limits"."""
from app.config_resolver import BASE
from app import glow_limits as GL
from app import user_app


def test_defaults_are_todays_values():
    assert BASE["limits"]["glowDiscoveryDays"] == 14 and BASE["limits"]["glowLookDays"] == 30
    assert BASE["limits"]["glowChainMax"] == 50 and BASE["limits"]["circleMax"] == 150
    assert BASE["limits"]["searchHistoryMax"] == 30 and BASE["limits"]["searchHistoryKeepDays"] == 90
    assert GL.DEFAULTS == {k: BASE["limits"][k] for k in GL.DEFAULTS}


def test_admin_value_wins_and_bad_values_fall_back(monkeypatch):
    for given, want in ((7, 7), ("12", 12), (None, 14), ("", 14), (0, 14), ("junk", 14)):
        monkeypatch.setattr(user_app, "setting", lambda db, path, user=None, mode=None, v=given: v)
        assert GL.lim(None, None, "glowDiscoveryDays") == want, given


def test_app_config_carries_the_limits(client):
    lim = client.get("/app-config").json()["limits"]
    for k in GL.DEFAULTS:
        assert lim[k] == GL.DEFAULTS[k], k
