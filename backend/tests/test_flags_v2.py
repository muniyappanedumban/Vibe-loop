from tests.conftest import login
from app.flags_enforce import flag_for, NEW_FLAGS


def _set(client, admin, **flags):
    r = client.put("/admin/config/base", headers=admin, json={"features": flags}); assert r.status_code == 200, r.text


def test_new_flags_default_on(client):
    f = client.get("/app-config").json()["features"]
    for k in NEW_FLAGS: assert f[k] is True, k


def test_rule_table():
    assert flag_for("GET", "/search/v2") == "searchV2"
    assert flag_for("GET", "/users/u1/highlights") == "highlights"
    assert flag_for("PATCH", "/comments/c1") == "commentsV2"
    assert flag_for("DELETE", "/comments/c1") is None          # deleting your own comment is never gated
    assert flag_for("GET", "/admin/stickers") is None            # staff routes are never gated
    assert flag_for("GET", "/feed") is None
    assert flag_for("GET", "/me/earnings/ledger") == "money"
    assert flag_for("GET", "/admin/ledger/x") is None


def test_switch_off_blocks_route_and_back_on(client, riya, admin):
    assert client.get("/me/wellbeing", headers=riya).status_code == 200
    _set(client, admin, wellbeing=False)
    r = client.get("/me/wellbeing", headers=riya)
    assert r.status_code == 403 and r.json()["feature"] == "wellbeing"
    assert client.get("/app-config", headers=riya).json()["features"]["wellbeing"] is False   # app hides it too
    _set(client, admin, wellbeing=True)
    assert client.get("/me/wellbeing", headers=riya).status_code == 200


def test_search_v2_switch(client, riya, admin):
    assert client.get("/search/v2?q=riya", headers=riya).status_code == 200
    _set(client, admin, searchV2=False)
    assert client.get("/search/v2?q=riya", headers=riya).status_code == 403
    assert client.get("/me/search-history", headers=riya).status_code == 403
    assert client.get("/search?q=riya", headers=riya).status_code == 200   # classic search keeps working


def test_admin_routes_unaffected_when_off(client, admin):
    _set(client, admin, blinkStickers=False, copyrightFlow=False)
    assert client.get("/admin/stickers", headers=admin).status_code == 200
