"""Glow gaps batch 2 (glow_profile.py): long thoughts, thought chains, profile preview, layout, hidden numbers. All OFF."""
import pytest
from app import models as M, glow_profile as G
from app.db import SessionLocal

@pytest.fixture
def on(client, monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    for k in G.SWITCHES: monkeypatch.setitem(G.BASE["features"], k, True)

def post(client, h, **kw):
    r = client.post("/posts", headers=h, json={"kind": "thought", "text": "hi", **kw}); return r

def test_all_off_by_default(client, riya):
    assert {"profileLayout"} <= set(G.SWITCHES)
    for k in G.SWITCHES: assert G.BASE["features"][k] is False
    assert post(client, riya, text="x" * 2300).status_code == 422
    assert client.get("/me/preview", headers=riya).status_code == 404 and client.get("/users/me/layout", headers=riya).json() == {"layout": "grid"}

def test_long_thought_only_for_thoughts(on, client, riya):
    r = post(client, riya, text="x" * 5000); assert r.status_code == 200, r.text
    assert post(client, riya, kind="photo", text="x" * 2300).status_code == 422
    assert post(client, riya, text="x" * (G.LONG + 1)).status_code == 422

def test_thought_chain(on, client, riya):
    from tests.conftest import login
    a, b, c = (post(client, riya, text=t).json()["id"] for t in ("one", "two", "three"))
    assert client.put(f"/posts/{b}/chain", headers=riya, json={"after": a}).status_code == 200
    assert client.put(f"/posts/{c}/chain", headers=riya, json={"after": b}).status_code == 200
    assert client.put(f"/posts/{a}/chain", headers=riya, json={"after": c}).status_code == 400          # no circles
    assert [p["id"] for p in client.get(f"/posts/{c}/chain", headers=riya).json()["items"]] == [a, b, c]
    u4 = login(client, "u4@demo.vibeloop.app"); other = post(client, u4).json()["id"]
    assert client.put(f"/posts/{other}/chain", headers=riya, json={"after": a}).status_code == 404       # only one's own
    assert client.put(f"/posts/{b}/chain", headers=riya, json={"after": other}).status_code == 400
    with SessionLocal() as db: db.get(M.Post, b).audience = "quiet"; db.commit()
    assert [p["id"] for p in client.get(f"/posts/{a}/chain", headers=u4).json()["items"]] == [a, c]     # "Only me" stays out for others

def test_preview_as_a_stranger_and_grid(on, client, riya):
    pub = post(client, riya, text="for all").json()["id"]; quiet = post(client, riya, text="for me", audience="quiet").json()["id"]
    ids = [p["id"] for p in client.get("/me/preview", headers=riya).json()["items"]]
    assert pub in ids and quiet not in ids
    g = client.get("/me/grid-preview", headers=riya).json()["items"]; assert {pub, quiet} <= {x["id"] for x in g}

def test_layout_is_erased_and_exported(on, client, riya):
    assert client.put("/me/profile-layout", headers=riya, json={"layout": "list"}).json() == {"layout": "list"}
    assert client.get("/users/usr_riya/layout", headers=riya).json() == {"layout": "list"}
    assert client.put("/me/profile-layout", headers=riya, json={"layout": "tiles"}).status_code == 422
    from app import erase_extra, export_kv
    assert "profile_layout" in erase_extra.BY_PERSON and "profile_layout" in export_kv.GIVEN

def test_hidden_numbers_only_for_others(on, client, riya):
    from tests.conftest import login
    pid = post(client, riya, text="numbers").json()["id"]
    assert client.put("/social-prefs", headers=riya, json={"privacy": {"hideViews": True}}).status_code == 200
    u4 = login(client, "u4@demo.vibeloop.app")
    mine = client.get(f"/users/usr_riya/posts", headers=riya).json()["items"]; theirs = client.get(f"/users/usr_riya/posts", headers=u4).json()["items"]
    m = next(p for p in mine if p["id"] == pid); t = next(p for p in theirs if p["id"] == pid)
    assert m["views"] is not None and t["views"] is None and t["metricsHidden"] == ["views"] and t["shares"] is not None
    client.put("/social-prefs", headers=riya, json={"privacy": {"hideViews": False}})

def test_hidden_numbers_follow_the_author_everywhere(on, client, riya, monkeypatch):
    from tests.conftest import login
    from app import realtime
    pid = post(client, riya, text="counts").json()["id"]; u4 = login(client, "u4@demo.vibeloop.app")
    client.post(f"/posts/{pid}/comments", headers=u4, json={"text": "nice one"})
    client.put("/social-prefs", headers=riya, json={"privacy": {"hideViews": True, "hideCommentCount": True}})
    real = realtime.feature      # the switch is on for the author only: what a viewer has on doesn't matter
    monkeypatch.setattr(realtime, "feature", lambda db, u, flag, side=None: (u is not None and u.id == "usr_riya") if flag == "hideMetrics" else real(db, u, flag, side))
    t = client.get(f"/posts/{pid}", headers=u4).json()
    assert t["views"] is None and t["commentCount"] is None and t["comments"] == [] and t["metricsHidden"] == ["commentCount", "views"]
    m = client.get(f"/posts/{pid}", headers=riya).json(); assert m["views"] is not None and m["commentCount"] == 1
    s = next(p for p in client.get("/me/preview", headers=riya).json()["items"] if p["id"] == pid); assert s["views"] is None and s["comments"] == []
    client.put("/social-prefs", headers=riya, json={"privacy": {"hideViews": False, "hideCommentCount": False}})

def test_the_author_switch_is_resolved_once_per_request():
    from types import SimpleNamespace
    from app import serial, realtime
    calls = []; real = realtime.feature
    realtime.feature = lambda db, u, flag, side=None: calls.append(u.id) or True
    try:
        db = SimpleNamespace(info={}); a = SimpleNamespace(id="usr_a")
        assert all(serial.hide_metrics_on(db, a) for _ in range(5)) and calls == ["usr_a"] and serial.hide_metrics_on(db, None) is False
    finally: realtime.feature = real
