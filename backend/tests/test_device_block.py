"""R132 screen 62: a block can reach the devices of the account; lifting the block opens them again."""
import pytest
from app import device_block as D, models as M, seed
from app.config_resolver import BASE
from app.db import SessionLocal
P = "/admin/safety/accounts/u1/action"


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "deviceBlock", True); cache.clear()

def used(uid, did):
    with SessionLocal() as db: db.add(M.AuthSession(user_id=uid, device_id=did)); db.commit()

def may(uid, did):
    from fastapi import HTTPException
    with SessionLocal() as db:
        try: D.refuse(db, db.get(M.User, uid), did); return True
        except HTTPException as e: assert e.status_code == 403; return False

def give(client, admin, **kw): return client.post(P, headers=admin, json={"action": "block", "reason": "Threats to people", "devices": True, **kw})

def test_off_and_wrong_choices(client, admin, monkeypatch):
    assert give(client, admin, action="suspend").status_code == 400
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "deviceBlock", False); cache.clear()
    assert give(client, admin).status_code == 403 and client.get("/admin/safety/rules", headers=admin).json()["deviceBlock"] is False

def test_the_devices_close_and_open_with_the_block(client, admin):
    used("u1", "phone-one"); used("u1", "ua-guessed"); r = give(client, admin); assert r.status_code == 200 and r.json()["devices"] >= 1, r.text
    assert not may("u2", "phone-one") and may("u2", "phone-two") and may("u2", "ua-guessed")      # another account on that phone; a guessed device stops nobody
    with SessionLocal() as db: staff = db.query(M.User).filter(M.User.role == "owner").first().id
    assert may(staff, "phone-one")
    with SessionLocal() as db: u = db.get(M.User, "u1"); u.suspended = False; db.commit()
    assert may("u2", "phone-one")

def test_a_real_sign_in_is_refused_and_an_erased_account_leaves_nothing(client, admin):
    from app.safety_rules import erase
    used("u1", "phone-three"); assert give(client, admin).status_code == 200
    go = lambda pw: client.post("/auth/login", headers={"x-device-id": "phone-three"}, json={"email": "u2@demo.vibeloop.app", "password": pw}).status_code  # noqa: E731
    assert go("wrong") != 403 and go(seed.DEMO_PASSWORD) == 403      # a wrong password says nothing about the device
    with SessionLocal() as db: erase(db, "u1"); db.commit(); assert not [k for k in db.query(M.KV).filter_by(ns=D.NS) if "u1" in k.value["of"]]
    assert go(seed.DEMO_PASSWORD) == 200

def test_the_blocked_person_still_gets_in_to_appeal(client, admin):
    from app import ratelimit
    with SessionLocal() as db: mail = db.get(M.User, "u1").email
    used("u1", "phone-four"); assert give(client, admin).status_code == 200; ratelimit.limiter.reset(); h = {"x-device-id": "phone-four"}
    c = client.post("/auth/otp/request", json={"identifier": mail}, headers=h).json(); r = client.post("/auth/otp/verify", json={"identifier": mail, "code": c["demoCode"]}, headers=h)
    assert r.status_code == 200 and client.get("/me", headers={"Authorization": f"Bearer {r.json()['token']}"}).status_code == 403, r.text

def test_somebody_signed_in_there_can_change_their_email(client, admin, riya):
    used("u1", "phone-five"); assert give(client, admin).status_code == 200 and not may("usr_riya", "phone-five"); h = {**riya, "x-device-id": "phone-five"}
    c = client.post("/me/email/change/start", headers=h, json={"newEmail": "riya.five@example.com"}).json()["demoCodes"]
    assert client.post("/me/email/change/confirm", headers=h, json={"currentCode": c["current"], "newCode": c["new"]}).status_code == 200

def test_a_later_suspension_is_another_one(client, admin):
    used("u1", "phone-six"); assert give(client, admin).status_code == 200 and not may("u2", "phone-six")
    for on in (False, True):
        r = client.post("/admin/users/suspend", headers=admin, json={"ids": ["u1"], "suspended": on, "reason": "a second look"}); assert r.status_code == 200, r.text
    assert may("u2", "phone-six")
