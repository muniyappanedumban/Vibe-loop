"""Sealed view-once (features.sealedViewOnce, OFF): an encrypted 1:1 message that opens once; the receiver's "opened" ack deletes the ciphertext and its encrypted files."""
from app import models as M
from app.db import SessionLocal
from tests.test_v6 import u, set_features
from tests.test_v4 import upload
from tests.test_e2ee_media import setup, SEALED

def send(client, h, enc, **kw): return client.post("/conv/cv_u1/messages", headers=h, json={"enc": enc, "viewOnce": True, **kw})

def test_off_is_refused(client, riya, admin):
    a1, enc = setup(client, riya, admin)
    r = send(client, riya, enc); assert r.status_code == 403
    with SessionLocal() as db: assert db.query(M.ChatMsg).filter(M.ChatMsg.conv_id == "cv_u1", M.ChatMsg.kind == "viewonce").count() == 0

def test_only_the_receiver_acks_once_and_it_is_gone(client, riya, admin):
    a1, enc = setup(client, riya, admin); set_features(client, admin, sealedViewOnce=True, e2eeMedia=True)
    f = upload(client, riya, "p.vlenc", SEALED)
    assert send(client, riya, enc, viewLimit=3).status_code == 400            # opens once, no peek options
    m = send(client, riya, enc, encFiles=[f["url"]]); assert m.status_code == 200, m.text
    mid = m.json()["id"]; assert m.json()["kind"] == "viewonce" and m.json()["sealedOnce"] and m.json()["enc"]["files"] == [f["url"]]
    got = next(x for x in client.get("/conv/cv_u1/messages", headers=a1).json() if x["id"] == mid)
    assert got["enc"] and got["sealedOnce"] and not got["opened"]
    assert client.post(f"/messages/{mid}/forward", headers=a1, json={"convId": "cv_weekend"}).status_code == 409
    assert client.post(f"/messages/{mid}/open", headers=riya).status_code == 400          # the sender can't ack
    stranger = u(client, "u2"); assert client.post(f"/messages/{mid}/open", headers=stranger).status_code in (403, 404)
    assert client.get(f["url"], headers=a1).status_code == 200
    r = client.post(f"/messages/{mid}/open", headers=a1); assert r.status_code == 200, r.text
    assert r.json()["enc"] is None and r.json()["opened"] and r.json()["sealedOnce"] and r.json()["text"] == ""
    assert client.post(f"/messages/{mid}/open", headers=a1).status_code == 409              # a second open
    with SessionLocal() as db:
        row = db.get(M.ChatMsg, mid); assert row.enc is None and row.opened_by == ["u1"] and not row.deleted   # the tombstone
        assert db.get(M.MediaFile, f["url"].split("/")[-1].split(".")[0]).scan_status == "blocked"
        assert db.query(M.MediaGrant).filter(M.MediaGrant.media_id == f["url"].split("/")[-1].split(".")[0]).count() == 0
    for h in (a1, riya): assert client.get(f["url"], headers=h).status_code in (403, 404, 410)
    mine = next(x for x in client.get("/conv/cv_u1/messages", headers=riya).json() if x["id"] == mid)
    assert mine["enc"] is None and mine["opened"]
    # a report still works: the reporter's phone sends what it opened as its own private upload
    ev = upload(client, a1, "seen.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 64)
    rep = client.post("/speakup", headers=a1, json={"category": "harassment", "targetType": "message", "targetId": mid, "details": "Reported message: x", "evidence": [ev["url"]]})
    assert rep.status_code in (200, 201), rep.text

def test_groups_and_peek_refused(client, riya, admin):
    a1, enc = setup(client, riya, admin); set_features(client, admin, sealedViewOnce=True)
    assert client.post("/conv/cv_weekend/messages", headers=riya, json={"enc": enc, "viewOnce": True}).status_code in (403, 409)
    assert send(client, riya, enc, viewForSec=3600).status_code == 400
    assert send(client, riya, enc, sendAt=10**13).status_code == 400

def test_block_stops_it(client, riya, admin):
    a1, enc = setup(client, riya, admin); set_features(client, admin, sealedViewOnce=True)
    with SessionLocal() as db: db.add(M.Edge(user_id="u1", kind="block", target="usr_riya")); db.commit()
    assert send(client, riya, enc).status_code == 403

def test_not_exported_and_erased_with_the_sender(client, riya, admin):
    a1, enc = setup(client, riya, admin); set_features(client, admin, sealedViewOnce=True)
    mid = send(client, riya, enc).json()["id"]
    plain = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "only once", "viewOnce": True}).json()["id"]
    for h in (riya, a1):
        ex = client.get("/me/hush-export", headers=h); assert ex.status_code == 200, ex.text
        ids = {m.get("text") for c in ex.json()["conversations"] for m in c["messages"] if m["kind"] == "viewonce"}
        assert not ids and "only once" not in ex.text
    from app.routes_trust import purge_user
    with SessionLocal() as db: purge_user(db, db.get(M.User, "usr_riya"), "test"); db.commit()
    with SessionLocal() as db:
        for i in (mid, plain): row = db.get(M.ChatMsg, i); assert row.deleted and row.enc is None and row.text == ""
        assert db.get(M.ChatMsg, "cm_a2") is not None and not db.get(M.ChatMsg, "cm_a2").deleted      # ordinary messages stay for the other person
