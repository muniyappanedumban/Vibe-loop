"""A page per topic: newest first, page by page, and nothing there that search wouldn't show."""
import pytest
from app import models as M, routes_topics as T
from app.db import SessionLocal

@pytest.fixture
def ask(client, riya, monkeypatch):
    from app import config
    from app.cache import cache
    from tests.conftest import login
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(T.BASE["features"], "topicPages", True); monkeypatch.setattr(T, "PAGE", 2); cache.clear()
    u4 = login(client, "u4@demo.vibeloop.app"); ids = [client.post("/posts", headers=u4, json={"kind": "thought", "text": f"tea {n}", "tags": ["ChaiTime"]}).json()["id"] for n in range(5)]
    def get(tag="chaitime", **kw):
        r = client.get(f"/topics/{tag}", params=kw, headers=riya); assert r.status_code == 200, r.text; return r.json()
    get.ids = ids; return get

def test_page_by_page_each_post_once(ask):
    got, cur = [], None
    for _ in range(6):
        r = ask("%23ChaiTime", **({"cursor": cur} if cur else {})); got += [p["id"] for p in r["items"]]; cur = r["next"]
        if not cur: break
    assert got == ask.ids[::-1] and cur is None

def test_also_when_most_posts_are_not_for_this_viewer(ask, monkeypatch):
    monkeypatch.setattr(T, "READ", 2)
    with SessionLocal() as db:
        for i in ask.ids[1:]: db.get(M.Post, i).audience = "quiet"
        db.commit()
    got, cur = [], None
    for _ in range(6):
        r = ask(**({"cursor": cur} if cur else {})); got += [p["id"] for p in r["items"]]; cur = r["next"]
        if not cur: break
    assert got == ask.ids[:1]

def test_same_rules_as_search(ask, client, riya, monkeypatch):
    assert ask()["items"] and client.get("/topics/chaitime", params={"cursor": "x"}, headers=riya).status_code == 400
    with monkeypatch.context() as m: m.setattr("app.search_v3.restricted", lambda db, x: ["chai"]); assert ask()["items"] == []
    with SessionLocal() as db: db.add(M.Edge(user_id="usr_riya", kind="block", target="u4")); db.commit()
    assert ask()["items"] == []

def test_safe_search(ask, monkeypatch):
    monkeypatch.setitem(T.BASE["features"], "safeSearch", True); __import__("app.cache", fromlist=["cache"]).cache.clear(); assert ask()["items"]
    monkeypatch.setattr("app.safe_search.sensitive_terms", lambda db: ["chaitime"]); assert ask()["items"] == [] and ask()["next"] is None

def test_off(client, riya): assert client.get("/topics/chaitime", headers=riya).status_code == 404
