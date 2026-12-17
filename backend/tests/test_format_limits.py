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


def test_a_story_of_three_pages_is_looked_at_page_by_page_and_paid_once(client, admin, riya, monkeypatch):
    from app.config_resolver import BASE
    from app.db import SessionLocal
    from app import models_ads as A
    from tests.conftest import login
    from tests.test_ad_creatives import go_live
    monkeypatch.setitem(BASE["features"], "adStoryPages", True)
    a, cp = setup(client, admin, riya, placements=["blinks"]); ids = [upload(client, riya) for _ in range(3)]
    body = lambda last: {"format": "blink", "title": "Fresh dosa", "media": [{"mediaId": i, "headline": h} for i, h in zip(ids, ("Soft", "Crisp", last))]}
    bad = client.post(f"/business/campaigns/{cp['id']}/creatives", json=body("Guaranteed returns"), headers=riya).json(); assert any(f["code"] == "blocked_term" for f in bad["safety"]["flags"])      # words on a page are read too
    cr = client.put(f"/business/creatives/{bad['id']}", json=body("Hot"), headers=riya).json()
    assert client.post(f"/business/creatives/{cr['id']}/submit", headers=riya).json()["status"] == "pending"
    say = lambda **k: client.post(f"/admin/ads/creatives/{cr['id']}/review", json={"action": "approve", **k}, headers=admin)
    assert say().status_code == 409 and say(seen=ids[:2]).status_code == 409 and say(seen=ids[::-1]).status_code == 409      # every page, in its order
    r = say(seen=ids); assert r.status_code == 200 and r.json()["status"] == "approved", r.text
    go_live(client, admin, riya, cp); v = login(client, "u5@demo.vibeloop.app"); ad = client.get("/ads/slot?place=blinks", headers=v).json()["ad"]
    assert [m["mediaId"] for m in ad["creative"]["media"]] == ids and ad["label"]
    def spent():
        db = SessionLocal(); c = db.get(A.Campaign, cp["id"]); x = (c.spent, db.query(A.AdEvent).filter(A.AdEvent.campaign_id == c.id, A.AdEvent.kind == "impression").count()); db.close(); return x
    def event(t): return client.post(f"/ads/campaigns/{cp['id']}/event", json={"type": t, "session": "s1", "token": ad["token"]}, headers=v)
    assert event("impression").json()["counted"]; one = spent(); assert one[0] > 0 and one[1] == 1
    for t in ("view", "impression", "complete", "impression"): event(t)      # three pages, one showing
    assert spent() == one
