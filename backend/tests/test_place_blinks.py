"""L1327 City Blinks (features.placeBlinks, OFF): live Blinks for everyone at one place name; tray rules per viewer; never under-18s."""
from app import models as M
from app.db import SessionLocal
from tests.test_trust_safety import cfg

def blink(uid: str, place: str, close: bool = False, sid: str | None = None) -> str:
    with SessionLocal() as db:
        s = M.Spark(id=sid or M.nid("s"), author_id=uid, hue=10, text="at the market", place=place, close=close, at=M.now_ms()); db.add(s); db.commit(); return s.id

def age(uid: str, birth: str | None, teen: bool):
    with SessionLocal() as db: x = db.get(M.User, uid); x.profile = {**(x.profile or {}), "birthDate": birth, "teen": teen}; db.commit()

def items(client, h, name="Jayanagar, Bengaluru Urban"):
    r = client.get("/sparks/place", headers=h, params={"name": name}); assert r.status_code == 200, r.text; return [x["id"] for x in r.json()["items"]]

def test_off_by_default(client, riya):
    assert client.get("/sparks/place", headers=riya, params={"name": "Jayanagar"}).status_code == 404

def test_everyone_blinks_at_the_place_only(client, admin, riya):
    cfg(client, admin, {"features": {"placeBlinks": True}})
    age("u1", "1990-01-01", False); age("u2", "2012-01-01", True)
    a = blink("u1", "Jayanagar, Bengaluru Urban"); c = blink("u1", "Jayanagar, Bengaluru Urban", close=True)
    t = blink("u2", "Jayanagar, Bengaluru Urban"); other = blink("u1", "Mylapore, Chennai")
    got = items(client, riya)
    assert a in got and c not in got and t not in got and other not in got      # close friends' and under-18s' Blinks are never listed
    assert a in items(client, riya, "jayanagar, bengaluru urban")                 # the name, in any case
    with SessionLocal() as db: db.add(M.Edge(user_id="usr_riya", kind="block", target="u1")); db.commit()
    assert a not in items(client, riya)                                           # a block hides it

def test_numbers_are_not_a_place(client, admin, riya):
    cfg(client, admin, {"features": {"placeBlinks": True}})
    assert client.get("/sparks/place", headers=riya, params={"name": "12.97, 77.59"}).status_code == 400
