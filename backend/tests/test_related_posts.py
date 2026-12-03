"""G17 "more like this" (features.relatedPosts, OFF): what the post is about, and the feed's rules about who sees what."""
import pytest
from app import models as M
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal


@pytest.fixture()
def on(client, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "relatedPosts", True); cache.clear(); yield; cache.clear()


def add(*rows):
    """(id, author, tags, interest, extra) → saved, the first one the newest"""
    with SessionLocal() as db:
        for n, (i, a, tags, interest, kw) in enumerate(rows): db.add(M.Post(**{"id": i, "author_id": a, "kind": "thought", "text": "z", "tags": tags, "interest": interest, "audience": "public", "at": M.now_ms() - 1000 * (n + 1), **kw}))
        db.commit()


def ids(c, h, pid="zq0", **kw):
    r = c.get(f"/posts/{pid}/related", headers=h, params=kw); assert r.status_code == 200, r.text; return [x["id"] for x in r.json()["items"]]


def test_off_by_default(client, riya):
    add(("zq0", "u1", ["zqa"], "Life", {})); assert client.get("/posts/zq0/related", headers=riya).status_code == 404


def test_nearest_first_and_two_from_one_person(client, riya, on):
    add(("zq0", "u1", ["zqa", "zqb"], "Zqtopic", {}), ("zq1", "u2", [], "Zqtopic", {}), ("zq2", "u3", ["zqa"], "Life", {}), ("zq3", "u4", ["zqa", "ZQB"], "Life", {}),
        ("zq4", "u5", ["other"], "Life", {}), ("zq5", "u2", [], "zqtopic", {}), ("zq6", "u2", [], "Zqtopic", {}))
    assert ids(client, riya) == ["zq3", "zq2", "zq1", "zq5"] and ids(client, riya, limit=1) == ["zq3"]
    add(("zq9", "u1", [], "Life", {})); assert ids(client, riya, "zq9") == []      # about nothing in particular
    assert client.get("/posts/nope/related", headers=riya).status_code == 404


def test_the_feeds_rules_count(client, riya, on):
    add(("zq0", "u1", ["zqa"], "Life", {}), ("zq1", "u2", ["zqa"], "Life", {"hidden": True}), ("zq2", "u3", ["zqa"], "Life", {"audience": "circle"}), ("zq3", "u4", ["zqa"], "Life", {}),
        ("zq4", "u5", ["zqa"], "Life", {}), ("zq5", "u2", ["zqa"], "Life", {}), ("zq6", "u6", ["zqa"], "Life", {"publish_at": M.now_ms() + 10**8}), ("zq7", "u3", ["zqa"], "Life", {"audience": "quiet"}))
    with SessionLocal() as db:
        db.add(M.Edge(user_id="u4", target="usr_riya", kind="block")); db.commit()
    assert client.post("/posts/zq4/not-interested", headers=riya, json={}).status_code in (200, 403)
    with SessionLocal() as db:
        if not db.get(M.Edge, ("usr_riya", "ni_post", "zq4")): db.add(M.Edge(user_id="usr_riya", target="zq4", kind="ni_post")); db.commit()
    assert ids(client, riya) == ["zq5"]


def test_safe_search_counts(client, riya, on, monkeypatch):
    monkeypatch.setitem(BASE["features"], "safeSearch", True); cache.clear()
    add(("zq0", "u1", ["zqa"], "Life", {}), ("zq1", "u2", ["zqa"], "Life", {}), ("zq2", "u3", ["zqa"], "Life", {}))
    with SessionLocal() as db: db.merge(M.KV(ns="post_label", key="zq1", value={"sensitive": True})); db.commit()
    assert ids(client, riya) == ["zq2"]
