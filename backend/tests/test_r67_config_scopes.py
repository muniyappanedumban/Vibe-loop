"""R67 part 1: scoped layers (role, city, device, app version, user) on the ONE config system; a person's layer can only turn OFF
(the admin's master OFF wins); the effective value is staff-only for others and own-only for a person; drafts publish with a reason."""
import pytest
from app import config
from app.config_resolver import BASE, validate_layer
from tests.conftest import login


@pytest.fixture(autouse=True)
def fresh(monkeypatch): monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)


def test_layer_keys_and_the_persons_layer_shape():
    for k in ("role:creator", "city:dharmapuri", "device:android", "appver:1.4", "user:usr_riya"): assert validate_layer(k, {"features": {}}, {}) is None, k
    assert validate_layer("device:symbian", {}, {}) and validate_layer("user:usr_riya", {"theme": {}}, {})
    assert validate_layer("user:usr_riya", {"limits": {"cooldownSec": 0}}, {})            # never limits: some are looser when lower
    assert validate_layer("base", ["not", "a", "dict"], {}) == "Layer must be a JSON object"


def test_a_strange_app_version_is_ignored_not_cached(client, riya):
    for v in ("1" * 500, "x.y", "1.2.3.4.5"):
        r = client.get("/app-config", headers={**riya, "x-platform": "android", "x-app-version": v[:12]}); assert r.status_code == 200
        assert "appVersion" not in r.json()["resolvedFor"]


def test_a_persons_layer_doesnt_bump_the_global_version(client, admin):
    v0 = client.get("/admin/config/layers", headers=admin).json()["version"]
    client.put("/admin/config/user:u3", headers=admin, json={"features": {"polls": False}})
    assert client.get("/admin/config/layers", headers=admin).json()["version"] == v0


def test_scopes_apply_in_order(client, admin, riya):
    assert client.put("/admin/config/device:android", headers=admin, json={"limits": {"maxGroupSize": 30}}).status_code == 200
    assert client.put("/admin/config/appver:2.0", headers=admin, json={"limits": {"maxGroupSize": 40}}).status_code == 200
    g = lambda h: client.get("/app-config", headers={**riya, **h}).json()["limits"]["maxGroupSize"]
    assert g({"x-platform": "android", "x-app-version": "1.9"}) == 30 and g({"x-platform": "android", "x-app-version": "2.1"}) == 40 and g({"x-platform": "ios"}) != 30


def test_a_persons_layer_never_switches_on_what_the_master_has_off(client, admin, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "chatGames", False)
    assert client.put("/admin/config/user:usr_riya", headers=admin, json={"features": {"chatGames": True, "polls": False}}).status_code == 200
    f = client.get("/app-config", headers=riya).json()["features"]
    assert f["chatGames"] is False and f["polls"] is False                       # ON ignored (master OFF wins), OFF applied
    e = client.get("/admin/config/effective?userId=usr_riya&path=features.polls", headers=admin).json()
    assert e["value"] is False and e["decidedBy"] == "user:usr_riya"
    e = client.get("/admin/config/effective?userId=usr_riya&path=features.chatGames", headers=admin).json()
    assert e["value"] is False and e["decidedBy"] != "user:usr_riya"


def test_effective_is_staff_only_for_others_and_own_for_a_person(client, admin, riya):
    client.put("/admin/config/user:u2", headers=admin, json={"features": {"polls": False}})
    assert client.get("/admin/config/effective?userId=u2&path=features.polls", headers=riya).status_code == 403
    mine = client.get("/me/config/effective?path=features.polls", headers=login(client, "u2@demo.vibeloop.app")).json()
    assert mine == {"path": "features.polls", "value": False, "decidedBy": "you"}
    other = client.get("/me/config/effective?path=features.polls", headers=riya).json()
    assert other["decidedBy"] != "you" and "layersAsked" not in other           # nothing about anybody else's layers


def test_draft_preview_publish_with_a_reason(client, admin):
    assert client.put("/admin/config/role:creator/draft", headers=admin, json={"limits": {"maxGroupSize": 77}}).status_code == 200
    assert client.get("/admin/config/layers", headers=admin).json()["layers"].get("role:creator") is None       # not live
    assert client.post("/admin/config/role:creator/publish", headers=admin, json={"reason": "no"}).status_code == 422
    r = client.post("/admin/config/role:creator/publish", headers=admin, json={"reason": "creators get bigger groups"}); assert r.status_code == 200
    assert client.get("/admin/config/layers", headers=admin).json()["layers"]["role:creator"] == {"limits": {"maxGroupSize": 77}}
    assert client.get("/admin/config/role:creator/draft", headers=admin).json()["draft"] is None


def test_the_tree_reads_what_exists(client, admin):
    t = client.get("/admin/config/tree", headers=admin).json(); assert t["modules"] and all("features" in m for m in t["modules"])
