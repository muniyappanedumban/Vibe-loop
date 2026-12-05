"""Town Library (features.townLibrary OFF): a Hood's shared https links; keepers add and remove, members read, outsiders nothing."""
import pytest
from app.config_resolver import BASE
from app.cache import cache
from tests.test_v2 import u


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "townLibrary", True); cache.clear(); yield; cache.clear()


def test_off(client, riya):
    assert client.get("/towns/x/library", headers=riya).status_code == 404


def test_library(client, riya, on):
    t = client.post("/towns", headers=riya, json={"name": "Library Hood", "open": True}).json(); lib = f"/towns/{t['id']}/library"
    a5 = u(client, "u5")
    assert client.get(lib, headers=a5).status_code == 403                                         # not a member
    for bad in ("http://example.com/x", "https://127.0.0.1/x", "javascript:alert(1)"):
        assert client.post(lib, headers=riya, json={"title": "Bad", "url": bad}).status_code == 400, bad
    r = client.post(lib, headers=riya, json={"title": "  Club   rules ", "url": "https://example.com/rules"}); assert r.status_code == 200, r.text
    item = r.json()["items"][0]; assert item["title"] == "Club rules" and "by" not in item
    assert client.post(lib, headers=riya, json={"title": "Video", "url": "https://www.youtube.com/watch?v=abc#t=3"}).json()["items"][0]["url"] == "https://www.youtube.com/watch?v=abc"
    assert client.post(lib, headers=riya, json={"title": "Again", "url": "https://example.com/rules"}).status_code == 409
    assert client.post(f"/towns/{t['id']}/join", headers=a5, json={"acceptRules": True}).status_code == 200
    assert "https://example.com/rules" in [x["url"] for x in client.get(lib, headers=a5).json()["items"]]   # members read
    assert client.post(lib, headers=a5, json={"title": "Mine", "url": "https://example.com/m"}).status_code == 403   # members don't add
    assert client.delete(f"{lib}/{item['id']}", headers=a5).status_code == 403
    assert [x["title"] for x in client.delete(f"{lib}/{item['id']}", headers=riya).json()["items"]] == ["Video"]
