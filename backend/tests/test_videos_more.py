"""vl5 Videos 10 ideas: OFF = 404; clip limits; speed per channel; shelf; trailer and short→long are the owner's own videos only."""
from app import models as M, videos_more as V
from app.config_resolver import BASE
from app.db import SessionLocal
from app.feature_registry import META


def _posts():
    with SessionLocal() as db:
        for i in ("vm_a", "vm_b"): db.merge(M.Post(id=i, author_id="usr_riya", kind="motion", text=i, media_url=f"/media/{i}.mp4", media_kind="video", audience="public", at=M.now_ms()))
        db.commit()


def test_off(client, riya):
    _posts()
    for k in V.PARTS: assert BASE["features"][k] is False and k in META
    assert client.post("/posts/vm_a/clip", headers=riya, json={"from": 1, "to": 5}).status_code == 404
    assert client.get("/me/videos/shelf", headers=riya).status_code == 404
    assert client.get("/posts/vm_a/video-more", headers=riya).json()["parts"] == []


def test_parts(client, riya, admin, monkeypatch):
    _posts()
    for k in V.PARTS: monkeypatch.setitem(BASE["features"], k, True)
    assert client.post("/posts/vm_a/clip", headers=admin, json={"from": 5, "to": 400}).status_code == 422
    assert client.post("/posts/vm_a/clip", headers=admin, json={"from": 5, "to": 20}).json()["link"] == "/p/vm_a?t=5&e=20"
    assert client.put("/me/videos/prefs", headers=admin, json={"channel": "usr_riya", "speed": 1.5, "dataSaver": True}).status_code == 200
    assert client.put("/me/videos/prefs", headers=admin, json={"channel": "usr_riya", "speed": 9}).status_code == 422
    assert client.put("/posts/vm_a/long", headers=admin, json={"longId": "vm_b"}).status_code == 404      # not theirs
    assert {x["id"] for x in client.get("/me/videos/mine", headers=riya).json()["items"]} >= {"vm_a", "vm_b"}
    assert client.put("/posts/vm_a/long", headers=riya, json={"longId": "vm_b"}).status_code == 200
    m = client.get("/posts/vm_a/video-more", headers=admin).json()
    assert m["speed"] == 1.5 and m["dataSaver"] is True and m["long"]["id"] == "vm_b" and any(x["id"] == "vm_b" for x in m["sameChannel"])
    assert client.post("/me/videos/shelf/vm_a", headers=admin).status_code == 200
    assert [x["id"] for x in client.get("/me/videos/shelf", headers=admin).json()["items"]] == ["vm_a"]
    gone = client.delete("/me/videos/shelf/vm_a", headers=admin)
    assert gone.status_code == 200
    assert client.put("/me/channel/trailer", headers=riya, json={"postId": "vm_a"}).status_code == 200
    me = client.get("/me", headers=riya).json()["handle"]
    assert client.get(f"/people/{me}/trailer", headers=admin).json()["trailer"]["id"] == "vm_a"
