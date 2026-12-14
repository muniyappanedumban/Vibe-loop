"""Owner row 582 (Hush): friends talk freely; anyone else sends ONE message as a request; the recipient can't answer and
the sender can't send more until the recipient accepts; "friends only" refuses outright, "nobody" refuses sending; blocks refuse;
the recipient can hide (archive) a request so it leaves their list and stays theirs to bring back. Admin control of requests: no
separate switch exists (Hush chats follow features/screens of the chat module) — recorded on the row, not invented here."""
from app import models as M
from app.db import SessionLocal
from tests.test_live import person


def friends(a, b):
    with SessionLocal() as db: db.merge(M.Friend(user_id=a, friend_id=b)); db.merge(M.Friend(user_id=b, friend_id=a)); db.commit()

def who_can(uid, v):
    with SessionLocal() as db:
        u = db.get(M.User, uid); u.profile = {**(u.profile or {}), "who_can_message": v}; db.commit()

def dm(c, h, to): r = c.post("/conv", headers=h, json={"members": [to]}); return r

def send(c, h, cid, t="hi"): return c.post(f"/conv/{cid}/messages", headers=h, json={"text": t})


def test_friends_talk_freely(client):
    a, b = person("usr_mr_a"), person("usr_mr_b"); friends("usr_mr_a", "usr_mr_b")
    cid = dm(client, a, "usr_mr_b").json()["id"]
    assert send(client, a, cid).status_code == 200 and send(client, a, cid, "again").status_code == 200
    assert send(client, b, cid, "hey").status_code == 200
    assert not [c for c in client.get("/conv", headers=b).json() if c["id"] == cid][0]["request"]


def test_others_send_one_request_until_accepted(client, monkeypatch):
    from app import user_app
    real = user_app.setting
    monkeypatch.setattr(user_app, "setting", lambda db, k, u=None, mode=None: 1 if k == "limits.requestMessages" else real(db, k, u, mode))   # admin set 1
    a, b = person("usr_mr_c"), person("usr_mr_d")
    cid = dm(client, a, "usr_mr_d").json()["id"]
    assert send(client, a, cid).status_code == 200
    assert send(client, a, cid, "second").status_code == 409                       # admin limit 1 until accepted
    mine = [c for c in client.get("/conv", headers=b).json() if c["id"] == cid][0]
    assert mine["request"] is True
    assert send(client, b, cid, "reply").status_code == 200                        # owner 13 Dec: replying accepts
    mine = [c for c in client.get("/conv", headers=b).json() if c["id"] == cid][0]
    assert mine["request"] is False
    assert send(client, a, cid, "thanks").status_code == 200


def test_friends_only_nobody_and_blocks_refuse(client):
    a = person("usr_mr_e"); person("usr_mr_f"); person("usr_mr_g"); person("usr_mr_h")
    who_can("usr_mr_f", "friends")
    assert dm(client, a, "usr_mr_f").status_code == 403
    who_can("usr_mr_h", "nobody")
    r = dm(client, a, "usr_mr_h")
    assert r.status_code == 403 or send(client, a, r.json()["id"]).status_code == 403   # "nobody": no message gets through
    client.post("/edges/block/usr_mr_e", headers=person("usr_mr_g"))
    r = dm(client, a, "usr_mr_g"); assert r.status_code in (403, 404)


def test_recipient_hides_a_request(client):
    a, b = person("usr_mr_i"), person("usr_mr_j")
    cid = dm(client, a, "usr_mr_j").json()["id"]; send(client, a, cid)
    assert client.post(f"/conv/{cid}/archive", headers=b, json={"archived": True}).json()["archived"] is True
    row = [c for c in client.get("/conv", headers=b).json() if c["id"] == cid]
    assert not row or row[0]["archived"] is True                                   # out of the main list (or flagged archived)
    assert [c for c in client.get("/conv", headers=a).json() if c["id"] == cid][0]["archived"] is False   # only for the one who hid it
