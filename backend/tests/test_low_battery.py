"""Low-battery mode: the admin switch is OFF by default; a person's choice (off | on | auto) is kept by PUT /settings and listed in the settings registry."""
from app import config_resolver as R, settings_registry as SR


def test_switch_is_off_by_default_and_the_row_is_listed():
    assert R.BASE["features"]["lowBatteryMode"] is False
    row = next(r for r in SR.ROWS if r["id"] == "control.lowBattery")
    assert row["store"] == "settings.lowBattery" and row["allowed"] == ["off", "on", "auto"] and row["default"] == "off" and row["gate"] == "lowBatteryMode" and row["change"] == "/settings"


def test_a_persons_choice_is_kept_and_a_wrong_value_never_is(client, riya):
    for v in ("auto", "on", "off"):
        r = client.put("/settings", headers=riya, json={"lowBattery": v}); assert r.status_code == 200, r.text
        assert client.get("/me", headers=riya).json()["settings"]["lowBattery"] == v
    bad = client.put("/settings", headers=riya, json={"lowBattery": "turbo"})
    assert bad.status_code in (200, 400, 422)
    assert client.get("/me", headers=riya).json()["settings"]["lowBattery"] == "off"
