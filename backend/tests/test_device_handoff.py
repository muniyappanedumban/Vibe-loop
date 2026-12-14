"""Owner 12 Dec (e): send to my devices. OFF = 404; only your own uploads; another device takes it once and it is gone;
the sending device never takes its own item; other people never see it."""
from tests.conftest import login
from tests.test_v5 import set_features


def test_off_by_default(client, riya):
    assert client.post("/me/handoff", headers=riya, json={"text": "hi"}).status_code == 404
    assert client.post("/me/handoff/take", headers=riya).status_code == 404


def test_send_take_once_and_never_to_the_sender_or_others(client, riya, admin):
    set_features(client, admin, deviceHandoff=True)
    try:
        phone = {**riya, "X-Device-Id": "phone-1"}; mac = {**riya, "X-Device-Id": "mac-1"}
        assert client.post("/me/handoff", headers=phone, json={}).status_code == 400
        assert client.post("/me/handoff", headers=phone, json={"mediaUrl": "/media/not_mine.jpg"}).status_code == 400
        r = client.post("/me/handoff", headers=phone, json={"text": "  OTP-free note for my laptop  "}); assert r.status_code == 200, r.text
        assert client.post("/me/handoff/take", headers=phone).json()["items"] == []          # the sender doesn't take its own
        assert client.post("/me/handoff/take", headers=admin).json()["items"] == []          # another person sees nothing
        got = client.post("/me/handoff/take", headers=mac).json()["items"]
        assert [x["text"] for x in got] == ["OTP-free note for my laptop"] and got[0]["from"] == "phone-1" and "exp" not in got[0]
        assert client.post("/me/handoff/take", headers=mac).json()["items"] == []            # delivered once, then gone
        from app.db import SessionLocal
        from app import models as M
        with SessionLocal() as db: assert db.get(M.KV, ("handoff", "usr_riya")) is None      # nothing kept after delivery
    finally: set_features(client, admin, deviceHandoff=False)
