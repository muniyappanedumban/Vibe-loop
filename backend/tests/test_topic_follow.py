"""ONE LIST 1149 Topic Follow: follow/unfollow a #topic, the topics feed, limits, switch, visibility (blocks, scheduled)."""
from app.config_resolver import BASE
from app import routes_topics
from tests.conftest import login


import pytest


@pytest.fixture(autouse=True)
def topics_on(monkeypatch):
    monkeypatch.setitem(BASE["features"], "topicFollow", True)   # off by default (new feature); these tests switch it on


def _me(c, h): return c.get("/me", headers=h).json()


def test_off_by_default(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "topicFollow", False)
    assert client.post("/topics/coffee/follow", headers=riya).status_code == 403
    assert client.get("/feed?mode=topics", headers=riya).status_code == 403


def test_follow_unfollow_normalises_and_is_idempotent(client, riya):
    assert client.post("/topics/%23Coffee/follow", headers=riya).json() == {"topic": "coffee", "following": True}
    assert client.post("/topics/coffee/follow", headers=riya).json()["following"] is True  # second tap: no duplicate
    assert client.post("/topics/தமிழ்/follow", headers=riya).status_code == 200            # any script, with vowel signs
    assert client.post("/topics/हिन्दी/follow", headers=riya).status_code == 200
    assert set(client.get("/me/topics", headers=riya).json()["topics"]) == {"coffee", "தமிழ்", "हिन्दी"}
    for bad in ["bad tag", "_x", "a" * 31, "%20", "x!"]:
        assert client.post(f"/topics/{bad}/follow", headers=riya).status_code in (400, 404), bad
    assert client.delete("/topics/COFFEE/follow", headers=riya).json() == {"topic": "coffee", "following": False}
    assert client.delete("/topics/coffee/follow", headers=riya).status_code == 200          # already gone: fine
    assert set(client.get("/me/topics", headers=riya).json()["topics"]) == {"தமிழ்", "हिन्दी"}


def test_topics_feed_shows_only_followed_visible_drops(client, riya):
    u4 = login(client, "u4@demo.vibeloop.app")
    a = client.post("/posts", headers=u4, json={"kind": "photo", "text": "filter coffee", "tags": ["#Coffee"]}).json()
    b = client.post("/posts", headers=u4, json={"kind": "photo", "text": "a walk", "tags": ["walks"]}).json()
    assert client.get("/feed?mode=topics", headers=riya).json() == {"mode": "topics", "items": [], "nextCursor": None}
    client.post("/topics/coffee/follow", headers=riya)
    ids = [p["id"] for p in client.get("/feed?mode=topics", headers=riya).json()["items"]]
    assert a["id"] in ids and b["id"] not in ids
    # blocked either way: never shown
    client.post(f"/edges/block/{_me(client, u4)['id']}", headers=riya)
    assert a["id"] not in [p["id"] for p in client.get("/feed?mode=topics", headers=riya).json()["items"]]


def test_switch_off_and_cap(client, riya, monkeypatch):
    monkeypatch.setattr(routes_topics, "MAX_TOPICS", 2)
    client.post("/topics/one/follow", headers=riya); client.post("/topics/two/follow", headers=riya)
    assert client.post("/topics/three/follow", headers=riya).status_code == 409
    monkeypatch.setitem(BASE["features"], "topicFollow", False)
    from app.cache import cache; cache.clear()   # the resolved app-config is cached; an admin change clears it the same way
    assert client.post("/topics/four/follow", headers=riya).status_code == 403
    assert client.get("/me/topics", headers=riya).status_code == 403
    assert client.get("/feed?mode=topics", headers=riya).status_code == 403


def test_signed_out_refused(client):
    assert client.get("/me/topics").status_code == 401
    assert client.post("/topics/coffee/follow").status_code == 401


def test_rare_topic_scan_is_bounded_and_pages_on(client, riya, monkeypatch):
    """vibeloop3 T1: a request reads at most SCAN_MAX rows; the cursor continues so a match further back is still found."""
    monkeypatch.setattr(routes_topics, "SCAN_MAX", 4)  # rows per request in this test
    u4 = login(client, "u4@demo.vibeloop.app")
    hit = client.post("/posts", headers=u4, json={"kind": "photo", "text": "rare", "tags": ["rareone"]}).json()
    for i in range(6): client.post("/posts", headers=u4, json={"kind": "photo", "text": f"other {i}", "tags": ["other"]})
    client.post("/topics/rareone/follow", headers=riya)
    seen, cur, calls = [], 0, 0
    while cur is not None and calls < 400:
        r = client.get(f"/feed?mode=topics&cursor={cur}", headers=riya).json(); seen += [p["id"] for p in r["items"]]; cur = r["nextCursor"]; calls += 1
    assert hit["id"] in seen and calls < 400


def test_composed_and_decomposed_tags_match(client, riya):
    """vibeloop3 T2: NFC on both sides."""
    import unicodedata
    u4 = login(client, "u4@demo.vibeloop.app")
    word = "caf\u00e9"; dec = unicodedata.normalize("NFD", word)
    p = client.post("/posts", headers=u4, json={"kind": "photo", "text": "x", "tags": [dec]}).json()
    assert client.post(f"/topics/{word}/follow", headers=riya).json()["topic"] == word
    assert p["id"] in [x["id"] for x in client.get("/feed?mode=topics", headers=riya).json()["items"]]
