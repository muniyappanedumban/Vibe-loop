"""Audit C4, features.commentFilters (OFF): an author reviews comments of people who don't follow them, and of new accounts."""
from app import models as M
from app.db import SessionLocal
from app.private_account import guarded


def test_comments_of_strangers_and_new_accounts_wait(client, monkeypatch):
    from app import config
    from app.cache import cache
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    with SessionLocal() as db:
        for i, old in (("cf_author", 900), ("cf_old", 900), ("cf_new", 1)):
            db.merge(M.User(id=i, email=f"{i}@t.example", handle="@" + i, name=i, password_hash="!x", created_at=M.now_ms() - old * 86_400_000, social={}))
        db.commit()
        a, old, new = (db.get(M.User, i) for i in ("cf_author", "cf_old", "cf_new"))
        a.social = {"privacy": {"guardStrangers": True}}; db.commit()
        assert not guarded(db, a, old)                                             # feature OFF
        monkeypatch.setitem(BASE["features"], "commentFilters", True); cache.clear(); db.info.clear()
        assert guarded(db, a, old)
        db.add(M.Edge(user_id="cf_old", kind="follow", target="cf_author")); db.commit(); assert not guarded(db, a, old)      # follows them
        a.social = {"privacy": {"guardNew": True}}; db.commit(); assert guarded(db, a, new) and not guarded(db, a, old)
        db.add(M.Friend(user_id="cf_author", friend_id="cf_new")); db.add(M.Friend(user_id="cf_new", friend_id="cf_author")); db.commit()
        assert not guarded(db, a, new)                                             # a friend is never held
        a.social = {}; db.commit(); assert not guarded(db, a, old)


def test_the_choice_is_saved_and_a_comment_is_held(client, riya, monkeypatch):
    from app import config
    from app.cache import cache
    from app.config_resolver import BASE
    from tests.test_addons_b7 import hdr
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "commentFilters", True); cache.clear()
    assert client.put("/social-prefs", headers=riya, json={"privacy": {"guardStrangers": True}}).json()["privacy"]["guardStrangers"] is True
    with SessionLocal() as db:
        db.merge(M.Post(id="cf_p", author_id="usr_riya", kind="thought", text="hello", audience="public"))
        for i in ("u4",):
            if (e := db.get(M.Edge, (i, "follow", "usr_riya"))): db.delete(e)
        for x, y in (("u4", "usr_riya"), ("usr_riya", "u4")):
            if (f := db.get(M.Friend, (x, y))): db.delete(f)
        db.commit()
    r = client.post("/posts/cf_p/comments", headers=hdr(client, "u4"), json={"text": "nice"}); assert r.status_code == 200 and r.json()["held"] is False, r.text   # the writer isn't told (only guard words are)
    with SessionLocal() as db: assert db.get(M.Comment, r.json()["comment"]["id"]).held is True      # but it waits for the author
