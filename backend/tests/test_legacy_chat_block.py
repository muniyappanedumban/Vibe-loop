"""The old POST /chats/{cid}/messages must not be a way around a block (old code answered 200)."""
import pytest
from sqlalchemy import delete, or_
from conftest import login
from app import models as M
from app.db import SessionLocal


def _count():
    with SessionLocal() as db: return db.query(M.Message).filter(M.Message.chat_id == "c1").count()


@pytest.mark.parametrize("blocker", ["riya", "u1"])
def test_block_stops_messages_and_reactions_both_ways(client, riya, blocker):
    u1 = login(client, "u1@demo.vibeloop.app")
    mid = client.post("/chats/c1/messages", headers=riya, json={"text": "before"}).json()["msgs"][-1]["id"]
    who, target = (riya, "u1") if blocker == "riya" else (u1, "usr_riya")
    assert client.post(f"/edges/block/{target}", headers=who).json()["on"] is True
    n = _count()
    for h in (riya, u1):
        assert client.post("/chats/c1/messages", headers=h, json={"text": "after"}).status_code == 403
        assert client.post(f"/chats/c1/messages/{mid}/react", headers=h, json={"moji": 3}).status_code == 403
        assert client.patch("/chats/c1", headers=h, json={"muted": True}).status_code == 200      # own settings still work
    assert _count() == n
    assert client.post(f"/edges/block/{target}", headers=who, json={"on": False}).json()["on"] is False   # the tip doesn't toggle a block off within 2 min: say it
    assert client.post("/chats/c1/messages", headers=riya, json={"text": "again"}).status_code == 200


def test_nobody_setting_is_respected_except_for_friends(client, riya):
    u1 = login(client, "u1@demo.vibeloop.app")
    with SessionLocal() as db:
        db.execute(delete(M.Friend).where(or_(M.Friend.user_id == "u1", M.Friend.user_id == "usr_riya"))); db.commit()
    assert client.patch("/me/profile", headers=u1, json={"who_can_message": "nobody"}).status_code == 200
    assert client.post("/chats/c1/messages", headers=riya, json={"text": "hi"}).status_code == 403
    with SessionLocal() as db:
        db.add_all([M.Friend(user_id="u1", friend_id="usr_riya"), M.Friend(user_id="usr_riya", friend_id="u1")]); db.commit()
    assert client.post("/chats/c1/messages", headers=riya, json={"text": "hi"}).status_code == 200


def test_groups_are_unchanged(client, riya):
    assert client.post("/edges/block/u2", headers=riya).json()["on"] is True
    assert client.post("/chats/c2/messages", headers=riya, json={"text": "hello group"}).status_code == 200


@pytest.mark.parametrize("how", ["suspended", "erased", "leaving"])
def test_nobody_writes_to_a_person_who_is_gone_or_leaving(client, riya, how):
    """vibeloop2 MED on 5778bd4c: the legacy 1:1 and Hush share one rule (routes_chat.one_to_one_ok), gone/leaving included."""
    from app import leaving
    with SessionLocal() as db:
        t = db.get(M.User, "u1")
        if how == "suspended": t.suspended = True
        elif how == "erased": t.settings = {**(t.settings or {}), "deletedAt": M.now_ms()}
        db.commit()
    if how == "leaving":
        import app.leaving as L
        orig = L.hidden_from; L.hidden_from = lambda me, x: x is not None and x.id == "u1"
    try: assert client.post("/chats/c1/messages", headers=riya, json={"text": "hi"}).status_code == 403
    finally:
        if how == "leaving": L.hidden_from = orig
