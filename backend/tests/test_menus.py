"""EM-05: server-driven menus (top, drawer, quick actions, profile, settings, floating) with safe validation."""
from app import config_resolver as R


def put(client, admin, key, body):
    return client.put(f"/admin/config/{key}", headers=admin, json=body)


def test_defaults_and_validation(client, admin):
    cfg = client.get("/app-config").json()
    assert [i["key"] for i in cfg["menus"]["profile"]][-1] == "settings" and cfg["menus"]["floating"]["enabled"] is False
    v = lambda m: R.validate_menus(m)  # noqa: E731
    assert v({"top": [{"key": "x", "route": "settings"}]})                                  # lower-case route
    assert v({"drawer": [{"key": "site", "url": "http://example.org"}]})                    # not https
    assert v({"drawer": [{"key": "site", "url": "https://evil.example"}]})                  # not allowed
    assert v({"drawer": [{"key": "site", "url": "https://shopkart.store/help"}], "allowedDomains": ["shopkart.store"]}) is None
    assert v({"quick": [{"key": f"k{i}", "route": "Home"} for i in range(13)]})              # too many
    assert v({"top": [{"key": "x", "label": "", "route": "Home"}]})
    assert v({"top": [{"key": "x", "route": "Home", "onClick": "js"}]})                      # unknown field
    assert v({"floating": {"enabled": True, "route": "CreateHub"}}) is None
    assert v({"profile": [{"key": "x", "action": "rm -rf"}]})
    assert len(client.get("/app-config").json()["menus"]["settings"]) == 18


def test_layer_cant_hide_settings_and_lang_labels(client, admin):
    from app.db import SessionLocal
    with SessionLocal() as db:
        ex = R.layers(db)
    bad = {"menus": {"profile": [{"key": "settings", "enabled": False}]}}
    assert R.validate_layer("zone:IN-SOUTH", bad, ex) and "Control Room" in R.validate_layer("zone:IN-SOUTH", bad, ex)
    ok = {"menus": {"profile": [{"key": "keepers", "label": "Saved"}], "quick": [{"key": "live", "enabled": False}]}}
    assert R.validate_layer("zone:IN-SOUTH", ok, ex) is None
    cfg = R.resolve_with({"base": {}, "zone:IN-SOUTH": ok, "lang:ta": {"languages": {"strings": {"menu.profile.keepers": "சேமித்தவை"}}}}, "IN", "IN-SOUTH", "starter", "ta")
    prof = {i["key"]: i for i in cfg["menus"]["profile"]}
    assert prof["keepers"]["label"] == "சேமித்தவை" and prof["hush"]["action"] == "openHush" and len(prof) == 16 and prof["settings"]["enabled"] is True
    assert {i["key"]: i for i in cfg["menus"]["quick"]}["live"]["enabled"] is False


def test_back_navigation_config(client, admin):
    assert client.get("/app-config").json()["menus"]["back"] == {"home": "confirm", "hush": "glow"}
    for bad in ({"home": "fly"}, {"hush": "exit"}, {"other": 1}):
        assert client.put("/admin/config/base", headers=admin, json={"menus": {"back": bad}}).status_code == 400, bad
    assert client.put("/admin/config/base", headers=admin, json={"menus": {"back": {"home": "firstTab"}}}).status_code == 200
    assert client.get("/app-config").json()["menus"]["back"]["home"] == "firstTab"
