"""R90 (owner docs ADV §07): three more ad formats — event, group invite, banner. Each starts OFF (Promotion Centre format switch) and
is served only after marketing turns it on, after staff approve the creative, and only while it still holds (an event not yet started;
a group still public)."""
from app.db import SessionLocal
from app import models as M
from tests.conftest import login
from tests.test_ad_creatives import setup, go_live, upload, fake_provider  # noqa: F401
import pytest
pytestmark = pytest.mark.usefixtures("dated")
DAY = 86_400_000


def _approve(c, admin, h, cp, body):
    r = c.post(f"/business/campaigns/{cp['id']}/creatives", json=body, headers=h); assert r.status_code == 200, r.text
    cr = r.json(); assert c.post(f"/business/creatives/{cr['id']}/submit", headers=h).status_code == 200
    assert c.post(f"/admin/ads/creatives/{cr['id']}/review", json={"action": "approve"}, headers=admin).status_code == 200
    return cr


def test_new_formats_are_off_by_default(client, admin):
    f = client.get("/admin/promotions/settings", headers=admin).json()["formats"]
    assert f["event"] is False and f["group_invite"] is False and f["banner_ad"] is False
    assert f["image"] is True and f["banner"] is True     # the old ones are untouched


def test_event_ad_validation_and_serving(client, admin, riya):
    a, cp = setup(client, admin, riya); go_live(client, admin, riya, cp)
    base = f"/business/campaigns/{cp['id']}/creatives"; img = upload(client, riya); now = M.now_ms()
    assert client.post(base, json={"format": "event", "media": [{"mediaId": img}], "event": {"name": "Dosa fest", "place": "Dharmapuri", "startAt": now - DAY}}, headers=riya).status_code == 400
    assert client.post(base, json={"format": "event", "media": [{"mediaId": img}], "event": {"name": "Dosa fest", "startAt": now + DAY}}, headers=riya).status_code == 400
    assert client.post(base, json={"format": "image", "media": [{"mediaId": img}], "cta": "Join group"}, headers=riya).status_code == 400
    cr = _approve(client, admin, riya, cp, {"format": "event", "cta": "Book now", "media": [{"mediaId": img}], "event": {"name": "Dosa fest", "place": "Dharmapuri", "startAt": now + DAY}})
    v = login(client, "u5@demo.vibeloop.app")
    assert client.get("/ads/slot?place=feed", headers=v).json()["ad"] is None          # format still OFF
    client.put("/admin/promotions/settings", json={"formats": {"event": True}}, headers=admin)
    s = client.get("/ads/slot?place=feed", headers=v).json()["ad"]
    assert s and s["creative"]["event"]["name"] == "Dosa fest"
    from app.routes_ad_creatives import AdCreative
    db = SessionLocal(); x = db.get(AdCreative, cr["id"]); x.lead_form = {"event": {**x.lead_form["event"], "startAt": now - 1000}}; db.commit(); db.close()
    assert client.get("/ads/slot?place=feed", headers=login(client, "u6@demo.vibeloop.app")).json()["ad"] is None   # started: no longer shown


def test_group_invite_only_for_a_public_group_the_business_runs(client, admin, riya):
    a, cp = setup(client, admin, riya); go_live(client, admin, riya, cp)
    base = f"/business/campaigns/{cp['id']}/creatives"; img = upload(client, riya)
    gid = client.post("/conv", headers=riya, json={"members": ["u2", "u3"], "title": "Dosa lovers"}).json()["id"]
    body = {"format": "group_invite", "cta": "Join group", "media": [{"mediaId": img}], "groupId": gid}
    assert client.post(base, json=body, headers=riya).status_code == 400                # private: never advertised
    db = SessionLocal(); c = db.get(M.Conv, gid); c.visibility, c.category = "public", "food"; db.commit(); db.close()
    u2 = login(client, "u2@demo.vibeloop.app")
    gid2 = client.post("/conv", headers=u2, json={"members": ["u3", "u4"], "title": "Not hers"}).json()["id"]
    db = SessionLocal(); c = db.get(M.Conv, gid2); c.visibility = "public"; db.commit(); db.close()
    assert client.post(base, json={**body, "groupId": gid2}, headers=riya).status_code == 400   # someone else's group
    _approve(client, admin, riya, cp, body)
    client.put("/admin/promotions/settings", json={"formats": {"group_invite": True}}, headers=admin)
    v = login(client, "u5@demo.vibeloop.app")
    s = client.get("/ads/slot?place=feed", headers=v).json()["ad"]
    assert s and s["creative"]["group"] == {"id": gid, "title": "Dosa lovers", "category": "food"}
    from app.routes_ad_creatives import AdCreative, _group_card
    from sqlalchemy import select
    db = SessionLocal(); cr = db.scalars(select(AdCreative).where(AdCreative.format == "group_invite")).first(); c = db.get(M.Conv, gid)
    assert _group_card(db, cr) is not None
    c.state = {**(c.state or {}), "_g": {**((c.state or {}).get("_g") or {}), "owner": "u2", "admins": []}}; db.flush()
    assert _group_card(db, cr) is None                                   # handed the group over: her ad stops (rolled back)
    db.rollback(); db.close()
    db = SessionLocal(); c = db.get(M.Conv, gid); c.visibility = "private"; db.commit(); db.close()
    assert client.get("/ads/slot?place=feed", headers=login(client, "u6@demo.vibeloop.app")).json()["ad"] is None   # went private: stops


def test_banner_ad_short_line(client, admin, riya):
    a, cp = setup(client, admin, riya); go_live(client, admin, riya, cp)
    base = f"/business/campaigns/{cp['id']}/creatives"; img = upload(client, riya)
    assert client.post(base, json={"format": "banner_ad", "media": [{"mediaId": img}], "title": "x" * 41}, headers=riya).status_code == 400
    _approve(client, admin, riya, cp, {"format": "banner_ad", "media": [{"mediaId": img}], "title": "Hot dosa, 7–10 am"})
    v = login(client, "u5@demo.vibeloop.app")
    assert client.get("/ads/slot?place=feed", headers=v).json()["ad"] is None
    client.put("/admin/promotions/settings", json={"formats": {"banner_ad": True}}, headers=admin)
    assert client.get("/ads/slot?place=feed", headers=v).json()["ad"]["format"] == "banner_ad"
