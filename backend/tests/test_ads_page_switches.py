"""vibeloop7's admin-switch audit: released Ads Manager pages have their own switch, ON by default; off, the server refuses their calls."""
import pytest
from app.cache import cache
from app.config_resolver import BASE
from tests.test_ad_creatives import setup, fake_provider  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")


def test_page_switches(client, admin, riya, monkeypatch):
    setup(client, admin, riya)
    for k in ("adworks.compose", "adworks.audiences", "adworks.installs", "adworks.creativeLibrary", "adworks.team", "adworks.hushLanding", "adworks.leadsInbox", "adworks.placeRadius"): assert BASE["features"][k] is True
    assert client.get("/business/audiences", headers=riya).status_code == 200 and client.get("/business/creatives", headers=riya).status_code == 200
    monkeypatch.setitem(BASE["features"], "adworks.audiences", False); monkeypatch.setitem(BASE["features"], "adworks.creativeLibrary", False); cache.clear()
    assert client.get("/business/audiences", headers=riya).status_code == 404 and client.post("/business/audiences", headers=riya, json={"name": "Local buyers", "targeting": {}}).status_code == 404
    assert client.get("/business/creatives", headers=riya).status_code == 404
    assert client.delete("/business/audiences/aud_none", headers=riya).status_code == 404      # still reaches its own check (not found), not the switch
    assert client.get("/business/leads", headers=riya).status_code == 200
    monkeypatch.setitem(BASE["features"], "adworks.leadsInbox", False); cache.clear()
    assert client.get("/business/leads", headers=riya).status_code == 404
    from app.db import SessionLocal
    from app.routes_advertisers import radius_policy
    with SessionLocal() as db: on = radius_policy(db)["enabled"]
    monkeypatch.setitem(BASE["features"], "adworks.placeRadius", False); cache.clear()
    with SessionLocal() as db: assert radius_policy(db)["enabled"] is False      # the Switch Desk closes radius targeting whatever the policy says
    assert on in (True, False)


def test_radius_setting_kept_while_the_switch_is_off(client, admin, monkeypatch):
    """bg vibeloop8: saving one radius setting while adworks.placeRadius is off must not store enabled false."""
    assert client.put("/admin/ads/policy", headers=admin, json={"radius": {"enabled": True}}).status_code == 200
    monkeypatch.setitem(BASE["features"], "adworks.placeRadius", False); cache.clear()
    assert client.put("/admin/ads/policy", headers=admin, json={"radius": {"minKm": 5}}).status_code == 200
    monkeypatch.setitem(BASE["features"], "adworks.placeRadius", True); cache.clear()
    from app.db import SessionLocal
    from app.routes_advertisers import radius_policy
    with SessionLocal() as db: r = radius_policy(db)
    assert r["enabled"] is True and r["minKm"] == 5
