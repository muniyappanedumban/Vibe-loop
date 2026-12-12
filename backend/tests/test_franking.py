"""L1531 message franking (features.messageFranking, OFF): a person can prove to staff what someone sent them in a sealed chat.
The server never sees the text unless the reporter shares it, and a changed text, key or chat can't be proven."""
import base64, hashlib, hmac, os
from app import models as M
from app.db import SessionLocal
from tests.test_v6 import key, u, set_features

def sealed(fk: bytes, text: str):
    fc = base64.b64encode(hmac.new(fk, text.encode(), hashlib.sha512).digest()).decode()
    return {"v": 2, "nonce": base64.b64encode(b"n" * 24).decode(), "boxes": {key(1): base64.b64encode(b"c" * 40).decode(), key(2): base64.b64encode(b"d" * 40).decode()}, "senderKey": key(1), "fc": fc}

def setup(client, riya):
    a1 = u(client, "u1")
    client.put("/keys", headers=riya, json={"publicKey": key(1), "deviceId": "phone"}); client.put("/keys", headers=a1, json={"publicKey": key(2), "deviceId": "pixel"})
    return a1

def test_off_drops_the_commitment_and_refuses_reports(client, riya):
    a1 = setup(client, riya); fk = os.urandom(32)
    r = client.post("/conv/cv_u1/messages", headers=riya, json={"enc": sealed(fk, "you'll regret this")}); assert r.status_code == 200, r.text
    with SessionLocal() as db: m = db.get(M.ChatMsg, r.json()["id"]); assert "fc" not in m.enc and "ft" not in m.enc
    assert client.post(f"/conv/cv_u1/messages/{r.json()['id']}/report-proven", headers=a1, json={"text": "x", "fk": base64.b64encode(fk).decode()}).status_code == 403

def test_proven_report_and_what_fails(client, riya, admin):
    a1 = setup(client, riya); set_features(client, admin, messageFranking=True)
    fk = os.urandom(32); text = "you'll regret this"; b64 = base64.b64encode(fk).decode()
    mid = client.post("/conv/cv_u1/messages", headers=riya, json={"enc": sealed(fk, text)}).json()["id"]
    with SessionLocal() as db: m = db.get(M.ChatMsg, mid); assert m.enc["fc"] and m.enc["ft"] and m.text == "[encrypted]"   # the server holds no text
    url = f"/conv/cv_u1/messages/{mid}/report-proven"
    assert client.post(url, headers=a1, json={"text": "something else", "fk": b64}).status_code == 400          # a different text
    assert client.post(url, headers=a1, json={"text": text, "fk": base64.b64encode(os.urandom(32)).decode()}).status_code == 400   # another key
    assert client.post(url, headers=riya, json={"text": text, "fk": b64}).status_code == 404                     # not your own message
    with SessionLocal() as db: db.get(M.ChatMsg, mid).enc = {**m.enc, "ft": "0" * 64}; db.commit()
    assert client.post(url, headers=a1, json={"text": text, "fk": b64}).status_code == 400                       # the server's tag must hold
    with SessionLocal() as db: db.get(M.ChatMsg, mid).enc = m.enc; db.commit()
    r = client.post(url, headers=a1, json={"text": text, "fk": b64}); assert r.status_code == 200 and r.json()["proven"], r.text
    p = client.get(f"/admin/reports/{r.json()['id']}/proof", headers=admin); assert p.status_code == 200 and p.json()["text"] == text and p.json()["sender"] == "usr_riya"
    assert client.get(f"/admin/reports/{r.json()['id']}/proof", headers=a1).status_code in (401, 403)

def test_a_message_without_proof_cant_be_proven(client, riya, admin):
    a1 = setup(client, riya); set_features(client, admin, messageFranking=True)
    enc = sealed(os.urandom(32), "hi"); enc.pop("fc")
    mid = client.post("/conv/cv_u1/messages", headers=riya, json={"enc": enc}).json()["id"]
    assert client.post(f"/conv/cv_u1/messages/{mid}/report-proven", headers=a1, json={"text": "hi", "fk": base64.b64encode(os.urandom(32)).decode()}).status_code == 409
