"""L1270: a photo chain in a chat (features.photoReplyChain, OFF): a prompt, and every reply to it must be a photo."""
from tests.test_v4 import upload
from tests.test_v5 import set_features
from tests.test_v6 import u

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def test_photo_chain(client, riya, admin):
    assert client.post("/conv/cv_u1/photo-chain", headers=riya, json={"text": "show your desk"}).status_code == 403    # OFF
    set_features(client, admin, photoReplyChain=True)
    try:
        r = client.post("/conv/cv_u1/photo-chain", headers=riya, json={"text": "show your desk"}); assert r.status_code == 200, r.text
        root = r.json()["id"]; a1 = u(client, "u1")
        words = client.post("/conv/cv_u1/messages", headers=a1, json={"text": "mine is messy", "replyTo": root})
        assert words.status_code == 400 and "photo" in words.text                                                   # words are refused
        pic = upload(client, a1, "desk.png", PNG)["url"]
        ok = client.post("/conv/cv_u1/messages", headers=a1, json={"kind": "file", "attachment": {"url": pic}, "replyTo": root}); assert ok.status_code == 200, ok.text
        chain = client.get(f"/conv/cv_u1/photo-chain/{root}", headers=riya); assert chain.status_code == 200
        assert [m["id"] for m in chain.json()] == [ok.json()["id"]]
        plain = client.post("/conv/cv_u1/messages", headers=a1, json={"text": "a normal message"}).json()["id"]
        assert client.post("/conv/cv_u1/messages", headers=riya, json={"text": "a normal reply", "replyTo": plain}).status_code == 200   # other replies are untouched
        set_features(client, admin, photoReplyChain=False)          # switched off: a prompt made while on no longer forces photos
        assert client.post("/conv/cv_u1/messages", headers=a1, json={"text": "words again", "replyTo": root}).status_code == 200
    finally:
        set_features(client, admin, photoReplyChain=False)
