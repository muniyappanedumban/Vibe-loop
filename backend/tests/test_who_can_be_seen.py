"""is_open()/is_here() (asked per row, quick) must let through exactly the people open_to()/here() let through: they decide who can be seen."""
from sqlalchemy import select, update
from app import models as M
from app.db import SessionLocal
from app.routes_search2 import here, is_here, is_open, open_to


def test_the_quick_question_gives_the_same_answer(client, riya):
    from app.leaving import LIST
    rid = client.get("/me", headers=riya).json()["id"]; tag = "wcbs_"
    kinds = ["plain", "private", "private_followed", "odd_privacy", "suspended", "erased", "leaving", "i_blocked", "blocked_me", "null_social"]
    with SessionLocal() as db:
        try:
            for k in kinds:
                x = M.User(id=tag + k, handle=tag + k, name=k, email=f"{tag}{k}@example.com", password_hash="x", social={"privacy": {"privateAccount": True}} if k.startswith("private") else {"privacy": "odd"} if k == "odd_privacy" else {},
                           settings={"deletedAt": "1"} if k == "erased" else {}, suspended=k == "suspended")
                db.add(x)
            db.flush()
            for k, kind in (("private_followed", "follow"), ("i_blocked", "block")): db.add(M.Edge(user_id=rid, kind=kind, target=tag + k))
            db.add(M.Edge(user_id=tag + "blocked_me", kind="block", target=rid)); db.add(M.KV(ns=LIST, key=tag + "leaving", value={}))
            for k in kinds: db.add(M.Post(id=tag + k, author_id=tag + k, kind="photo", text="x", at=M.now_ms()))
            db.flush(); db.execute(update(M.User).where(M.User.id == tag + "null_social").values(social=None) if M.User.__table__.c.social.nullable else select(1))
            for u in (db.get(M.User, rid), db.get(M.User, tag + "private"), db.get(M.User, tag + "blocked_me")):
                ids = lambda q: set(db.scalars(q))   # noqa: E731
                assert ids(select(M.User.id).where(is_here(u))) == ids(here(u))
                assert ids(select(M.Post.id).where(is_open(M.Post.author_id, u))) == ids(select(M.Post.id).where(M.Post.author_id.in_(open_to(u))))
            mine = ids(select(M.Post.id).where(M.Post.id.startswith(tag), is_open(M.Post.author_id, db.get(M.User, rid))))
            assert {tag + "plain", tag + "private_followed"} <= mine
            assert not mine & {tag + k for k in ("private", "odd_privacy", "suspended", "erased", "leaving", "i_blocked", "blocked_me")}
        finally: db.rollback()
