"""R169 §2.16: staff set per-format limits, only ever tighter than the code's; creative checks follow them."""
import pytest
from tests.test_ad_creatives import setup, upload, fake_provider  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")


def test_limits(client, admin, riya):
    a, cp = setup(client, admin, riya); base = f"/business/campaigns/{cp['id']}/creatives"; img = upload(client, riya)
    lim = client.get("/admin/ads/format-limits", headers=admin).json(); assert lim["limits"]["carousel"]["mediaMax"] == 10 and lim["limits"]["video"]["maxSec"] == 60
    assert client.put("/admin/ads/format-limits", headers=riya, json={"limits": {}, "reason": "try"}).status_code == 403
    r = client.put("/admin/ads/format-limits", headers=admin, json={"limits": {"image": {"titleMax": 20}, "video": {"maxSec": 999}}, "reason": "shorter image headlines"}).json()
    assert r["limits"]["image"]["titleMax"] == 20 and r["limits"]["video"]["maxSec"] == 60          # never looser than the code
    body = {"format": "image", "media": [{"mediaId": img}], "url": "https://dosa.example.in"}
    assert client.post(base, json={**body, "title": "A headline that is far too long"}, headers=riya).status_code == 400
    assert client.post(base, json={**body, "title": "Fresh dosa"}, headers=riya).status_code == 200


def test_story_pages(client, admin, riya, monkeypatch):
    """A story ad has one page while adStoryPages is OFF; on, up to what staff allow, never more than five."""
    from app.config_resolver import BASE
    assert BASE["features"]["adStoryPages"] is False
    a, cp = setup(client, admin, riya, placements=["blinks"])
    base = f"/business/campaigns/{cp['id']}/creatives"; m = [{"mediaId": upload(client, riya)} for _ in range(3)]
    def put(n): return client.post(base, json={"format": "blink", "title": "Fresh dosa", "media": m[:n]}, headers=riya)
    assert put(2).status_code == 400 and put(1).status_code == 200
    monkeypatch.setitem(BASE["features"], "adStoryPages", True)
    r = put(3); assert r.status_code == 200 and len(r.json()["media"]) == 3, r.text
    lim = client.get("/admin/ads/format-limits", headers=admin).json()["limits"]; assert lim["blink"]["mediaMax"] == 5
    got = client.put("/admin/ads/format-limits", headers=admin, json={"limits": {"blink": {"mediaMax": 2}}, "reason": "two pages are enough"}).json(); assert got["limits"]["blink"]["mediaMax"] == 2
    assert put(3).status_code == 400 and put(2).status_code == 200
