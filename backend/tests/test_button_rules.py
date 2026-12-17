"""Owner 16 Dec: every button on/off from the admin panel; must-have buttons stay on whatever is saved."""
from app import button_rules as B, config_resolver as R


def test_must_have_buttons_stay_on():
    for w in ("Report", "Block this person", "Delete account", "Sign out on all devices", "Back", "Cancel", "Save", "Help with this payment", "Two-factor sign-in", "Refund", "Revoke"):
        assert B.must_have("Home", w), w
        assert "must-have" in R.validate_layer("base", {"buttons": {"Home": {w: False}}}, {}) and B.clean({"*": {w: False}}) == {}
    assert B.must_have("Security", "Show tips") and not B.must_have("Home", "Find people")


def test_shape_and_clean():
    assert R.validate_layer("base", {"buttons": {"Home": {"Find people": False}, "*": {"Share": False}, "AdsWebsite": {"Add note": True}}}, {}) is None
    for bad in ({"a b": {}}, {"Home": []}, {"Home": {"x" * 121: False}}, {"Home": {"Ask": "no"}}, {"Home": {" ": False}}): assert B.validate(bad), bad
    assert B.clean({"Home": {"Find people": False, "Ask": True, "Report": False}, "bad name": {"x": False}, "Me": 3}) == {"Home": {"Find people": False}} and B.clean(None) == {}


def test_saved_off_reaches_the_app(client, admin, riya):
    b = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    assert client.get("/app-config", headers=riya).json()["buttons"] == {}
    try:
        assert client.put("/admin/config/base", headers=admin, json={**b, "buttons": {"Home": {"Find people": False}}}).status_code == 200
        assert client.get("/app-config", headers=riya).json()["buttons"] == {"Home": {"Find people": False}}
        assert client.put("/admin/config/base", headers=admin, json={**b, "buttons": {"Home": {"Sign out": False}}}).status_code in (400, 422)
    finally: assert client.put("/admin/config/base", headers=admin, json=b).status_code == 200


def test_the_list_is_for_staff(client, admin, riya):
    assert client.get("/admin/buttons", headers=riya).status_code == 403
    s = client.get("/admin/buttons", headers=admin).json()["screens"]; parts = {x["part"] for x in s}
    assert {"Home", "Profile", "AdsWebsite"} <= parts and sum(len(x["buttons"]) for x in s) > 3000
    assert all(x["screen"] == "*" or x["screen"] == x["part"] for x in s) and all(b["must"] for x in s if x["essential"] for b in x["buttons"])
