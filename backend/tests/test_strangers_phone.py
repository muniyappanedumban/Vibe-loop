"""A stranger signs up with the owner's address and the stranger's own phone and proves only the phone. Whoever then proves the address must not finish that sign-up: the stranger's phone
would sign in to it (SMS). vibeloop2's A2."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.test_signup_proof import HIM, ME, PW, V, code, enter, made, post, register, users, verify

PHONE = "9876543211"
def google_on(mp):
    from app import google_signin as G, routes_integrations as RI
    mp.setattr(G, "verify", lambda t, ids: {"email": V, "sub": "123456789", "iat": 1}); mp.setattr(RI, "get_config", lambda db, k: {"enabled": True, "clientIds": "c"})
def begun(client, dev):
    """Only the phone is proved, with the ticket where the client sends no id."""
    r = register(client, dev, phone=PHONE); uid = next(iter(users())); x = verify(client, dev, phoneCode=r["phone"]["demoCode"], ticket=r["signupTicket"])
    assert x.json() == {"done": False, "emailVerified": False, "phoneVerified": True}, x.text; return uid
def by_sms(client, dev):
    with SessionLocal() as db:
        for r in db.query(M.OtpRequest): r.expires_at -= 60_000
        db.commit()
    return enter(client, code(client, PHONE, dev), PHONE, dev)

@pytest.mark.parametrize("his,mine", [(HIM, ME), (HIM, {}), ({}, ME), ({}, {})], ids=["two phones", "owner without id", "stranger without id", "neither has one"])
def test_google_doesnt_finish_a_strangers_sign_up(client, monkeypatch, his, mine):      # *
    uid = begun(client, his); google_on(monkeypatch); r = post(client, "/auth/google", mine, idToken="x" * 30)
    assert r.status_code == 404 and r.json()["needsSignup"] is True and users()[uid] == (False, False, True)
    r = by_sms(client, his); assert r.status_code == 403 and "token" not in r.text
    own = made(client)["user"]["id"]; assert own != uid and post(client, "/auth/google", idToken="x" * 30).json()["user"]["id"] == own and users()[uid] == (False, False, True)
def test_google_doesnt_finish_one_without_a_phone_either(client, monkeypatch):
    """No way in for the stranger, but the @ID, the name and the date of birth are the stranger's."""
    register(client, HIM); google_on(monkeypatch); assert post(client, "/auth/google", idToken="x" * 30).status_code == 404 and set(users().values()) == {(False, False, False)}
@pytest.mark.parametrize("dev", [HIM, {}], ids=["another phone", "no id"])
def test_nor_one_with_a_password(client, monkeypatch, dev):
    s = post(client, "/auth/signup", dev, email=V, password=PW, name="S", handle="stranger1").json(); google_on(monkeypatch)
    for mine in (ME, {}): assert post(client, "/auth/google", mine, idToken="x" * 30).status_code == 404 and users()[s["user"]["id"]] == (False, False, False)
@pytest.mark.parametrize("his,mine", [(HIM, ME), (HIM, {}), ({}, ME), ({}, {})], ids=["two phones", "owner without id", "stranger without id", "neither has one"])
def test_the_addresss_code_doesnt_finish_it(client, his, mine):      # * only where neither has an id
    uid = begun(client, his); r = enter(client, code(client, V, mine), V, mine); assert r.status_code == 400 and "token" not in r.text and users()[uid] == (False, False, True)
    r = by_sms(client, his); assert r.status_code == 403 and "token" not in r.text
@pytest.mark.parametrize("by", ["google", "code"])
def test_ones_own_is_finished_and_keeps_its_phone(client, monkeypatch, by):
    uid = begun(client, ME); google_on(monkeypatch)
    r = post(client, "/auth/google", idToken="x" * 30) if by == "google" else enter(client, code(client)); assert r.status_code == 200 and r.json()["user"]["id"] == uid and users()[uid] == (True, True, True)
def test_its_ticket_is_as_good_as_its_phone(client):
    r = register(client, {}, phone=PHONE); t = r["signupTicket"]; assert verify(client, {}, phoneCode=r["phone"]["demoCode"], ticket=t).json()["phoneVerified"] is True
    x = post(client, "/auth/otp/verify", {}, identifier=V, code=code(client, V, {}), ticket=t); assert x.status_code == 200 and "token" in x.json(), x.text

# ---- a stranger's date, name and @ID (vibeloop1's decision 1) ----
def details(r): return r.status_code == 409 and r.json()["detail"]["code"] == "own_details" and "token" not in r.text
def row(uid):
    with SessionLocal() as db: u = db.get(M.User, uid); return u.handle, u.name, (u.profile or {}).get("birthDate"), u.verified, db.query(M.OtpRequest).filter(M.OtpRequest.user_id == uid, M.OtpRequest.used_at.isnot(None)).count()
@pytest.mark.parametrize("kind", ["password", "nothing"])
def test_who_proves_the_address_gives_their_own(client, kind):
    from datetime import date
    if kind == "password": uid = post(client, "/auth/signup", HIM, email=V, password=PW, name="S", handle="stranger1").json()["user"]["id"]
    else: register(client, {}); uid = next(iter(users()))
    with SessionLocal() as db: u = db.get(M.User, uid); u.profile = {**(u.profile or {}), "birthDate": "1990-01-01"}; db.commit()
    mine = {} if kind == "nothing" else ME; c = code(client, V, mine); was = row(uid)
    assert details(enter(client, c, V, mine)) and row(uid) == was      # nothing used up
    young = f"{date.today().year - 16}-01-01"
    r = post(client, "/auth/otp/verify", mine, identifier=V, code=c, birthDate=young, name="Me", handle="mine.own"); assert r.status_code == 403 and row(uid) == was
    r = post(client, "/auth/otp/verify", mine, identifier=V, code=c, birthDate="1999-02-03", name="Me", handle="vibeloop.staff"); assert r.status_code in (400, 409) and row(uid) == was
    r = post(client, "/auth/otp/verify", mine, identifier=V, code=c, birthDate="1999-02-03", name="Me", handle="mine.own"); assert r.status_code == 200 and "token" in r.json(), r.text
    h, name, born, done, _ = row(uid); assert (h, name, born, done) == ("@mine.own", "Me", "1999-02-03", True)
def test_ones_own_sign_up_isnt_asked(client):
    r = register(client, ME); x = enter(client, r["demoCode"]); assert x.status_code == 200 and "token" in x.json()

# ---- D1: a sign-up somebody already used isn't finished for anybody else ----
def _used_by(kind, uid):
    with SessionLocal() as db:
        if kind == "post": db.add(M.Post(author_id=uid, text="mine", kind="thought"))
        elif kind == "follow": db.add(M.Edge(user_id=uid, kind="follow", target="usr_riya"))
        elif kind == "friend": db.add(M.Friend(user_id="usr_riya", friend_id=uid))
        elif kind == "upload": db.add(M.MediaFile(id="mfused1", owner_id=uid, kind="image", mime="image/jpeg", name="x.jpg", size=1))
        elif kind == "chat": db.add(M.Conv(members=["usr_riya", uid], created_by="usr_riya", state={}))
        elif kind == "bio": db.get(M.User, uid).bio = "hello"
        elif kind == "reaction": db.add(M.PostReaction(user_id=uid, post_id=db.query(M.Post.id).first()[0], key="like"))
        elif kind == "friend request": db.add(M.FriendRequest(from_id=uid, to_id="usr_riya"))
        db.commit()
@pytest.mark.parametrize("kind", ["post", "follow", "friend", "upload", "chat", "bio", "reaction", "friend request"])
def test_a_used_sign_up_isnt_finished_for_the_owner(client, kind):
    uid = post(client, "/auth/signup", HIM, email=V, password=PW, name="S", handle="stranger1").json()["user"]["id"]
    _used_by(kind, uid)
    c = code(client); was = row(uid)
    for body in ({}, {"birthDate": "1999-02-03", "name": "Me", "handle": "mine.own"}):
        r = post(client, "/auth/otp/verify", ME, identifier=V, code=c, **body); assert details(r) and r.json()["detail"].get("newSignUp") is True and row(uid) == was, (kind, r.text)
def test_its_own_id_is_still_asked_for_format_and_reserved(client):
    uid = post(client, "/auth/signup", HIM, email=V, password=PW, name="S", handle="stranger1").json()["user"]["id"]; c = code(client)
    with SessionLocal() as db: db.merge(M.KV(ns="reserved", key="stranger1", value={"on": True})); db.commit()
    r = post(client, "/auth/otp/verify", ME, identifier=V, code=c, birthDate="1999-02-03", name="Me", handle="stranger1"); assert r.status_code == 409 and "reserved" in r.text and row(uid)[3] is False

def test_register_verify_asks_too(client):      # vibeloop2: both without an id, by the sign-up's own door
    from datetime import date
    r = register(client, {}, phone=PHONE); uid = next(iter(users())); both = {"emailCode": r["email"]["demoCode"], "phoneCode": r["phone"]["demoCode"]}      # register/verify is the door of a sign-up with a phone
    with SessionLocal() as db: u = db.get(M.User, uid); u.profile = {**(u.profile or {}), "birthDate": f"{date.today().year - 16}-01-01"}; db.commit()
    was = row(uid); x = verify(client, {}, **both); assert details(x) and row(uid) == was
    x = verify(client, {}, **both, birthDate="1999-02-03", name="Me", handle="mine.own"); assert x.status_code == 200, x.text
    assert row(uid)[:4] == ("@mine.own", "Me", "1999-02-03", True)
