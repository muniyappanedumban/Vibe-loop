"""Owner docs B 58 + 61: public Watch, Trending, Categories, Communities and embeds. OFF = not found; only public Drops of visible members; never indexed."""
from app import models as M
from app.cache import cache
from app.db import SessionLocal

PATHS = ("/_site/watch", "/_site/trending", "/_site/categories", "/_site/c/Food", "/_site/communities")


def put(client, admin, **f):
    b = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    assert client.put("/admin/config/base", json={**b, "features": {**(b.get("features") or {}), **f}}, headers=admin).status_code == 200


def fresh():
    for k in ("watch", "trending", "categories", "c:Food"): cache.delete(f"site:d:{k}")


def seed():
    fresh()
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); u.verified = True
        a = M.Post(author_id=u.id, kind="motion", media_kind="video", media_url="/media/x.mp4", text="Public Flick for Watch", interest="Food", audience="public")
        db.add_all([a, M.Post(author_id=u.id, kind="motion", media_kind="video", text="Circle-only Flick", interest="Food", audience="circle"),
                    M.Town(name="Open Hood QA", open=True, owner_id=u.id), M.Town(name="Closed Hood QA", open=False, owner_id=u.id)])
        db.flush(); db.add(M.PostReaction(user_id="u1", post_id=a.id, kind="love") if hasattr(M.PostReaction, "kind") else M.PostReaction(user_id="u1", post_id=a.id)); db.commit(); return a.id


def test_off_by_default(client):
    pid = seed()
    for path in (*PATHS, f"/_site/embed/p/{pid}"): assert client.get(path).status_code == 404, path
    assert "/watch" not in client.get("/_site/").text


def test_only_public_content_is_shown(client, admin):
    seed(); put(client, admin, **{"publicSite.discover": True})
    for path in ("/_site/watch", "/_site/trending", "/_site/c/Food"):
        r = client.get(path); assert r.status_code == 200 and "Public Flick for Watch" in r.text and "Circle-only" not in r.text and "noindex" in r.text, path
    assert "Food" in client.get("/_site/categories").text and client.get("/_site/c/Nothing-here").status_code == 404 and client.get("/_site/c/" + "x" * 41).status_code == 404
    t = client.get("/_site/communities").text; assert "Open Hood QA" in t and "Closed Hood QA" not in t
    assert "/watch" in client.get("/_site/").text


def test_someone_who_goes_private_is_gone_at_once_though_the_list_is_kept(client, admin):
    seed(); put(client, admin, **{"publicSite.discover": True}); assert "Public Flick" in client.get("/_site/watch").text
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "social_private": True}; db.commit()
    assert "Public Flick" not in client.get("/_site/watch").text


def test_an_embed_needs_the_authors_choice(client, admin):
    pid = seed(); put(client, admin, **{"publicSite.embed": True}); url = f"/_site/embed/p/{pid}"
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); s = dict(u.social or {}); u.social = {**s, "privacy": {**(s.get("privacy") or {}), "searchEngines": False}}; db.commit()
    assert client.get(url).status_code == 404 and "Put this Drop" not in client.get(f"/_site/p/{pid}").text
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); s = dict(u.social or {}); u.social = {**s, "privacy": {**(s.get("privacy") or {}), "searchEngines": True}}; db.commit()
    r = client.get(url); assert r.status_code == 200 and "Public Flick" in r.text and "<script" not in r.text and "frame-ancestors *" in r.headers["content-security-policy"]
    assert f"/embed/p/{pid}" in client.get(f"/_site/p/{pid}").text
    assert client.put("/admin/site/settings", headers=admin, json={"sections": {"posts": False}}).status_code == 200 and client.get(url).status_code == 404
