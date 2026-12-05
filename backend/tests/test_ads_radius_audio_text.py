"""vlq #346 (owner 28 Nov): point + radius targeting (admin range / off), audio ads, text ads in templates."""
from app.db import SessionLocal
from app import models as M
from tests.conftest import login
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # a business account is for known adults (as test_ad_creatives)
from tests.test_ad_creatives import setup, go_live, upload, fake_provider  # noqa: F401  (fixture re-export)

@pytest.fixture(autouse=True)
def place_gate_open(monkeypatch):
    """Owner 4 Dec: serving by place also asks the one place gate (location_gate.allowed, tested in test_location_gate). Open here; closed on purpose below."""
    from app import location_gate
    monkeypatch.setattr(location_gate, "allowed", lambda db, u: True)

CBE = {"lat": 11.0168, "lng": 76.9558, "km": 10, "label": "Coimbatore"}

def audio(owner, dur):
    db = SessionLocal(); mid = M.nid("a").replace("_", ""); db.add(M.MediaFile(id=mid, owner_id=owner, mime="audio/mpeg", size=10, kind="audio", duration_sec=dur)); db.commit(); db.close()
    return mid

def viewer(client, admin, agreed=True):
    """The viewer's point counts only for a person who agreed to personalised ads, while the admin has them on (R32; vibeloop3 MED)."""
    assert client.put("/admin/ads/policy", json={"personalization": True}, headers=admin).status_code in (200, 202)
    with SessionLocal() as db:
        u = db.get(M.User, "u5"); u.social = {**(u.social or {}), "adPrefs": {"personalized": agreed}}; db.commit()
    return login(client, "u5@demo.vibeloop.app")

def radius_on(client, admin):
    assert client.put("/admin/ads/policy", json={"radius": {"enabled": True}}, headers=admin).status_code == 200

def test_radius_validation_and_policy(client, admin, riya):
    a, cp = setup(client, admin, riya)
    put = lambda t: client.put(f"/business/campaigns/{cp['id']}", json={**{k: cp[k] for k in ("name", "type", "budget")}, "startAt": cp["startAt"], "endAt": cp["endAt"],
                                                                          "placements": ["feed"], "targeting": t}, headers=riya)
    assert put({"radius": CBE}).status_code == 400 and "turned off" in put({"radius": CBE}).json()["detail"]   # OFF by default (owner 1 Dec)
    radius_on(client, admin)
    assert put({"radius": {**CBE, "km": 500}}).status_code == 400                     # beyond 100 km default
    assert put({"radius": {"lat": 51.5, "lng": -0.1, "km": 5}}).status_code == 400    # outside India
    assert put({"radius": {"lat": 11}}).status_code == 400
    r = put({"radius": CBE}); assert r.status_code == 200, r.text
    client.put("/admin/ads/policy", json={"radius": {"enabled": False}}, headers=admin)
    assert put({"radius": CBE}).status_code == 400 and "turned off" in put({"radius": CBE}).json()["detail"]

def test_radius_serves_only_inside_the_circle(client, admin, riya):
    a, cp = setup(client, admin, riya)
    radius_on(client, admin)
    body = {**{k: cp[k] for k in ("name", "type", "budget")}, "startAt": cp["startAt"], "endAt": cp["endAt"], "placements": ["feed"], "targeting": {"radius": CBE}}
    assert client.put(f"/business/campaigns/{cp['id']}", json=body, headers=riya).status_code == 200
    go_live(client, admin, riya, cp)
    v = viewer(client, admin)
    assert client.get("/ads/slot?place=feed", headers=v).json()["ad"] is None                        # no location sent → not shown
    assert client.get("/ads/slot?place=feed&lat=13.08&lng=80.27", headers=v).json()["ad"] is None    # Chennai, ~400 km away
    assert client.get("/ads/slot?place=feed&lat=11.02&lng=76.96", headers=v).json()["ad"]["campaignId"] == cp["id"]

def test_audio_and_text_formats(client, admin, riya):
    a, cp = setup(client, admin, riya)
    base = f"/business/campaigns/{cp['id']}/creatives"
    assert client.post(base, json={"format": "audio", "media": [{"mediaId": upload(client, riya)}]}, headers=riya).status_code == 400   # no sound
    assert client.post(base, json={"format": "audio", "media": [{"mediaId": audio(a["ownerId"], 90)}]}, headers=riya).status_code == 400  # too long
    r = client.post(base, json={"format": "audio", "title": "Dosa jingle", "url": "https://dosa.example.in", "media": [{"mediaId": audio(a["ownerId"], 30)}, {"mediaId": upload(client, riya)}]}, headers=riya)
    assert r.status_code == 200, r.text; assert r.json()["placements"] == ["feed", "explore"]
    assert r.json()["media"][0]["url"].endswith(".mp3")      # the name the sound is stored under
    assert client.post(base, json={"format": "text", "title": "Hi", "body": "short"}, headers=riya).status_code == 400
    assert client.post(base, json={"format": "text", "title": "Now hiring", "body": "Cooks wanted in Gandhipuram.", "style": "neon"}, headers=riya).status_code == 400
    t = client.post(base, json={"format": "text", "title": "Now hiring", "body": "Cooks wanted in Gandhipuram, apply today.", "style": "hiring"}, headers=riya)
    assert t.status_code == 200, t.text
    assert t.json()["style"] == "hiring" and t.json()["media"] == []
    assert client.post(base, json={"format": "text", "title": "Now hiring", "body": "Cooks wanted today please.", "media": [{"mediaId": upload(client, riya)}]}, headers=riya).status_code == 400

def _live(client, admin, riya, targeting):
    a, cp = setup(client, admin, riya)
    body = {**{k: cp[k] for k in ("name", "type", "budget")}, "startAt": cp["startAt"], "endAt": cp["endAt"], "placements": ["feed"], "targeting": targeting}
    r = client.put(f"/business/campaigns/{cp['id']}", json=body, headers=riya); return cp, r

def test_annulus_ring(client, admin, riya):
    radius_on(client, admin); cp, r = _live(client, admin, riya, {"radius": {**CBE, "km": 50, "minKm": 20}}); assert r.status_code == 200, r.text
    go_live(client, admin, riya, cp); v = viewer(client, admin)
    assert client.get("/ads/slot?place=feed&lat=11.02&lng=76.96", headers=v).json()["ad"] is None              # centre: inside the hole
    assert client.get("/ads/slot?place=feed&lat=11.30&lng=76.96", headers=v).json()["ad"]["campaignId"] == cp["id"]  # ~31 km: in the ring

def test_polygon_area(client, admin, riya):
    a, cp = setup(client, admin, riya); radius_on(client, admin)
    put = lambda t: client.put(f"/business/campaigns/{cp['id']}", json={**{k: cp[k] for k in ("name", "type", "budget")}, "startAt": cp["startAt"], "endAt": cp["endAt"],
                                                                          "placements": ["feed"], "targeting": t}, headers=riya)
    sq = [[10.9, 76.8], [10.9, 77.1], [11.2, 77.1], [11.2, 76.8]]
    assert put({"polygon": {"points": [[11, 76], [11.1, 76]]}}).status_code == 400
    assert put({"polygon": {"points": sq}, "radius": CBE}).status_code == 400
    assert put({"polygon": {"points": [[51, 0], [51, 1], [52, 1]]}}).status_code == 400
    r = put({"polygon": {"points": sq, "label": "CBE box"}}); assert r.status_code == 200, r.text
    go_live(client, admin, riya, cp); v = viewer(client, admin)
    assert client.get("/ads/slot?place=feed&lat=11.02&lng=76.96", headers=v).json()["ad"]["campaignId"] == cp["id"]
    assert client.get("/ads/slot?place=feed&lat=12.97&lng=77.59", headers=v).json()["ad"] is None              # Bengaluru, outside


def test_no_consent_means_the_point_is_ignored(client, admin, riya):
    a, cp = setup(client, admin, riya); radius_on(client, admin)
    body = {**{k: cp[k] for k in ("name", "type", "budget")}, "startAt": cp["startAt"], "endAt": cp["endAt"], "placements": ["feed"], "targeting": {"radius": CBE}}
    assert client.put(f"/business/campaigns/{cp['id']}", json=body, headers=riya).status_code == 200
    go_live(client, admin, riya, cp); v = viewer(client, admin, agreed=False)
    assert client.get("/ads/slot?place=feed&lat=11.02&lng=76.96", headers=v).json()["ad"] is None   # right there, but never agreed

def test_a_map_area_is_never_tiny_and_the_point_is_not_logged(client, admin, riya):
    a, cp = setup(client, admin, riya); radius_on(client, admin)
    put = lambda t: client.put(f"/business/campaigns/{cp['id']}", json={**{k: cp[k] for k in ("name", "type", "budget")}, "startAt": cp["startAt"], "endAt": cp["endAt"], "placements": ["feed"], "targeting": t}, headers=riya)
    house = [[11.0168, 76.9558], [11.0170, 76.9558], [11.0170, 76.9561]]   # a few metres: could single out one home
    assert put({"polygon": {"points": house}}).status_code == 400
    sliver = [[11.0, 76.9], [11.3, 77.2], [11.3001, 77.2001]]   # a wide box (~45 km) but almost no area
    assert put({"polygon": {"points": sliver}}).status_code == 400 and "km²" in put({"polygon": {"points": sliver}}).json()["detail"]
    from app.logsafe import redact
    assert "11.02" not in redact("GET /ads/slot?place=feed&lat=11.02&lng=76.96 200") and "76.96" not in redact("lat=11.02&lng=76.96")
    assert client.get(f"/business/account", headers=riya).json()["policy"]["radius"]["enabled"] is True


def test_location_ads_need_the_gate_an_adult_and_no_block(client, admin, riya, monkeypatch):
    """Owner 4 Dec: ads use people's place, by city or an area (about 1 km), never for under-18s, only while the place gate is open; vibeloop4: blocks hold."""
    from app import location_gate
    a, cp = setup(client, admin, riya); radius_on(client, admin)
    body = {**{k: cp[k] for k in ("name", "type", "budget")}, "startAt": cp["startAt"], "endAt": cp["endAt"], "placements": ["feed"], "targeting": {"radius": CBE}}
    assert client.put(f"/business/campaigns/{cp['id']}", json=body, headers=riya).status_code == 200
    go_live(client, admin, riya, cp); v = viewer(client, admin); inside = "/ads/slot?place=feed&lat=11.02&lng=76.96"
    monkeypatch.setattr(location_gate, "allowed", lambda db, u: False)
    assert client.get(inside, headers=v).json()["ad"] is None                                    # gate closed: the point is not used
    monkeypatch.setattr(location_gate, "allowed", lambda db, u: True)
    assert client.get(inside, headers=v).json()["ad"]["campaignId"] == cp["id"]
    import app.adult as AD
    real = AD.is_known_adult; monkeypatch.setattr(AD, "is_known_adult", lambda u, *a, **k: False)
    from app.routes_advertisers import eligible as el
    from app.models_ads import Campaign as Cmp
    with SessionLocal() as db:      # not a known adult (an under-18 among them): no place-targeted ad, by area or by city
        assert el(db, db.get(M.User, "u5"), db.get(Cmp, cp["id"]), "feed", M.now_ms(), (11.02, 76.96)) is False
        c = db.get(Cmp, cp["id"]); c.targeting = {"cities": ["Coimbatore"]}; db.commit()
        assert el(db, db.get(M.User, "u5"), db.get(Cmp, cp["id"]), "feed", M.now_ms(), None) is False
        c = db.get(Cmp, cp["id"]); c.targeting = {"radius": CBE}; db.commit()
    monkeypatch.setattr(AD, "is_known_adult", real)
    from app.routes_advertisers import eligible
    from app.models_ads import Campaign
    import app.v2common as V2
    monkeypatch.setattr(V2, "blocked_with", lambda db, me, ids: set(ids))      # every owner in a block with the viewer
    with SessionLocal() as db:
        c = db.get(Campaign, cp["id"]); assert eligible(db, db.get(M.User, "u5"), c, "feed", M.now_ms(), (11.02, 76.96)) is False   # blocked either way


def test_blocks_are_asked_once_per_slot_however_many_campaigns(client, admin, riya, monkeypatch):
    """vibeloop4 MUST (scale): the block rule costs the same few queries for 1 or 40 campaigns, and an ad slot asks it once."""
    from sqlalchemy import event
    from app.db import engine
    from app import routes_advertisers as RA
    from app.models_ads import Campaign
    a, cp = setup(client, admin, riya)
    def edges(n):
        cs = [Campaign(advertiser_id=a["id"]) for _ in range(n)] + [Campaign(advertiser_id=f"adv_none{i}") for i in range(n)]
        k = [0]; hook = lambda conn, cur, st, *x: k.__setitem__(0, k[0] + 1)
        with SessionLocal() as db:
            event.listen(engine, "before_cursor_execute", hook)
            try: RA.blocked_advertisers(db, db.get(M.User, "u5"), cs)
            finally: event.remove(engine, "before_cursor_execute", hook)
        return k[0]
    assert edges(1) == edges(40) <= 6      # the same few queries (pending load, owners, blocks), however many campaigns
    calls = []; real = RA.blocked_advertisers
    monkeypatch.setattr(RA, "blocked_advertisers", lambda db, u, cs: calls.append(len(cs)) or real(db, u, cs))
    go_live(client, admin, riya, cp); client.get("/ads/slot?place=feed", headers=viewer(client, admin))
    assert len(calls) == 1
