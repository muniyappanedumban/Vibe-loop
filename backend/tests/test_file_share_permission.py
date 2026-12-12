"""Roadmap M52 share permission (features.fileSharePermission, OFF): a sender can ask that a file isn't forwarded."""
from tests.test_v4 import upload
from tests.test_v5 import set_features
from tests.test_v6 import u

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def test_no_forward_file(client, riya, admin):
    pic = upload(client, riya, "keep.png", PNG)["url"]
    assert client.post("/conv/cv_u1/messages", headers=riya, json={"kind": "file", "attachment": {"url": pic}, "noForward": True}).status_code == 403   # OFF
    set_features(client, admin, fileSharePermission=True)
    try:
        assert client.post("/conv/cv_u1/messages", headers=riya, json={"text": "words", "noForward": True}).status_code == 400   # only a file
        m = client.post("/conv/cv_u1/messages", headers=riya, json={"kind": "file", "attachment": {"url": pic}, "noForward": True}); assert m.status_code == 200, m.text
        assert m.json().get("noForward") is True
        a1 = u(client, "u1")
        r = client.post(f"/messages/{m.json()['id']}/forward", headers=a1, json={"convId": "cv_u1"}); assert r.status_code == 409 and "forward" in r.text
        assert client.post(f"/messages/{m.json()['id']}/forward", headers=riya, json={"convId": "cv_u1"}).status_code == 200   # the sender may
    finally:
        set_features(client, admin, fileSharePermission=False)


def test_no_forward_per_item_in_a_batch_send(client, riya, admin):
    """vibeloop2: several files at once (messages/batch) take noForward per item, as a single send does."""
    a, b = (upload(client, riya, f"b{i}.png", PNG)["url"] for i in range(2))
    set_features(client, admin, fileSharePermission=True, chatMultiSend=True)
    try:
        r = client.post("/conv/cv_u1/messages/batch", headers=riya, json={"items": [{"kind": "file", "attachment": {"url": a}, "noForward": True}, {"kind": "file", "attachment": {"url": b}}]})
        assert r.status_code == 200, r.text
        rows = r.json() if isinstance(r.json(), list) else r.json().get("items", r.json().get("messages"))
        assert [m.get("noForward") is True for m in rows] == [True, False]
    finally:
        set_features(client, admin, fileSharePermission=False, chatMultiSend=False)
