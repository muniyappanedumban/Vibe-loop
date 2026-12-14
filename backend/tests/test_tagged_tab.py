"""R163: the "Tagged" tab (features.taggedTab, OFF). Only accepted collaborations, each Drop under the feed's own rules."""
import pytest
from app.config_resolver import BASE
from app.cache import cache
from tests.test_v2 import u


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "taggedTab", True); cache.clear(); yield; cache.clear()


def drop(client, h, partner, text, **kw): return client.post("/posts", headers=h, json={"kind": "thought", "text": text, "collab": partner, **kw}).json()["id"]


def test_off_is_not_there(client, riya):
    assert client.get("/users/me/tagged", headers=riya).status_code == 404


def test_only_accepted_and_only_what_the_viewer_may_see(client, riya, on):
    a1 = u(client, "u1"); me1 = client.get("/me", headers=a1).json(); other = u(client, "u4")
    yes = drop(client, riya, me1["handle"], "tagged yes"); wait = drop(client, riya, me1["handle"], "still pending"); quiet = drop(client, riya, me1["handle"], "circle only", audience="circle")
    for p in (yes, quiet): assert client.post(f"/collab-requests/{p}", headers=a1, json={"accept": True}).status_code == 200
    ids = lambda h: [x["id"] for x in client.get(f"/users/{me1['id']}/tagged", headers=h).json()["items"]]  # noqa: E731
    assert yes in ids(other) and wait not in ids(other) and quiet not in ids(other)      # pending never; Inner Circle only for the circle
    assert yes in ids(a1) and yes in [x["id"] for x in client.get("/users/me/tagged", headers=a1).json()["items"]]
    client.post(f"/collab-requests/{yes}", headers=a1, json={"accept": False})              # taking oneself off
    assert yes not in ids(other)
    assert client.post("/edges/block/u1", headers=other, json={"on": True}).status_code in (200, 204)
    assert client.get(f"/users/{me1['id']}/tagged", headers=other).status_code == 404       # blocked: as the profile
