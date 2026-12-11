"""R187 §3 search from a profile: author= keeps to that person's posts, Videos and Audio, under the same visibility as any search."""
from app import models as M
from app.db import SessionLocal
from tests.test_v5 import set_features


def _seed():
    with SessionLocal() as db:
        for uid, prof in (("cx_a", {}), ("cx_b", {}), ("cx_priv", {"social_private": True})):
            if not db.get(M.User, uid): db.add(M.User(id=uid, email=f"{uid}@t.example", handle="@" + uid.replace("_", ""), name=uid, role="user", password_hash="!x", profile=prof))
        db.flush()
        for pid, uid in (("cx_pa", "cx_a"), ("cx_pb", "cx_b"), ("cx_pp", "cx_priv")):
            if not db.get(M.Post, pid): db.add(M.Post(id=pid, author_id=uid, kind="thought", text=f"zqctx from {uid}"))
        db.commit()


def _ask(client, h, **kw): return client.get("/search/all", headers=h, params={"q": "zqctx", **kw})


def test_a_profile_search_keeps_to_that_persons_posts_and_post_kinds(client, riya, admin):
    _seed()
    set_features(client, admin, unifiedSearch=True)
    try:
        r = _ask(client, riya, author="cx_a"); assert r.status_code == 200, r.text
        res = r.json()["results"]
        assert set(res) <= {"posts", "flicks", "audio"}
        assert [x["id"] for x in res["posts"]] == ["cx_pa"]
        assert {x["id"] for x in _ask(client, riya).json()["results"]["posts"]} >= {"cx_pa", "cx_pb"}       # without author: everyone's
    finally: set_features(client, admin, unifiedSearch=False)


def test_a_private_account_stays_private_inside_its_profile_search(client, riya, admin):
    _seed()
    set_features(client, admin, unifiedSearch=True)
    try:
        assert _ask(client, riya, author="cx_priv").json()["results"].get("posts", []) == []
    finally: set_features(client, admin, unifiedSearch=False)
