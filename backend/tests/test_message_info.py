"""vlq #369: message info. Hidden people are never shown, in either direction."""
import pytest
from app.db import SessionLocal
from app import models as M
from app.config_resolver import BASE
from tests.conftest import login
from tests.test_trust_safety import cfg


def _prof(uid, **kv):
    with SessionLocal() as db:
        x = db.get(M.User, uid); x.profile = {**(x.profile or {}), **kv}; db.commit()


def _chat_rule(uid, cid):
    with SessionLocal() as db:
        x = db.get(M.User, uid); x.settings = {**(x.settings or {}), "privacyRules": {"receiptsOffChats": [cid]}}; db.commit()


def _read_message(client, riya):
    a1 = login(client, "u1@demo.vibeloop.app")
    m = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "one"}).json()
    client.get("/conv/cv_u1/messages", headers=a1)
    assert client.post("/conv/cv_u1/read", headers=a1, json={"upTo": m["id"]}).status_code == 200
    return a1, m["id"]


def _info(client, h, mid):
    return client.get(f"/messages/{mid}/info", headers=h)


def test_on_by_default_sender_only_and_admin_off_wins(client, riya, admin):
    a1, mid = _read_message(client, riya)
    assert BASE["features"]["messageInfo"] is True and client.get("/me/profile", headers=riya).json()["message_info"] is True
    assert _info(client, riya, mid).status_code == 200
    assert _info(client, a1, mid).status_code == 404                     # not the sender
    cfg(client, admin, {"features": {"messageInfo": False}})
    assert _info(client, riya, mid).status_code == 403


def test_control_delivered_then_read(client, riya):
    a1 = login(client, "u1@demo.vibeloop.app")
    mid = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "one"}).json()["id"]
    d = _info(client, riya, mid).json(); assert (d["deliveredCount"], d["readCount"]) == (0, 0)
    client.get("/conv/cv_u1/messages", headers=a1)
    d = _info(client, riya, mid).json(); assert (d["deliveredCount"], d["readCount"]) == (1, 0)
    client.post("/conv/cv_u1/read", headers=a1, json={"upTo": mid})
    d = _info(client, riya, mid).json(); assert (d["deliveredCount"], d["readCount"]) == (1, 1) and d["youSeeRead"]


HIDE = {"message info off": lambda u: _prof(u, message_info=False), "receipts off": lambda u: _prof(u, chat_read_receipts=False),
        "receipts off in this chat": lambda u: _chat_rule(u, "cv_u1")}


@pytest.mark.parametrize("how", HIDE)
def test_hidden_recipient_is_not_exposed_even_for_an_earlier_read(client, riya, how):
    _, mid = _read_message(client, riya)
    assert _info(client, riya, mid).json()["readCount"] == 1             # it really was recorded
    HIDE[how]("u1")
    d = _info(client, riya, mid).json()
    assert (d["deliveredCount"], d["readCount"]) == (0, 0) and all(x["deliveredAt"] is None and x["readAt"] is None for x in d["items"])


@pytest.mark.parametrize("how", HIDE)
def test_hidden_viewer_sees_nobody(client, riya, how):
    _, mid = _read_message(client, riya); HIDE[how]("usr_riya")
    r = _info(client, riya, mid)
    if how == "message info off": assert r.status_code == 403
    else: assert r.status_code == 200 and (r.json()["deliveredCount"], r.json()["readCount"], r.json()["youSeeRead"]) == (0, 0, False)


def test_rule_for_another_chat_does_not_hide(client, riya):
    _, mid = _read_message(client, riya); _chat_rule("u1", "cv_weekend")
    assert _info(client, riya, mid).json()["readCount"] == 1


def test_switch_round_trip(client, riya):
    _, mid = _read_message(client, riya)
    assert client.patch("/me/profile", headers=riya, json={"message_info": False}).json()["message_info"] is False
    assert _info(client, riya, mid).status_code == 403
    client.patch("/me/profile", headers=riya, json={"message_info": True}); assert _info(client, riya, mid).status_code == 200
