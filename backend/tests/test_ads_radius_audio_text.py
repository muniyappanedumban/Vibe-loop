"""vlq #346 (owner 28 Nov): point + radius targeting (admin range / off), audio ads, text ads in templates."""
from app.db import SessionLocal
from app import models as M
from tests.conftest import login
from tests.test_ad_creatives import setup, go_live, upload, fake_provider  # noqa: F401  (fixture re-export)

CBE = {"lat": 11.0168, "lng": 76.9558, "km": 10, "label": "Coimbatore"}

def audio(owner, dur):
    db = SessionLocal(); mid = M.nid("a").replace("_", ""); db.add(M.MediaFile(id=mid, owner_id=owner, mime="audio/mpeg", size=10, kind="audio", duration_sec=dur)); db.commit(); db.close()
    return mid

def test_radius_validation_and_policy(client, admin, riya):
    a, cp = setup(client, admin, riya)
    put = lambda t: client.put(f"/business/campaigns/{cp['id']}", json={**{k: cp[k] for k in ("name", "type", "budget")}, "startAt": cp["startAt"], "endAt": cp["endAt"],
                                                                          "placements": ["feed"], "targeting": t}, headers=riya)
    assert put({"radius": {**CBE, "km": 500}}).status_code == 400                     # beyond 100 km default
    assert put({"radius": {"lat": 51.5, "lng": -0.1, "km": 5}}).status_code == 400    # outside India
    assert put({"radius": {"lat": 11}}).status_code == 400
    r = put({"radius": CBE}); assert r.status_code == 200, r.text
    client.put("/admin/ads/policy", json={"radius": {"enabled": False}}, headers=admin)
    assert put({"radius": CBE}).status_code == 400 and "turned off" in put({"radius": CBE}).json()["detail"]

def test_radius_serves_only_inside_the_circle(client, admin, riya):
    a, cp = setup(client, admin, riya)
    body = {**{k: cp[k] for k in ("name", "type", "budget")}, "startAt": cp["startAt"], "endAt": cp["endAt"], "placements": ["feed"], "targeting": {"radius": CBE}}
    assert client.put(f"/business/campaigns/{cp['id']}", json=body, headers=riya).status_code == 200
    go_live(client, admin, riya, cp)
    v = login(client, "u5@demo.vibeloop.app")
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
    cp, r = _live(client, admin, riya, {"radius": {**CBE, "km": 50, "minKm": 20}}); assert r.status_code == 200, r.text
    go_live(client, admin, riya, cp); v = login(client, "u5@demo.vibeloop.app")
    assert client.get("/ads/slot?place=feed&lat=11.02&lng=76.96", headers=v).json()["ad"] is None              # centre: inside the hole
    assert client.get("/ads/slot?place=feed&lat=11.30&lng=76.96", headers=v).json()["ad"]["campaignId"] == cp["id"]  # ~31 km: in the ring

def test_polygon_area(client, admin, riya):
    a, cp = setup(client, admin, riya)
    put = lambda t: client.put(f"/business/campaigns/{cp['id']}", json={**{k: cp[k] for k in ("name", "type", "budget")}, "startAt": cp["startAt"], "endAt": cp["endAt"],
                                                                          "placements": ["feed"], "targeting": t}, headers=riya)
    sq = [[10.9, 76.8], [10.9, 77.1], [11.2, 77.1], [11.2, 76.8]]
    assert put({"polygon": {"points": [[11, 76], [11.1, 76]]}}).status_code == 400
    assert put({"polygon": {"points": sq}, "radius": CBE}).status_code == 400
    assert put({"polygon": {"points": [[51, 0], [51, 1], [52, 1]]}}).status_code == 400
    r = put({"polygon": {"points": sq, "label": "CBE box"}}); assert r.status_code == 200, r.text
    go_live(client, admin, riya, cp); v = login(client, "u5@demo.vibeloop.app")
    assert client.get("/ads/slot?place=feed&lat=11.02&lng=76.96", headers=v).json()["ad"]["campaignId"] == cp["id"]
    assert client.get("/ads/slot?place=feed&lat=12.97&lng=77.59", headers=v).json()["ad"] is None              # Bengaluru, outside

def test_why_this_ad_and_measured_device_reach(client, admin, riya):
    from app.db import SessionLocal as SL
    from app import models as M2
    cp, r = _live(client, admin, riya, {"radius": CBE, "adultsOnly": True}); assert r.status_code == 200, r.text
    db = SL(); x = db.query(M2.User).filter(M2.User.email == "u5@demo.vibeloop.app").one(); x.profile = {**(x.profile or {}), "birthDate": "1995-01-01"}; db.commit(); db.close()
    go_live(client, admin, riya, cp); v = login(client, "u5@demo.vibeloop.app")
    client.post("/push/token", headers=v, json={"token": "ExponentPushToken[why12345]", "platform": "android"})
    ad = client.get("/ads/slot?place=feed&lat=11.02&lng=76.96", headers=v).json()["ad"]; assert ad
    client.post(f"/ads/campaigns/{cp['id']}/event", json={"kind": "impression", "token": ad.get("token"), "session": "s1"}, headers=v)
    w = client.get(f"/ads/{cp['id']}/why", headers=v).json()
    codes = [x["code"] for x in w["reasons"]]; assert "area" in codes and "adult" in codes and "messages" in w["never"]
    rep = client.get(f"/business/campaigns/{cp['id']}/report", headers=riya).json()
    assert rep["devices"]["android"] + rep["devices"]["unknown"] == rep["reach"] and rep["devices"]["ios"] == 0
    assert client.get("/ads/nope/why", headers=v).status_code == 404
