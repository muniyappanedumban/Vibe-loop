"""R187 §2 stories (Blinks) in search: only live public stories; an expired one, a story for some people only, and a private account's stay out."""
from app import models as M
from app.db import SessionLocal
from tests.test_v5 import set_features


def _seed():
    now = M.now_ms()
    with SessionLocal() as db:
        if not db.get(M.User, "st_priv"):
            db.add(M.User(id="st_priv", email="st_priv@t.example", handle="@stpriv", name="St Priv", role="user", password_hash="!x", profile={"social_private": True})); db.flush()
        rows = (("st_live", "usr_riya", {}), ("st_old", "usr_riya", {"expires_at": now - 1000}), ("st_close", "usr_riya", {"close": True}),
                ("st_some", "usr_riya", {"include_ids": ["u2"]}), ("st_priv_s", "st_priv", {}))
        for sid, uid, kw in rows:
            if not db.get(M.Spark, sid): db.add(M.Spark(id=sid, author_id=uid, hue=200, text=f"zqstory {sid}", **kw))
        db.commit()


def test_only_live_public_stories_are_found(client, riya, admin):
    _seed()
    set_features(client, admin, unifiedSearch=True)
    try:
        r = client.get("/search/all", headers=riya, params={"q": "zqstory", "cats": "blinks", "limit": 20}); assert r.status_code == 200, r.text
        ids = {x["id"] for x in r.json()["results"]["blinks"]}
        assert "st_live" in ids
        assert not ids & {"st_old", "st_close", "st_some", "st_priv_s"}, ids      # expired, close friends, chosen people (even one of them), private account
    finally: set_features(client, admin, unifiedSearch=False)
