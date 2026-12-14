"""L1549 ad groups: OFF = 404 and delivery as before; a group only narrows its campaign (placements, language, on/off); one group per creative."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.conftest import login
from app.config_resolver import BASE
from app.cache import cache
from tests.test_ad_creatives import setup, go_live, upload, fake_provider  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")


def test_groups(client, admin, riya, monkeypatch):
    _, cp = setup(client, admin, riya); go_live(client, admin, riya, cp)
    url = f"/business/campaigns/{cp['id']}/groups"
    assert client.get(url, headers=riya).status_code == 404                     # OFF
    base = f"/business/campaigns/{cp['id']}/creatives"
    cr = client.post(base, json={"format": "image", "cta": "Learn more", "url": "https://dosa.example.com", "title": "Tamil dosa", "media": [{"mediaId": upload(client, riya)}]}, headers=riya).json()
    client.post(f"/business/creatives/{cr['id']}/submit", headers=riya); client.post(f"/admin/ads/creatives/{cr['id']}/review", json={"action": "approve"}, headers=admin)
    v = login(client, "u5@demo.vibeloop.app")
    assert client.get("/ads/slot?place=feed", headers=v).json()["ad"]           # runs as before
    monkeypatch.setitem(BASE["features"], "adGroups", True); cache.clear()
    assert client.put(url, json={"groups": [{"name": "Wide", "placements": ["nowhere"], "creatives": [cr["id"]]}]}, headers=riya).status_code == 400   # not the campaign's
    assert client.put(url, json={"groups": [{"name": "A", "creatives": [cr["id"]]}, {"name": "B", "creatives": [cr["id"]]}]}, headers=riya).status_code == 400   # one group each
    assert client.put(url, json={"groups": [{"name": "X", "creatives": ["crv_other"]}]}, headers=riya).status_code == 400
    assert client.put(url, json={"groups": [{"name": "X", "targeting": {"countries": ["US"]}, "creatives": [cr["id"]]}]}, headers=riya).status_code == 400   # can't widen or re-target
    with SessionLocal() as db: lang = (db.get(M.User, "u5").profile or {}).get("lang") or "en"
    other = "ta" if lang != "ta" else "hi"
    g = client.put(url, json={"groups": [{"name": "Tamil", "targeting": {"langs": [other]}, "creatives": [cr["id"]]}]}, headers=riya)
    assert g.status_code == 200 and g.json()["groups"][0]["id"].startswith("g_")
    assert client.get("/ads/slot?place=feed", headers=login(client, "u5@demo.vibeloop.app")).json()["ad"] is None   # the group narrows: not this viewer's language
    gid = g.json()["groups"][0]["id"]
    client.put(url, json={"groups": [{"id": gid, "name": "Tamil", "on": False, "creatives": [cr["id"]]}]}, headers=riya)
    assert client.get("/ads/slot?place=feed", headers=login(client, "u5@demo.vibeloop.app")).json()["ad"] is None   # group off
    client.put(url, json={"groups": []}, headers=riya)
    assert client.get("/ads/slot?place=feed", headers=login(client, "u5@demo.vibeloop.app")).json()["ad"]           # in no group: runs
