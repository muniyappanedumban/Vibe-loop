"""No encrypted message that one of the signed-in phones can't open (app/e2ee_ready.py)."""
import base64
from app import models as M
from app.db import SessionLocal
from app.e2ee_ready import STARTING_MS
from tests.conftest import login
from app import seed

def key(n): return base64.b64encode(bytes([n]) * 32).decode()
def phone(c, email, dev, old=True):
    r = c.post("/auth/login", json={"email": email, "password": seed.DEMO_PASSWORD}, headers={"x-device-id": dev}); assert r.status_code == 200, r.text
    if old:
        with SessionLocal() as db:
            for s in db.query(M.AuthSession).filter_by(device_id=dev): s.created_at -= STARTING_MS + 1000
            db.commit()
    return {"Authorization": f"Bearer {r.json()['token']}", "x-device-id": dev}
def put(c, h, n, dev=None): r = c.put("/keys", headers=h, json={"publicKey": key(n), "deviceId": dev or h["x-device-id"]}); assert r.status_code == 200, r.text
def on(c, h): return next(x for x in c.get("/conv", headers=h).json() if x["id"] == "cv_u1")["e2ee"]
def send(c, h, frm, *to):
    bx = base64.b64encode(b"c" * 40).decode()
    return c.post("/conv/cv_u1/messages", headers=h, json={"enc": {"v": 2, "nonce": base64.b64encode(b"n" * 24).decode(), "boxes": {key(k): bx for k in to}, "senderKey": key(frm)}}).status_code

RIYA, U1 = "riya@vibeloop.app", "u1@demo.vibeloop.app"

def test_a_phone_without_a_key_keeps_the_chat_readable(client):
    a, b = phone(client, RIYA, "dev-a"), phone(client, U1, "dev-b"); put(client, a, 1)
    assert on(client, a) is False                                    # the other one has the old app
    put(client, b, 2); assert on(client, a) is True and send(client, a, 1, 1, 2) == 200
    old = phone(client, U1, "dev-old"); assert on(client, a) is False and send(client, a, 1, 1, 2) == 409      # a second phone with the old app: nothing it couldn't open
    assert client.post("/conv/cv_u1/messages", headers=old, json={"text": "hi"}).status_code == 200             # and it can write
    sid = next(s["id"] for s in client.get("/me/sessions", headers=b).json()["items"] if not s["current"])
    assert client.delete(f"/me/sessions/{sid}", headers=b).status_code == 200 and on(client, a) is True

def test_a_message_has_a_box_for_every_phone(client):
    a, b, b2 = phone(client, RIYA, "dev-a"), phone(client, U1, "dev-b"), phone(client, U1, "dev-b2"); put(client, a, 1); put(client, b, 2); put(client, b2, 3)
    assert send(client, a, 1, 1, 2) == 409 and send(client, a, 1, 1, 2, 3) == 200
    assert send(client, b, 2, 1, 2) == 409                           # one's own second phone as well

def test_a_phone_that_signed_in_a_moment_ago_is_still_publishing(client):
    a, b = phone(client, RIYA, "dev-a"), phone(client, U1, "dev-b"); put(client, a, 1); put(client, b, 2); phone(client, U1, "dev-new", old=False); assert on(client, a) is True

def test_one_phone_one_key_and_a_lost_one_makes_room(client):
    b = phone(client, U1, "dev-b")
    with SessionLocal() as db: db.add(M.DeviceKey(user_id="u1", device_id="android-u1", public_key=key(2))); db.commit()      # the earlier name, shared by all of a person's Android phones
    put(client, b, 2, "dev-lost-id")                                 # the sign-in's id counts, not the app's copy
    ids = lambda: {k["deviceId"] for k in client.get("/users/u1/keys", headers=b).json()}
    assert ids() == {"dev-b"}
    with SessionLocal() as db: db.add_all([M.DeviceKey(user_id="u1", device_id=f"dev-lost{i}", public_key=key(10 + i), at=i) for i in range(4)]); db.commit()
    c = phone(client, U1, "dev-c"); put(client, c, 3); assert ids() == {"dev-b", "dev-c", "dev-lost1", "dev-lost2", "dev-lost3"}

def test_a_phone_signed_out_from_another_one_reads_nothing_new(client):
    a, b, lost = phone(client, RIYA, "dev-a"), phone(client, U1, "dev-b"), phone(client, U1, "dev-lost"); put(client, a, 1); put(client, b, 2); put(client, lost, 3)
    assert client.post("/me/sessions/revoke-others", headers=b).status_code == 200
    ks = {k["deviceId"]: k["publicKey"] for k in client.get("/users/u1/keys", headers=a).json()}; assert ks == {"dev-b": key(2), "out-dev-lost": key(3)}      # its earlier messages can still be checked
    assert on(client, a) is True and send(client, a, 1, 1, 2) == 200
    again = phone(client, U1, "dev-lost"); put(client, again, 3); assert send(client, a, 1, 1, 2) == 409 and send(client, a, 1, 1, 2, 3) == 200
