"""Photos and videos encrypted on the phone (features.e2eeMedia, OFF): the server keeps only encrypted bytes, the key travels inside the encrypted message."""
import base64, os
from tests.test_v6 import key, u, set_features
from tests.test_v4 import upload

SEALED = b"VLENC1\n" + os.urandom(300)

def setup(client, riya, admin):
    a1 = u(client, "u1")
    client.put("/keys", headers=riya, json={"publicKey": key(1), "deviceId": "phone"}); client.put("/keys", headers=a1, json={"publicKey": key(2), "deviceId": "pixel"})
    enc = {"v": 2, "nonce": base64.b64encode(b"n" * 24).decode(), "boxes": {key(1): base64.b64encode(b"c" * 40).decode(), key(2): base64.b64encode(b"d" * 40).decode()}, "senderKey": key(1)}
    return a1, enc

def test_off_by_default(client, riya, admin):
    a1, enc = setup(client, riya, admin)
    r = client.post("/uploads", headers=riya, json={"filename": "p.vlenc", "size": len(SEALED), "mime": ""}); assert r.status_code == 403
    assert client.post("/conv/cv_u1/messages", headers=riya, json={"enc": enc, "encFiles": ["/media/x.vlenc"]}).status_code == 403

def test_encrypted_photo_reaches_only_the_chat(client, riya, admin):
    a1, enc = setup(client, riya, admin); set_features(client, admin, e2eeMedia=True)
    f = upload(client, riya, "photo.vlenc", SEALED); assert f["kind"] == "sealed" and f["mime"] == "application/octet-stream"
    # not the magic: refused (a plain photo can't pass as encrypted, nor the other way round)
    r = client.post("/uploads", headers=riya, json={"filename": "x.vlenc", "size": 8, "mime": ""}).json()["uploadId"]
    assert client.put(f"/uploads/{r}/chunk?offset=0", headers={**riya, "Content-Type": "application/octet-stream"}, content=b"\xff\xd8\xff\xe0abcd").status_code == 415
    assert client.post("/conv/cv_u1/messages", headers=riya, json={"text": "hi", "encFiles": [f["url"]]}).status_code == 400      # only inside an encrypted message
    assert client.post("/conv/cv_u1/messages", headers=a1, json={"enc": {**enc, "senderKey": key(2)}, "encFiles": [f["url"]]}).status_code == 400   # somebody else's file
    plain = upload(client, riya, "a.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 64)
    assert client.post("/conv/cv_u1/messages", headers=riya, json={"enc": enc, "encFiles": [plain["url"]]}).status_code == 400      # not encrypted
    stranger = u(client, "u2")
    assert client.get(f["url"], headers=a1).status_code in (403, 404) and client.get(f["url"], headers=stranger).status_code in (403, 404)
    m = client.post("/conv/cv_u1/messages", headers=riya, json={"enc": enc, "encFiles": [f["url"]]}); assert m.status_code == 200, m.text
    assert m.json()["enc"]["files"] == [f["url"]] and m.json()["text"] == "[encrypted]"
    got = client.get(f["url"], headers=a1); assert got.status_code == 200 and got.content == SEALED      # the same encrypted bytes, nothing changed or read
    assert client.get(f["url"], headers=stranger).status_code in (403, 404)

def test_sealed_file_has_one_door(client, riya, admin):
    """vibeloop5 FIX 1: an encrypted file can't go out as an ordinary attachment (a group, a plain chat) nor open anywhere it was attached otherwise."""
    a1, enc = setup(client, riya, admin); set_features(client, admin, e2eeMedia=True)
    f = upload(client, riya, "photo.vlenc", SEALED)
    for conv in ("cv_weekend", "cv_u1"):
        assert client.post(f"/conv/{conv}/messages", headers=riya, json={"kind": "file", "attachment": {"url": f["url"]}}).status_code == 400
    assert client.get(f["url"], headers=riya).status_code == 200 and client.get(f["url"], headers=a1).status_code == 404
