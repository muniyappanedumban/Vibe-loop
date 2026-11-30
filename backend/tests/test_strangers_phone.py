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
