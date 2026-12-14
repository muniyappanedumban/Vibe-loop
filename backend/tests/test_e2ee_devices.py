"""R164 linked devices (features.e2eeDeviceCheck, OFF): a new device of a person reads encrypted chats only after a trusted one of theirs signed its key."""
import base64, time
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from app import models as M
from app.db import SessionLocal
from app.config_resolver import BASE
from app.cache import cache
from tests.test_e2ee_ready import phone, put, on, send, key, RIYA, U1


@pytest.fixture()
def check(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "e2eeDeviceCheck", True); cache.clear(); yield; cache.clear()


def pub(k): return base64.b64encode(k.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)).decode()
def sig(k, uid, dev, n): return base64.b64encode(k.sign(f"vibeloop-vouch:v1:{uid}:{dev}:{key(n)}".encode())).decode()


def test_off_as_before(client):
    a, b, b2 = phone(client, RIYA, "dev-a"), phone(client, U1, "dev-b"), phone(client, U1, "dev-b2"); put(client, a, 1); put(client, b, 2); put(client, b2, 3)
    assert send(client, a, 1, 1, 2, 3) == 200 and client.put("/keys/sign", headers=b, json={"signKey": key(9)}).status_code == 404


def test_a_new_device_reads_once_confirmed(client, check):
    a, b = phone(client, RIYA, "dev-a"), phone(client, U1, "dev-b"); put(client, a, 1); put(client, b, 2)
    time.sleep(0.01); b2 = phone(client, U1, "dev-b2"); put(client, b2, 3)
    assert on(client, a) is True                                       # the waiting phone doesn't stop the chat being encrypted
    assert send(client, a, 1, 1, 2, 3) == 409 and send(client, a, 1, 1, 2) == 200      # nothing is sealed to it before
    kb, kb2 = Ed25519PrivateKey.generate(), Ed25519PrivateKey.generate()
    assert client.put("/keys/sign", headers=b, json={"signKey": pub(kb)}).status_code == 200 and client.put("/keys/sign", headers=b2, json={"signKey": pub(kb2)}).status_code == 200
    assert client.post("/keys/dev-b/vouch", headers=b2, json={"by": "dev-b2", "sig": sig(kb2, "u1", "dev-b", 2)}).status_code == 403    # the new one can't vouch for anybody
    assert client.post("/keys/dev-b2/vouch", headers=b, json={"by": "dev-b", "sig": sig(kb, "u1", "dev-b2", 4)}).status_code == 400   # signed for another key
    assert client.post("/keys/dev-b2/vouch", headers=b, json={"by": "dev-b", "sig": sig(kb, "u1", "dev-b2", 3)}).json()["trusted"] is True
    assert send(client, a, 1, 1, 2) == 409 and send(client, a, 1, 1, 2, 3) == 200    # now it is one of the readers
    keys = {x["deviceId"]: x["trusted"] for x in client.get("/users/u1/keys", headers=a).json()}; assert keys == {"dev-b": True, "dev-b2": True}
    put(client, b2, 5); assert send(client, a, 1, 1, 2, 5) == 409                      # a replaced key needs a new confirmation
    assert client.request("DELETE", "/keys/dev-b2/vouch", headers=b).status_code == 200


def test_the_root_doesnt_move_when_it_is_signed_out(client, check):
    """vibeloop7: signing the first device out must not make the next one trusted without a confirmation."""
    a = phone(client, RIYA, "dev-a"); b = phone(client, U1, "dev-b"); put(client, a, 1); put(client, b, 2)
    time.sleep(0.01); b2 = phone(client, U1, "dev-b2"); put(client, b2, 3)
    sid = next(s["id"] for s in client.get("/me/sessions", headers=b2).json()["items"] if not s["current"] and s["device"] != "x")
    from app.e2ee_ready import signed_out
    with SessionLocal() as db:
        ids = [s.id for s in db.query(M.AuthSession).filter_by(user_id="u1", device_id="dev-b")]
        from app.session_end import end; end(db, "u1", ids); signed_out(db, "u1", ids); db.commit()
    assert send(client, a, 1, 1, 3) == 409                                 # dev-b2 is still waiting for a confirmation
    with SessionLocal() as db: assert db.get(M.KV, ("e2eeroot", "u1")).value["device"] == "dev-b"
    with SessionLocal() as db:                                             # a week later the lost phone no longer holds the account back (no lock-out)
        for x in db.query(M.AuthSession).filter_by(user_id="u1", device_id="dev-b"): x.revoked_at -= 8 * 86_400_000
        db.commit()
    assert send(client, a, 1, 1, 3) == 200


def test_a_reinstalled_root_phone_starts_again(client, check):
    """vibeloop7 FIX 2: the only phone gets a new key (reinstalled): the person is reachable again, and the new root is written down as a reset."""
    a, b = phone(client, RIYA, "dev-a"), phone(client, U1, "dev-b"); put(client, a, 1); put(client, b, 2)
    assert send(client, a, 1, 1, 2) == 200
    put(client, b, 7)                                                          # same device, new key: the old confirmation of the root doesn't fit
    assert send(client, a, 1, 1, 7) == 200
    with SessionLocal() as db: v = db.get(M.KV, ("e2eeroot", "u1")).value; assert v["device"] == "dev-b" and v["pk"] == key(7) and v.get("rootReset")
