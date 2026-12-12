"""R187 search privacy: a private account, a blocked person and a story are never in /search/all, /search/v2 or /search/v3 for someone who may not see them."""
from app import models as M
from app.db import SessionLocal
from tests.test_v5 import set_features


PRIVATE, BLOCKED, OPEN = "zqpriv hidden post", "zqpriv blocked post", "zqpriv open post"


def _seed():
    with SessionLocal() as db:
        for uid, name, prof in (("sp_priv", "Zqpriv Hidden", {"social_private": True}), ("sp_blk", "Zqpriv Blocked", {}), ("sp_open", "Zqpriv Open", {})):
            if not db.get(M.User, uid):
                db.add(M.User(id=uid, email=f"{uid}@t.example", handle="@" + uid.replace("_", ""), name=name, role="user", password_hash="!x", profile=prof))
        db.flush()
        db.add(M.Post(id="sp_post_priv", author_id="sp_priv", kind="thought", text=PRIVATE))
        db.add(M.Post(id="sp_post_blk", author_id="sp_blk", kind="thought", text=BLOCKED))
        db.add(M.Post(id="sp_post_open", author_id="sp_open", kind="thought", text=OPEN))
        db.add(M.Edge(user_id="usr_riya", kind="block", target="sp_blk"))
        db.commit()


def _cleanup():
    with SessionLocal() as db:
        db.query(M.Edge).filter_by(user_id="usr_riya", target="sp_blk").delete()
        db.commit()


def _texts(payload) -> str:
    return repr(payload)


def test_private_posts_and_blocked_people_never_show_on_any_search(client, riya, admin):
    _seed()
    set_features(client, admin, unifiedSearch=True)
    try:
        for path, params in (
            ("/search/all", {"q": "zqpriv", "cats": "people,posts"}),
            ("/search/v2", {"q": "zqpriv"}),
            ("/search/v3", {"q": "zqpriv"}),
        ):
            r = client.get(path, headers=riya, params=params)
            assert r.status_code == 200, (path, r.text)
            body = _texts(r.json())
            assert PRIVATE not in body and "sp_post_priv" not in body, (path, body)   # a private account can be found (to ask to follow); what it made can't
            assert "sp_blk" not in body and BLOCKED not in body, (path, body)
            assert "sp_open" in body or OPEN in body, (path, body)
    finally:
        set_features(client, admin, unifiedSearch=False)
        _cleanup()


def test_no_story_kind_result_on_any_search(client, riya, admin):
    set_features(client, admin, unifiedSearch=True)
    try:
        for path, params in (("/search/all", {"q": "zqpriv"}), ("/search/v2", {"q": "zqpriv"}), ("/search/v3", {"q": "zqpriv"})):
            body = _texts(client.get(path, headers=riya, params=params).json())
            assert "'story'" not in body and '"story"' not in body, (path, body)
    finally:
        set_features(client, admin, unifiedSearch=False)
