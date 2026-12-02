"""#54 Sealed key directory: upload, query limited to chat peers, atomic one-time key claim + fallback, idempotent
to-device relay with ack, device-list changes, revoke removes keys, switch off by default. No crypto on the server."""
from app import models as M
from app.db import SessionLocal

def on(c, admin): assert c.put("/admin/config/base", headers=admin, json={"features": {"sealed": True}}).status_code == 200

def sid_of(c, h): return c.get("/me/sessions", headers=h).json()
def login(c, email):
    from app import seed
    r = c.post("/auth/login", json={"email": email, "password": seed.DEMO_PASSWORD}); assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}

def dev_id(h):
    import jwt; return jwt.decode(h["Authorization"][7:], options={"verify_signature": False})["sid"]

def keys(uid, dev, tag):
    return {"user_id": f"@{uid}:vibeloop", "device_id": dev, "algorithms": ["m.olm.v1.curve25519-aes-sha2"], "keys": {f"curve25519:{dev}": f"C{tag}", f"ed25519:{dev}": f"E{tag}"}, "signatures": {}}

def test_switch_off(client, riya):
    assert client.post("/e2ee/keys/upload", json={}, headers=riya).status_code == 403

def test_directory_flow(client, admin):
    on(client, admin)
    a = login(client, "riya@vibeloop.app"); b = login(client, "admin@vibeloop.app")   # seeded users share chats? ensure a conversation below
    da, db_ = dev_id(a), dev_id(b)
    r = client.post("/conv", json={"members": ["usr_admin"], "group": False}, headers=a); assert r.status_code in (200, 201), r.text
    assert client.post("/e2ee/keys/upload", json={"one_time_keys": {"signed_curve25519:1": {"key": "x"}}}, headers=a).status_code == 400   # device keys first
    assert client.post("/e2ee/keys/upload", json={"device_keys": keys("usr_other", da, 1)}, headers=a).status_code == 400              # wrong user
    up = client.post("/e2ee/keys/upload", json={"device_keys": keys("usr_riya", da, 1), "one_time_keys": {"signed_curve25519:1": {"key": "k1"}, "signed_curve25519:2": {"key": "k2"}},
                                                "fallback_keys": {"signed_curve25519:F": {"key": "fb", "fallback": True}}}, headers=a).json()
    assert up["one_time_key_counts"] == {"signed_curve25519": 2}
    assert client.post("/e2ee/keys/upload", json={"device_keys": keys("usr_riya", da, 9)}, headers=a).status_code == 409                 # identity keys can't change
    client.post("/e2ee/keys/upload", json={"device_keys": keys("usr_admin", db_, 2)}, headers=b)
    q = client.post("/e2ee/keys/query", json={"device_keys": {"@usr_riya:vibeloop": [], "@usr_stranger:vibeloop": []}}, headers=b).json()
    assert list(q["device_keys"]["@usr_riya:vibeloop"]) == [da] and "@usr_stranger:vibeloop" not in q["device_keys"]
    got = [client.post("/e2ee/keys/claim", json={"one_time_keys": {"@usr_riya:vibeloop": {da: "signed_curve25519"}}}, headers=b).json()["one_time_keys"]["@usr_riya:vibeloop"][da] for _ in range(3)]
    assert [list(g)[0] for g in got] == ["signed_curve25519:1", "signed_curve25519:2", "signed_curve25519:F"]   # one-time keys used once, then the fallback
    msg = {"messages": {"@usr_riya:vibeloop": {da: {"algorithm": "m.olm.v1.curve25519-aes-sha2", "ciphertext": {"Ca": {"type": 0, "body": "opaque"}}}}}}
    assert client.put("/e2ee/sendToDevice/m.room.encrypted/t1", json=msg, headers=b).json()["queued"] == 1
    assert client.put("/e2ee/sendToDevice/m.room.encrypted/t1", json=msg, headers=b).json()["queued"] == 0     # same txn: not duplicated
    s = client.get("/e2ee/sync", headers=a).json()
    assert len(s["to_device"]) == 1 and s["to_device"][0]["sender"] == "@usr_admin:vibeloop" and s["to_device"][0]["content"]["ciphertext"]["Ca"]["body"] == "opaque"
    assert client.get(f"/e2ee/sync?since={s['next']}", headers=a).json()["to_device"] == []                  # acknowledged and deleted
    assert "@usr_admin:vibeloop" in client.get("/e2ee/sync", headers=a).json()["device_lists"]["changed"]
    assert client.delete(f"/me/sessions/{da}", headers=b).status_code == 404                                  # not admin's session
    other = login(client, "riya@vibeloop.app")
    assert client.delete(f"/me/sessions/{da}", headers=other).status_code == 200                              # revoke riya's first device
    q2 = client.post("/e2ee/keys/query", json={"device_keys": {"@usr_riya:vibeloop": []}}, headers=b).json()
    assert da not in q2["device_keys"].get("@usr_riya:vibeloop", {})


def test_sealed_chat_messages_are_opaque(client, admin):
    """v3 messages carry only the device-made Megolm content; the server stores and returns it untouched, never text."""
    a = login(client, "riya@vibeloop.app")
    cid = client.post("/conv", json={"members": ["usr_admin"], "group": False}, headers=a).json()["id"]
    sealed = {"algorithm": "m.megolm.v1.aes-sha2", "ciphertext": "AwgAEnABx9k" * 4, "session_id": "sessionABCDEFGH", "sender_key": "sk", "device_id": "dev"}
    assert client.post(f"/conv/{cid}/messages", json={"sealed": sealed}, headers=a).status_code == 403            # switch off
    on(client, admin)
    assert client.post(f"/conv/{cid}/messages", json={"sealed": sealed, "text": "leak"}, headers=a).status_code == 400   # no plaintext alongside
    assert client.post(f"/conv/{cid}/messages", json={"sealed": {**sealed, "algorithm": "m.olm.v1.curve25519-aes-sha2"}}, headers=a).status_code == 422
    m = client.post(f"/conv/{cid}/messages", json={"sealed": sealed}, headers=a).json()
    assert m["enc"] == {"v": 3, "megolm": sealed} and m.get("text") in (None, "", "[encrypted]")
    msgs = client.get(f"/conv/{cid}/messages", headers=login(client, "admin@vibeloop.app")).json()
    got = [x for x in (msgs if isinstance(msgs, list) else msgs.get("messages", [])) if x["id"] == m["id"]][0]
    assert got["enc"]["megolm"]["ciphertext"] == sealed["ciphertext"]


def test_review_fixes_cursor_claim_limit_dead_devices(client, admin):
    """Security review of #293: (1) device-list changes use their own cursor, so a new device made AFTER some to-device
    traffic is still reported; (2) one person can't drain another device's one-time keys; (3) a device whose sign-in
    was revoked, or whose owner is suspended, is gone from query/claim/send without anyone calling forget_device."""
    from app.ratelimit import limiter; limiter.reset()
    on(client, admin)
    a = login(client, "riya@vibeloop.app"); b = login(client, "admin@vibeloop.app"); da, db_ = dev_id(a), dev_id(b)
    client.post("/conv", json={"members": ["usr_admin"], "group": False}, headers=a)
    client.post("/e2ee/keys/upload", json={"device_keys": keys("usr_riya", da, 1), "one_time_keys": {f"signed_curve25519:{i}": {"key": f"k{i}"} for i in range(12)}}, headers=a)
    client.post("/e2ee/keys/upload", json={"device_keys": keys("usr_admin", db_, 2)}, headers=b)
    for t in range(3):   # lots of to-device traffic pushes the to-device ids far ahead of the device-change ids
        client.put(f"/e2ee/sendToDevice/m.x/r{t}", json={"messages": {"@usr_riya:vibeloop": {da: {"n": t}}}}, headers=b)
    cur = client.get("/e2ee/sync", headers=a).json()["next"]; assert "." in cur
    cur = client.get(f"/e2ee/sync?since={cur}", headers=a).json()["next"]
    b2 = login(client, "admin@vibeloop.app"); d2 = dev_id(b2)
    client.post("/e2ee/keys/upload", json={"device_keys": keys("usr_admin", d2, 3)}, headers=b2)       # admin adds a device later
    assert "@usr_admin:vibeloop" in client.get(f"/e2ee/sync?since={cur}", headers=a).json()["device_lists"]["changed"]
    assert client.get("/e2ee/sync?since=bad.x", headers=a).status_code == 400
    got = [client.post("/e2ee/keys/claim", json={"one_time_keys": {"@usr_riya:vibeloop": {da: "signed_curve25519"}}}, headers=b).json()["one_time_keys"] for _ in range(8)]
    assert sum(1 for g in got if g) == 5                                                                # capped per claimer+device
    # suspended owner: their device disappears from query and gets nothing sent
    with SessionLocal() as db: db.get(M.User, "usr_riya").suspended = True; db.commit()
    assert client.post("/e2ee/keys/query", json={"device_keys": {"@usr_riya:vibeloop": []}}, headers=b).json()["device_keys"]["@usr_riya:vibeloop"] == {}
    assert client.put("/e2ee/sendToDevice/m.x/r9", json={"messages": {"@usr_riya:vibeloop": {da: {"n": 9}}}}, headers=b).json()["queued"] == 0
    with SessionLocal() as db: db.get(M.User, "usr_riya").suspended = False; db.commit()


def test_multi_device_cap_and_fan_out(client, admin):
    """Multi-device: each sign-in is its own keyed device, up to limits.maxDevices; signing one out frees its place."""
    assert client.put("/admin/config/base", headers=admin, json={"features": {"sealed": True}, "limits": {"maxDevices": 2}}).status_code == 200
    hs = [login(client, "riya@vibeloop.app") for _ in range(3)]
    for i, h in enumerate(hs[:2]):
        assert client.post("/e2ee/keys/upload", json={"device_keys": keys("usr_riya", dev_id(h), i)}, headers=h).status_code == 200
    assert client.post("/e2ee/keys/upload", json={"device_keys": keys("usr_riya", dev_id(hs[2]), 2)}, headers=hs[2]).status_code == 409
    b = login(client, "admin@vibeloop.app"); client.post("/conv", json={"members": ["usr_admin"], "group": False}, headers=hs[0])
    q = client.post("/e2ee/keys/query", json={"device_keys": {"@usr_riya:vibeloop": []}}, headers=b).json()["device_keys"]["@usr_riya:vibeloop"]
    assert set(q) == {dev_id(hs[0]), dev_id(hs[1])}                       # a sender sees every device to fan out to
    assert client.delete(f"/me/sessions/{dev_id(hs[1])}", headers=hs[0]).status_code == 200
    assert client.post("/e2ee/keys/upload", json={"device_keys": keys("usr_riya", dev_id(hs[2]), 2)}, headers=hs[2]).status_code == 200


def test_multi_device_cap_two_sign_ins_at_once(client, admin):
    """PG only (row locks): one keyed device, cap 2, two new sign-ins upload at the same moment -> exactly one gets the place.
    Each is held inside the count (a slowed _live) so that without the user-row lock both would see 1 device and both insert."""
    import threading, time, pytest
    from app import routes_sealed as RS
    from app.db import engine
    if engine.dialect.name != "postgresql": pytest.skip("row locks need Postgres")
    assert client.put("/admin/config/base", headers=admin, json={"features": {"sealed": True}, "limits": {"maxDevices": 2}}).status_code == 200
    first, h1, h2 = (login(client, "riya@vibeloop.app") for _ in range(3))
    assert client.post("/e2ee/keys/upload", json={"device_keys": keys("usr_riya", dev_id(first), 0)}, headers=first).status_code == 200
    real, gate, codes, errs = RS._live, threading.Barrier(2), [], []
    def slow(db, uid, dev): r = real(db, uid, dev); time.sleep(0.5); return r
    def go(h, tag):
        from fastapi import HTTPException
        try: db = SessionLocal(); u = db.get(M.User, "usr_riya")
        except BaseException as e: errs.append("setup " + repr(e)); gate.abort(); return
        with db:
            try: gate.wait(10)
            except BaseException as e: errs.append("barrier " + repr(e)); return
            try: RS.upload(RS.UploadIn(device_keys=keys("usr_riya", dev_id(h), tag)), u, dev_id(h), db); codes.append(200)
            except HTTPException as e: codes.append(e.status_code)
            except BaseException: import traceback; errs.append(traceback.format_exc()); db.rollback()
    RS._live = slow
    try:
        ts = [threading.Thread(target=go, args=(h, i)) for h, i in ((h1, 1), (h2, 2))]; [t.start() for t in ts]; [t.join(30) for t in ts]
    finally: RS._live = real
    assert not errs, errs
    assert sorted(codes) == [200, 409], codes
    with SessionLocal() as db: assert db.query(RS.SealedDevice).filter_by(user_id="usr_riya").count() == 2
