"""L1514 sealed sender (features.sealedSender, OFF): delivery without sign-in, nothing about the sender kept, certificates verifiable."""
import base64, json, os
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from app import models as M
from app.db import SessionLocal
from tests.test_v6 import key, u, set_features

ENV = base64.b64encode(os.urandom(120)).decode()

def test_off_by_default(client, riya):
    assert client.post("/sealed-sender/certificate", headers=riya, json={"senderKey": key(1)}).status_code == 403
    assert client.post("/sealed-sender/deliver/usr_riya", json={"envelope": ENV}, headers={"X-Access-Key": base64.b64encode(os.urandom(16)).decode()}).status_code == 401

def test_certificate_delivery_inbox(client, riya, admin):
    a1 = u(client, "u1"); set_features(client, admin, sealedSender=True)
    client.put("/keys", headers=riya, json={"publicKey": key(1), "deviceId": "phone"})
    assert client.post("/sealed-sender/certificate", headers=riya, json={"senderKey": key(2)}).status_code == 400      # not her device
    c = client.post("/sealed-sender/certificate", headers=riya, json={"senderKey": key(1)}).json()
    pk = Ed25519PublicKey.from_public_bytes(base64.b64decode(client.get("/sealed-sender/key").json()["publicKey"]))
    raw = base64.b64decode(c["cert"]); pk.verify(base64.b64decode(c["sig"]), raw)                                     # raises if forged
    assert json.loads(raw)["sender"] == "usr_riya" and json.loads(raw)["key"] == key(1)
    ak = base64.b64encode(os.urandom(16)).decode()
    assert client.put("/sealed-sender/access", headers=a1, json={"accessKey": ak}).status_code == 200
    bad = base64.b64encode(os.urandom(16)).decode()
    assert client.post("/sealed-sender/deliver/u1", json={"envelope": ENV}, headers={"X-Access-Key": bad}).status_code == 401
    assert client.post("/sealed-sender/deliver/nobody", json={"envelope": ENV}, headers={"X-Access-Key": ak}).status_code == 401
    r = client.post("/sealed-sender/deliver/u1", json={"envelope": ENV}, headers={"X-Access-Key": ak}); assert r.status_code == 200, r.text
    with SessionLocal() as db:
        row = db.get(M.KV, ("ssbox", f"u1:{r.json()['id']}")); assert set(row.value) == {"e", "at"}                    # no sender, no chat
    assert client.get("/sealed-sender/inbox", headers=riya).json()["items"] == []                                      # only the recipient's
    items = client.get("/sealed-sender/inbox", headers=a1).json()["items"]; assert [i["envelope"] for i in items] == [ENV]
    assert client.delete(f"/sealed-sender/inbox/{items[0]['id']}", headers=a1).status_code == 200
    assert client.get("/sealed-sender/inbox", headers=a1).json()["items"] == []

def test_share_access_key_sealed_and_not_to_blocked(client, riya, admin):
    a1 = u(client, "u1"); set_features(client, admin, sealedSender=True)
    enc = {"v": 2, "nonce": base64.b64encode(b"n" * 24).decode(), "boxes": {key(2): base64.b64encode(b"d" * 40).decode()}, "senderKey": key(1)}
    assert client.post("/sealed-sender/share/u1", headers=riya, json={"enc": {"v": 2}}).status_code == 400            # must be sealed
    assert client.post("/sealed-sender/share/usr_riya", headers=riya, json={"enc": enc}).status_code == 404          # not to myself
    assert client.post("/sealed-sender/share/u1", headers=riya, json={"enc": enc}).status_code == 200
    got = client.get("/sealed-sender/shared", headers=a1).json()["items"]; assert got == [{"from": "usr_riya", "enc": enc}]
    assert client.get("/sealed-sender/shared", headers=riya).json()["items"] == []
