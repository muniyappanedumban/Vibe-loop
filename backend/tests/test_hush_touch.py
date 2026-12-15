"""CALLS_15DEC #21, #23, #25: a Mood made by hand, its replies in one place, who sees it. All OFF by default; the server refuses while OFF."""
import os
import pytest
from PIL import Image
from app import config, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_layer_export_api import ME, OTHER

WORD = {"kind": "text", "value": "Calm today", "x": 0.5, "y": 0.5, "scale": 2, "color": "#FFFFFF"}

@pytest.fixture()
def other(client): return login(client, "u1@demo.vibeloop.app")

def _on(mp, *keys):
    mp.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in keys: mp.setitem(BASE["features"], k, True)

def _friends():
    with SessionLocal() as db:
        for a, b in ((ME, OTHER), (OTHER, ME)):
            if not db.get(M.Friend, (a, b)): db.add(M.Friend(user_id=a, friend_id=b))
        db.commit()


def test_off_by_default(client, riya):
    assert not any(BASE["features"][k] for k in ("moodByHand", "moodReplies", "dragShare"))
    assert client.post("/media/mood-canvas", json={"top": "#1F5CFF", "bottom": "#7C3AED", "layers": [WORD]}, headers=riya).status_code == 404
    sid = client.post("/status", json={"kind": "text", "text": "hi", "audience": "friends"}, headers=riya).json()["id"]
    assert client.get(f"/status/{sid}/replies", headers=riya).status_code == 404
    assert client.put(f"/status/{sid}/audience", json={"audience": "me"}, headers=riya).status_code == 404


def test_by_hand_makes_my_own_private_picture_that_posts_as_a_photo_mood(client, riya, monkeypatch):
    _on(monkeypatch, "moodByHand", "moodMedia")
    c = {"top": "#1F5CFF", "bottom": "#7C3AED"}
    assert client.post("/media/mood-canvas", json=c, headers=riya).status_code == 422                                   # nothing on it
    assert client.post("/media/mood-canvas", json={**c, "top": "red", "layers": [WORD]}, headers=riya).status_code == 422
    assert client.post("/media/mood-canvas", json={**c, "layers": [{**WORD, "kind": "image"}]}, headers=riya).status_code == 422      # never another file
    r = client.post("/media/mood-canvas", json={**c, "layers": [WORD]}, headers=riya); assert r.status_code == 200, r.text
    url = r.json()["url"]
    from app.routes_media import MEDIA_DIR
    with Image.open(os.path.join(MEDIA_DIR, url.split("/")[-1])) as im:
        assert im.size == (1080, 1440); top, low = im.getpixel((5, 5)), im.getpixel((5, 1434)); assert top[2] > 230 and top[0] < 60 and low[0] > 100, (top, low)
    with SessionLocal() as db:
        f = db.get(M.MediaFile, url.split("/")[-1].split(".")[0]); assert f.owner_id == ME and f.public is False
    p = client.post("/status", json={"kind": "photo", "audience": "friends", "attachment": {"url": url}}, headers=riya); assert p.status_code == 200, p.text


def test_replies_belong_to_their_mood_and_only_its_owner_sees_them(client, riya, other, monkeypatch):
    _on(monkeypatch, "moodReplies"); _friends()
    a, b = (client.post("/status", json={"kind": "text", "text": "same words", "audience": "friends"}, headers=riya).json()["id"] for _ in range(2))
    r = client.post(f"/status/{a}/reply", json={"text": "Tea at ”: 5?"}, headers=other); assert r.status_code == 200, r.text
    got = client.get(f"/status/{a}/replies", headers=riya).json()["items"]
    assert [(x["text"], x["user"]["id"], x["convId"]) for x in got] == [("Tea at ”: 5?", OTHER, r.json()["conv"]["id"])]
    assert client.get(f"/status/{b}/replies", headers=riya).json()["items"] == []                                        # the same words, another Mood
    assert client.get(f"/status/{a}/replies", headers=other).status_code == 404
    with SessionLocal() as db: db.get(M.ChatMsg, r.json()["message"]["id"]).deleted = True; db.commit()
    assert client.get(f"/status/{a}/replies", headers=riya).json()["items"] == []                                        # taken back there: gone here


def test_who_sees_it_can_change_while_it_is_up(client, riya, other, monkeypatch):
    _on(monkeypatch, "moodReplies"); _friends()
    sid = client.post("/status", json={"kind": "text", "text": "for friends", "audience": "friends"}, headers=riya).json()["id"]
    sees = lambda: (client.get(f"/status/{sid}/mood", headers=other).status_code, any(x["id"] == sid for x in client.get("/status", headers=other).json()))      # noqa: E731
    assert sees() == (200, True)
    assert client.put(f"/status/{sid}/audience", json={"audience": "me"}, headers=other).status_code == 404               # not theirs
    assert client.put(f"/status/{sid}/audience", json={"audience": "me"}, headers=riya).json()["audience"] == "me"; assert sees() == (404, False)
    assert client.put(f"/status/{sid}/audience", json={"audience": "public"}, headers=riya).status_code == 422
    _on(monkeypatch, "moodCircle")
    assert client.put(f"/status/{sid}/audience", json={"audience": "selected"}, headers=riya).status_code == 400
    assert client.put(f"/status/{sid}/audience", json={"audience": "selected", "audienceIds": [OTHER]}, headers=riya).status_code == 200; assert sees() == (200, True)
