"""R170 (c): named ad zones (adZones, OFF): a zone-only campaign shows only inside its zone; a zone's own lists override; off = nothing;
daily cap; examples are never switched on by code."""
import pytest
from app.db import SessionLocal
from app import models as M
from app.config_resolver import BASE
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")


def where(uid, state, pin=""):
    with SessionLocal() as db:
        u = db.get(M.User, uid); u.state = state; u.profile = {**(u.profile or {}), "pin": pin, "country": "IN"}; db.commit()


def test_zones(client, admin, riya, monkeypatch):
    from app.cache import cache
    from tests.test_acceptance_vibe_reach import live
    zone = {"name": "Karnataka test", "area": {"states": ["KA"]}, "reason": "a test zone for the review"}
    assert client.put("/admin/adzones/z_ka", headers=admin, json=zone).status_code == 404            # OFF
    monkeypatch.setitem(BASE["features"], "adZones", True); cache.clear()
    assert client.put("/admin/adzones/z_ka", headers=riya, json=zone).status_code == 403
    assert client.put("/admin/adzones/z_ka", headers=admin, json={**zone, "area": {}}).status_code == 400
    z = client.put("/admin/adzones/z_ka", headers=admin, json=zone).json(); assert z["on"] is False                # saved OFF
    c = live(client, admin, riya, targeting={"zones": ["z_ka"]})
    inside, outside = login(client, "u5@demo.vibeloop.app"), login(client, "u6@demo.vibeloop.app"); where("u5", "KA"); where("u6", "TN")
    slot = lambda h: (client.get("/ads/slot?place=feed", headers=h).json()["ad"] or {}).get("campaignId")
    assert slot(inside) is None                                                              # the zone is off
    client.put("/admin/adzones/z_ka", headers=admin, json={**zone, "on": True}); cache.clear()
    assert slot(inside) == c["id"] and slot(outside) is None                                  # only inside its zone
    client.put("/admin/adzones/z_ka", headers=admin, json={**zone, "on": True, "placements": ["explore"]}); cache.clear()
    assert slot(inside) is None                                                              # the zone's own placement list wins
    assert client.get("/admin/adzones", headers=admin).json()["zones"][0]["id"] == "z_ka"
    assert client.post("/business/campaigns", headers=riya, json={"name": "x", "budget": 100000, "startAt": 1, "endAt": 2, "targeting": {"zones": ["z_nowhere"]}}).status_code == 400
