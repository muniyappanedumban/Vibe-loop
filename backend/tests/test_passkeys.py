"""A11 passkeys (features.passkeys, OFF): a software passkey signs what a phone would."""
import hashlib, json
import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from app import models as M, passkeys as P
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login

RP, ORIGIN, RIYA = "example.test", "https://example.test", "usr_riya"

@pytest.fixture()
def on(client, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "passkeys", True); cache.clear()
    monkeypatch.setenv("PASSKEY_RP_ID", RP); monkeypatch.setenv("PASSKEY_ORIGINS", ORIGIN + ",android:apk-key-hash:x"); yield; cache.clear()

def enc(v) -> bytes:
    def head(k, n): return bytes([k << 5 | n]) if n < 24 else bytes([k << 5 | 24, n]) if n < 256 else bytes([k << 5 | 25]) + n.to_bytes(2, "big")
    if isinstance(v, int): return head(0, v) if v >= 0 else head(1, -1 - v)
    if isinstance(v, bytes): return head(2, len(v)) + v
    if isinstance(v, str): return head(3, len(v)) + v.encode()
    return head(5, len(v)) + b"".join(enc(k) + enc(x) for k, x in v.items())

class Phone:
    def __init__(self, uid=RIYA): self.key = ec.generate_private_key(ec.SECP256R1()); self.cid = hashlib.sha256(str(id(self)).encode()).digest(); self.uid = uid; self.n = 0
    def client(self, kind, ch, origin=ORIGIN, **kw): return json.dumps({"type": kind, "challenge": ch, "origin": origin, **kw}).encode()
    def data(self, flags, rp=RP): return hashlib.sha256(rp.encode()).digest() + bytes([flags]) + self.n.to_bytes(4, "big")
    def create(self, ch, flags=69, **kw):
        pub = self.key.public_key().public_numbers(); cose = {1: 2, 3: -7, -1: 1, -2: pub.x.to_bytes(32, "big"), -3: pub.y.to_bytes(32, "big")}
        d = self.data(flags) + b"\0" * 16 + len(self.cid).to_bytes(2, "big") + self.cid + enc(cose)
        return {"name": "My phone", "clientDataJSON": P.b64(self.client("webauthn.create", ch, **kw)), "attestationObject": P.b64(enc({"fmt": "none", "attStmt": {}, "authData": d}))}
    def get(self, ch, flags=5, rp=RP, **kw):
        c, d = self.client(kw.pop("kind", "webauthn.get"), ch, **kw), self.data(flags, rp)
        return {"id": P.b64(self.cid), "userHandle": P.b64(self.uid.encode()), "clientDataJSON": P.b64(c), "authenticatorData": P.b64(d),
                "signature": P.b64(self.key.sign(d + hashlib.sha256(c).digest(), ec.ECDSA(hashes.SHA256())))}

def add(client, h, phone=None, **kw):
    phone = phone or Phone(); r = client.post("/me/passkeys/begin", headers=h); assert r.status_code == 200, r.text
    return phone, client.post("/me/passkeys", headers=h, json=phone.create(r.json()["challenge"], **kw))
def ask(client): return client.post("/auth/passkey/begin").json()["challenge"]
def enter(client, body): return client.post("/auth/passkey/finish", json=body)

def test_off_or_not_set_up(client, riya, on, monkeypatch):
    monkeypatch.delenv("PASSKEY_RP_ID"); assert client.post("/auth/passkey/begin").status_code == 503
    monkeypatch.setenv("PASSKEY_RP_ID", RP); monkeypatch.setitem(BASE["features"], "passkeys", False); cache.clear()
    assert client.post("/auth/passkey/begin").status_code == 503 and client.post("/me/passkeys/begin", headers=riya).status_code == 503

def test_add_sign_in_and_remove(client, riya, on):
    ph, r = add(client, riya); assert r.status_code == 200, r.text
    with SessionLocal() as db: assert db.query(M.Notice).filter_by(user_id=RIYA, title="A passkey was added to your account").count() == 1
    r = enter(client, ph.get(ask(client))); assert r.status_code == 200, r.text
    h = {"Authorization": "Bearer " + r.json()["token"]}; assert client.get("/me", headers=h).json()["id"] == RIYA
    it = client.get("/me/passkeys", headers=h).json()["items"]; assert len(it) == 1 and it[0]["lastUsedAt"] and set(it[0]) == {"id", "name", "at", "lastUsedAt"}
    assert client.delete(f"/me/passkeys/{it[0]['id']}", headers=h).status_code == 200 and enter(client, ph.get(ask(client))).status_code == 401
    with SessionLocal() as db: assert db.query(M.Notice).filter_by(user_id=RIYA, title="A passkey was removed from your account").count() == 1

def test_one_answer_works_once(client, riya, on):
    ph, _ = add(client, riya); b = ph.get(ask(client)); assert enter(client, b).status_code == 200 and enter(client, b).status_code == 401
    c = client.post("/me/passkeys/begin", headers=riya).json()["challenge"]; assert client.post("/me/passkeys", headers=riya, json=Phone().create(c)).status_code == 200
    assert client.post("/me/passkeys", headers=riya, json=Phone().create(c)).status_code == 400

@pytest.mark.parametrize("kw", [{"flags": 1}, {"flags": 4}, {"rp": "evil.test"}, {"origin": "https://evil.test"}, {"crossOrigin": True}, {"kind": "webauthn.create"}])
def test_what_is_refused(client, riya, on, kw):
    ph, _ = add(client, riya); assert enter(client, ph.get(ask(client), **kw)).status_code == 401 and enter(client, ph.get(ask(client))).status_code == 200

def test_somebody_elses_key_challenge_or_name(client, riya, on):
    ph, _ = add(client, riya); thief = Phone(); thief.cid = ph.cid; assert enter(client, thief.get(ask(client))).status_code == 401
    assert enter(client, ph.get(P.b64(b"x" * 40))).status_code == 401 and enter(client, ph.get(P.challenge("add:" + RIYA))).status_code == 401
    for uid in ("u1", "nobody", "a\0b", ""): ph.uid = uid; assert enter(client, ph.get(ask(client))).status_code == 401
    assert client.post("/me/passkeys", headers=login(client, "u1@demo.vibeloop.app"), json=Phone().create(P.challenge("add:" + RIYA))).status_code == 400

def test_too_late(client, riya, on, monkeypatch):
    ph, _ = add(client, riya); monkeypatch.setattr(P, "TTL", -1); assert enter(client, ph.get(ask(client))).status_code == 401

def test_a_copied_passkey_shows_by_its_counter(client, riya, on):
    ph = Phone(); ph.n = 5; add(client, riya, ph); ph.n = 6; assert enter(client, ph.get(ask(client))).status_code == 200
    assert enter(client, ph.get(ask(client))).status_code == 401; ph.n = 7; assert enter(client, ph.get(ask(client))).status_code == 200

def test_signing_out_everywhere_ends_every_passkey(client, riya, on):
    """Also a stranger's: what a recovery, a theft report and a suspension do to the account ends them too."""
    ph, _ = add(client, riya); assert client.post("/auth/logout-all", headers=riya).status_code == 200
    assert enter(client, ph.get(ask(client))).status_code == 401 and client.get("/me/passkeys", headers=login(client, "riya@vibeloop.app")).json()["items"] == []

def test_an_old_sign_in_cannot_add_one(client, riya, on, monkeypatch):
    from app import stepup
    monkeypatch.setattr(stepup, "fresh", lambda a: False); r = client.post("/me/passkeys/begin", headers=riya); assert r.status_code == 401 and r.json()["detail"]["scope"] == "passkey"
    with SessionLocal() as db: u = db.get(M.User, RIYA); import time; tok = stepup._token(RIYA, u.token_version or 0, "passkey", int(time.time()) + 60); other = stepup._token(RIYA, u.token_version or 0, "export", int(time.time()) + 60)
    assert client.post("/me/passkeys/begin", headers={**riya, "X-Step-Up": other}).status_code == 401 and client.post("/me/passkeys/begin", headers={**riya, "X-Step-Up": tok}).status_code == 200

def test_two_step_still_asks_and_a_suspended_person_stays_out(client, riya, on, monkeypatch):
    from app import routes_security as RS
    ph, _ = add(client, riya); monkeypatch.setattr(RS, "mfa_on", lambda db, u: True)
    r = enter(client, ph.get(ask(client))).json(); assert r.get("mfaRequired") and "token" not in r
    with SessionLocal() as db: db.get(M.User, RIYA).suspended = True; db.commit()
    assert enter(client, ph.get(ask(client))).status_code == 403

def test_erased_with_the_account(client):
    from app import erase_extra as E
    assert P.NS in E.BY_PERSON

@pytest.mark.parametrize("junk", [b"", b"\xff", b"\x9f", b"\x5b" + b"\xff" * 8, b"\x81" * 50, b"\xa1\x80\x01", b"\x19\x01"])
def test_junk_is_refused_quietly(client, riya, on, junk):
    c = client.post("/me/passkeys/begin", headers=riya).json()["challenge"]
    assert client.post("/me/passkeys", headers=riya, json={**Phone().create(c), "attestationObject": P.b64(junk)}).status_code == 400
