"""Darkroom: non-destructive photo edits, stickers and drawing layers on Post.canvas (features.darkroom)."""
from tests.test_signature import u, M4A
from tests.test_v4 import upload
from tests.test_v5 import set_features


def test_darkroom_layers(client, riya, admin):
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "edited"}).json()["id"]
    a = upload(client, riya, "song.m4a", M4A, durationSec=30)
    client.put(f"/posts/{pid}/canvas", headers=riya, json={"audio": {"url": a["url"], "title": "hum"}, "caption": {"text": "hi", "color": "#FFFFFF"}})
    body = {"photos": [{"rotate": 90, "flip": True, "crop": {"x": 0.1, "y": 0.1, "w": 0.8, "h": 0.6}}, None, {"rotate": 360}],
            "stickers": [{"kind": "emoji", "value": "🔥", "x": 0.5, "y": 0.4, "scale": 1.5, "rot": 12}, {"kind": "moji", "value": "7", "x": 0.2, "y": 0.8},
                         {"kind": "text", "value": "Sunday", "x": 0.5, "y": 0.1, "color": "#FFC23D", "photo": 1}],
            "drawing": [{"color": "#FF3366", "width": 8, "points": [0.1, 0.1, 0.2, 0.25, 0.3, 0.3]}]}
    c = client.put(f"/posts/{pid}/canvas", headers=riya, json=body).json()["canvas"]
    assert c["audio"]["title"] == "hum" and c["caption"]["text"] == "hi"                         # darkroom-only save keeps audio/caption
    assert c["photos"] == [{"rotate": 90, "flip": True, "aspect": "orig", "crop": {"x": 0.1, "y": 0.1, "w": 0.8, "h": 0.6}}, None, None]
    c2 = client.put(f"/posts/{pid}/canvas", headers=riya, json={"photos": [{"aspect": "4:5", "filter": "warm", "light": 0.2, "srcAr": 1.3333}, {"filter": "none"}]}).json()["canvas"]
    assert c2["photos"] == [{"rotate": 0, "flip": False, "aspect": "4:5", "filter": "warm", "light": 0.2, "srcAr": 1.3333}, None]
    client.put(f"/posts/{pid}/canvas", headers=riya, json=body)
    assert len(c["stickers"]) == 3 and c["drawing"][0]["points"] == [0.1, 0.1, 0.2, 0.25, 0.3, 0.3]
    # a partial save only touches the keys it sends
    c = client.put(f"/posts/{pid}/canvas", headers=riya, json={"stickers": []}).json()["canvas"]
    assert "stickers" not in c and c["drawing"] and c["photos"]
    # the feed carries the layers
    assert client.get(f"/posts/{pid}", headers=riya).json()["canvas"]["drawing"]
    bad = [{"photos": [{"rotate": 45}]}, {"photos": [{"aspect": "3:2"}]}, {"photos": [{"filter": "sepia"}]}, {"photos": [{"crop": {"x": 0.5, "y": 0, "w": 0.7, "h": 0.5}}]},
           {"stickers": [{"kind": "moji", "value": "9999", "x": 0.1, "y": 0.1}]}, {"stickers": [{"kind": "emoji", "value": "🔥🔥🔥🔥🔥", "x": 0, "y": 0}]},
           {"drawing": [{"points": [0.1, 0.2, 0.3, 0.4, 0.5]}]}, {"drawing": [{"points": [0.1, 0.2, 1.3, 0.4]}]}, {"drawing": [{"color": "pink", "points": [0, 0, 1, 1]}]},
           {"drawing": [{"points": [0.5] * 1000}] * 9}]
    for b in bad: assert client.put(f"/posts/{pid}/canvas", headers=riya, json=b).status_code == 400, b
    assert client.put(f"/posts/{pid}/canvas", headers=riya, json={"stickers": [{"kind": "gif", "value": "x", "x": 0, "y": 0}]}).status_code == 422
    assert client.put(f"/posts/{pid}/canvas", headers=u(client, "u1"), json={"stickers": []}).status_code == 404
    set_features(client, admin, darkroom=False)
    assert client.put(f"/posts/{pid}/canvas", headers=riya, json={"stickers": []}).status_code == 403
    assert client.put(f"/posts/{pid}/canvas", headers=riya, json={"caption": {"text": "still works", "color": "#000000"}}).status_code == 200
