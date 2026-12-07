"""What a stranger can learn or take at the door (reading of sign-in and sessions)."""
import pytest
from app import models as M, auth_otp, ratelimit, seed, security
from app.db import SessionLocal
from tests.test_fresh_signin import bearer, enter, stale
from tests.test_trust_safety import cfg

def test_turning_on_two_factor_asks_who_it_is(client):
    old = stale(client, "riya@vibeloop.app"); r = client.post("/me/2fa/setup", headers=old)
    assert r.status_code == 401 and r.json()["detail"]["code"] == "step_up_required" and r.json()["detail"]["scope"] == "two_factor"
    other = client.post("/me/step-up", headers=old, json={"scope": "export", "password": seed.DEMO_PASSWORD}).json()["stepUpToken"]
    assert client.post("/me/2fa/setup", headers={**old, "X-Step-Up": other}).status_code == 401
    tok = client.post("/me/step-up", headers=old, json={"scope": "two_factor", "password": seed.DEMO_PASSWORD}).json()["stepUpToken"]
    assert client.post("/me/2fa/setup", headers={**old, "X-Step-Up": tok}).status_code == 200
    assert client.post("/me/2fa/setup", headers=bearer(enter(client)["token"])).status_code == 200

def test_numbers_cant_be_tried_without_end_at_sign_up(client):
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.phone, u.phone_verified = "+919812345678", True; db.commit()
    got = [client.post("/auth/register", json={"handle": f"tryer{i}x", "name": "T", "email": f"tryer{i}@example.com", "birthDate": "1990-01-01", "phone": "9812345678"}).status_code for i in range(7)]
    assert got[0] == 409 and got[-1] == 429

def test_numbers_cant_be_tried_without_end_when_signed_in(client):
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.phone, u.phone_verified = "+919812345678", True; db.commit()
    h = bearer(enter(client, "admin@vibeloop.app")["token"]); n = ratelimit.LIMITS["otp_request"]
    assert [client.post("/me/phone/start", headers=h, json={"phone": "9812345678"}).status_code for _ in range(n + 1)] == [409] * n + [429]

@pytest.mark.parametrize("known,unknown", [("riya@vibeloop.app", "nobody@example.com"), ("@riya.makes", "@nobodyatall")])
def test_the_wait_between_codes_is_the_same_for_everybody(client, admin, known, unknown):
    cfg(client, admin, {"limits": {"otpResendSec": 60}})
    for who in (known, unknown): assert [client.post("/auth/otp/request", json={"identifier": who}).status_code for _ in range(2)] == [200, 429], who

def test_a_wrong_password_costs_the_same_without_an_account(client, monkeypatch):
    from app import main; seen = []; real = main.verify_password
    monkeypatch.setattr(main, "verify_password", lambda p, h: seen.append((h or "")[:7]) or real(p, h))
    for who in ("riya@vibeloop.app", "nobody@example.com"):
        seen.clear(); assert client.post("/auth/login", json={"email": who, "password": "Wrong-word-77"}).status_code == 401
        assert seen.count("pbkdf2$") == 1, who
    assert not security.verify_password("", security.NO_PASSWORD)

def test_renewing_has_its_own_limit(client):
    p = enter(client); ratelimit.limiter.reset()
    for _ in range(ratelimit.LIMITS["login"] + 2): r = client.post("/auth/refresh", json={"refreshToken": p["refreshToken"]}); assert r.status_code == 200; p = r.json()
    assert enter(client)["token"]      # and it uses up nobody's sign-in

def test_the_codes_of_an_email_change_go_out_like_every_other(client, monkeypatch):
    sent = []; monkeypatch.setattr(auth_otp, "deliver", lambda db, ch, to, name, code, kind="": sent.append((ch, to)))
    r = client.post("/me/email/change/start", headers=bearer(enter(client)["token"]), json={"newEmail": "riya.new@example.com"}); assert r.status_code == 200, r.text
    assert sent == [("email", "riya@vibeloop.app"), ("email", "riya.new@example.com")]

def test_changing_the_number_signs_the_other_devices_out_adding_one_doesnt(client):
    here, there = enter(client), enter(client); h, o = bearer(here["token"]), bearer(there["token"])
    def put(p):
        ratelimit.limiter.reset()
        with SessionLocal() as db: db.query(M.OtpRequest).update({"expires_at": M.OtpRequest.expires_at - 60_000}); db.commit()
        c = client.post("/me/phone/start", headers=h, json={"phone": p}).json()["demoCode"]; assert client.post("/me/phone/confirm", headers=h, json={"code": c}).status_code == 200
    put("9123456780"); assert client.get("/me", headers=o).status_code == 200
    put("9123456781"); assert client.get("/me", headers=o).status_code == 401 and client.get("/me", headers=h).status_code == 200
    assert client.post("/auth/refresh", json={"refreshToken": there["refreshToken"]}).status_code == 401
    assert client.post("/auth/refresh", json={"refreshToken": here["refreshToken"]}).status_code == 200
