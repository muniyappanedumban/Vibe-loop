"""A stranger signs up with the owner's address and the stranger's own phone and proves only the phone. Whoever then proves the address must not finish that sign-up: the stranger's phone
would sign in to it (SMS). vibeloop2's A2."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.test_signup_proof import HIM, ME, V, code, enter, post, register, users, verify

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
@pytest.mark.parametrize("by", ["google", "code"])
def test_the_strangers_phone_opens_nothing_the_owner_uses(client, monkeypatch, by, his, mine):
    """The whole way: the owner proves the address, then the stranger asks for an SMS code. Whatever the owner got, the stranger gets no sign-in. (The code case is only open where neither
    has an id.)"""
    uid = begun(client, his); google_on(monkeypatch)
    r = post(client, "/auth/google", mine, idToken="x" * 30) if by == "google" else enter(client, code(client, V, mine), V, mine)
    got = (r.json().get("user") or {}).get("id"); x = by_sms(client, his)
    assert "token" not in x.json(), f"the stranger is signed in to {x.json()['user']['id']}; the owner had {got}; the sign-up was {uid}"
