"""A signed-out phone gets no more push messages of that account."""
from sqlalchemy import select
from app import models as M
from app.db import SessionLocal
from tests.conftest import login

T = "ExponentPushToken[out%d]"


def reg(client, h, n): assert client.post("/push/token", headers=h, json={"token": T % n, "platform": "ios"}).status_code == 200
def tokens(uid):
    with SessionLocal() as db: return sorted(db.scalars(select(M.PushToken.token).where(M.PushToken.user_id == uid, M.PushToken.token.like("%[out%"))))


def test_logout_drops_this_phone_only(client, riya):
    reg(client, riya, 1); reg(client, login(client, "riya@vibeloop.app"), 2)
    assert client.post("/auth/logout", headers=riya, json={"pushToken": T % 1}).status_code == 200
    assert tokens("usr_riya") == [T % 2] and client.get("/me", headers=riya).status_code == 401


def test_logout_without_a_token_drops_this_sign_ins_phone(client):
    for body in (None, {}, {"pushToken": None}):
        h = login(client, "riya@vibeloop.app"); reg(client, h, 1)
        assert client.post("/auth/logout", headers=h, **({"json": body} if body is not None else {})).status_code == 200
        assert tokens("usr_riya") == [] and client.get("/me", headers=h).status_code == 401


def test_nobody_can_drop_someone_elses_phone(client, riya):
    reg(client, riya, 1); u1 = login(client, "u1@demo.vibeloop.app")
    assert client.post("/auth/logout", headers=u1, json={"pushToken": T % 1}).status_code == 200
    assert tokens("usr_riya") == [T % 1]


def test_sign_out_everywhere_drops_every_phone(client, riya):
    reg(client, riya, 1); reg(client, riya, 2); u1 = login(client, "u1@demo.vibeloop.app"); reg(client, u1, 3)
    assert client.post("/auth/logout-all", headers=riya).status_code == 200
    assert tokens("usr_riya") == [] and tokens("u1") == [T % 3]


def test_the_phone_moves_to_the_account_that_registers_it(client, riya):
    reg(client, riya, 1); u1 = login(client, "u1@demo.vibeloop.app"); reg(client, u1, 1)
    assert tokens("usr_riya") == [] and tokens("u1") == [T % 1]
