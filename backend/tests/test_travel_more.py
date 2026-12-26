"""21 Dec (vibeloop8): language card, hidden gems, plan from a post. All OFF; off refuses; admin fills phrases."""
from app import main  # noqa: F401
from app import travel as T
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.feature_registry import META
from tests.test_travel import on  # noqa: F401

PARTS = ("travelPhrases", "travelGems", "travelReelPlan")


def _on(mp):
    for k in PARTS: mp.setitem(BASE["features"], k, True); mp.setitem(BASE["features"], f"glow.{k}", True)


def test_registered_off():
    for k in PARTS: assert BASE["features"][k] is False and k in META and k in T.KEYS


def test_off_refuses(client, riya):
    assert client.get("/travel/phrases/tamil nadu", headers=riya).status_code == 403
    assert client.get("/travel/gems?lat=11.6&lng=78.1", headers=riya).status_code == 403
    assert client.post("/travel/plan-from-post", headers=riya, json={"text": "Salem"}).status_code == 403


def test_flows(client, riya, admin, on, monkeypatch):
    _on(monkeypatch)
    assert client.put("/admin/travel/phrases/Tamil Nadu", headers=riya, json={"phrases": []}).status_code == 403
    r = client.put("/admin/travel/phrases/Tamil Nadu", headers=admin, json={"phrases": [{"en": "Thank you", "local": "நன்றி", "say": "nandri"}]}); assert r.status_code == 200, r.text
    assert client.get("/travel/phrases/tamil  nadu", headers=riya).json()["phrases"][0]["say"] == "nandri"
    with SessionLocal() as db:
        db.add_all([T.TravelPlace(id=M.nid("tp")[:24], area="salem", name="Kiliyur Falls", kind="sight", cell="x", lat=11.8, lng=78.2, about="A quiet waterfall"),
                T.TravelPlace(id=M.nid("tp")[:24], area="salem", name="Pagoda Point", kind="sight", cell="x", lat=11.81, lng=78.21, about="View")]); db.commit()
    g = client.get("/travel/gems?lat=11.8&lng=78.2", headers=riya).json()["gems"]; assert {x["name"] for x in g} >= {"Kiliyur Falls", "Pagoda Point"}
    s = client.post("/travel/plan-from-post", headers=riya, json={"text": "Went to Pagoda Point first, then Kiliyur Falls!"}).json()["stops"]
    assert [x["name"] for x in s] == ["Pagoda Point", "Kiliyur Falls"]


def test_trip_story_video(client, riya, monkeypatch, tmp_path):
    import time
    from app import city3d, travel_more as TM
    t0 = int(time.time() * 1000) - 1000
    for text, lat, lng, place in (("Start", 9.93, 76.26, "Kochi"), ("Tea", 10.08, 77.06, "Munnar")):
        assert client.post("/posts", headers=riya, json={"kind": "thought", "text": text, "place": place, "lat": lat, "lng": lng}).status_code < 300
    body = {"fromAt": t0, "toAt": t0 + 3600000, "mode": "bike"}
    monkeypatch.setitem(BASE["features"], "routeStory", True)
    assert client.post("/me/route-story/video", headers=riya, json=body).status_code == 404      # its own switch is OFF
    monkeypatch.setitem(BASE["features"], "routeStoryVideo", True)
    seen = {}
    def fake_join(d, count, words, music, voice, size):
        import os
        seen.update(count=count, files=len([f for f in os.listdir(d) if f.endswith(".jpg")]), size=size); return b"mp4"
    monkeypatch.setattr(city3d, "join", fake_join)
    r = client.post("/me/route-story/video", headers=riya, json=body); assert r.status_code == 200, r.text
    assert seen["count"] == seen["files"] == TM.SEC * city3d.FPS and seen["size"] == (720, 1280) and r.json()["left"] == 2
