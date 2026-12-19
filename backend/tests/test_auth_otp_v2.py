"""AUTH-OTP v2 (#137): phone-or-email login, sign-up that verifies both, MSG91 SMS provider (mocked), limits, no leaks."""
import pytest
from fastapi import HTTPException
from sqlalchemy import select, update
from app.db import SessionLocal
from app import models as M
from app import auth_otp as AO
from app.providers import msg91

SENT = []


@pytest.fixture(autouse=True)
def _capture(monkeypatch):
    SENT.clear()
    monkeypatch.setattr(AO, "deliver", lambda db, channel, target, name, code: SENT.append((channel, target, code)))
    yield


def signup(client, handle="neha", email="neha@example.com", phone="98765 43210"):
    r = client.post("/auth/register", json={"handle": handle, "name": "Neha", "email": email, "phone": phone, "birthDate": "1998-04-12"})
    assert r.status_code == 200, r.text
    return r.json()


def finish(client, email, r):
    # the same phone that registered: its ticket (V10 a8dac4a0 asks the prover's own details only when nothing says it's this phone's)
    return client.post("/auth/register/verify", json={"email": email, "emailCode": r["email"]["demoCode"], "phoneCode": r["phone"]["demoCode"], "ticket": r["signupTicket"]})


# ---------- detection / normalisation ----------
@pytest.mark.parametrize("raw,out", [
    ("98765 43210", ("phone", "+919876543210")), ("+91 98765-43210", ("phone", "+919876543210")), ("09876543210", ("phone", "+919876543210")),
    ("919876543210", ("phone", "+919876543210")), ("Neha@Example.COM", ("email", "neha@example.com")),
    ("@riya.makes", ("handle", "@riya.makes")), ("riya.makes", ("handle", "riya.makes"))])
def test_detect(raw, out):
    assert AO.detect(raw) == out


@pytest.mark.parametrize("bad", ["12345", "5876543210", "+91 12345 67890", "0000000000", "+44 7700 900123", "+1 415 555 0100", "00447700900123"])   # R44 item 11: India only
def test_detect_rejects_bad_numbers(bad):
    with pytest.raises(HTTPException) as e: AO.detect(bad)
    assert e.value.status_code == 400


def test_mask_phone():
    assert AO.mask_phone("+919876543210") == "+91 98•••••210"


# ---------- sign-up needs BOTH ----------
def test_register_sends_both_and_needs_both(client):
    r = signup(client)
    assert r["channel"] == "both" and r["phone"]["to"] == "+91 98•••••210" and {c for c, *_ in SENT} == {"email", "sms"}
    one = client.post("/auth/register/verify", json={"email": "neha@example.com", "emailCode": r["email"]["demoCode"], "ticket": r["signupTicket"]}).json()
    assert one == {"done": False, "emailVerified": True, "phoneVerified": False}
    # an email login code can't activate a half-verified sign-up
    assert client.post("/auth/otp/verify", json={"identifier": "neha@example.com", "code": r["email"]["demoCode"]}).status_code in (400, 403)
    done = client.post("/auth/register/verify", json={"email": "neha@example.com", "phoneCode": r["phone"]["demoCode"], "ticket": r["signupTicket"]}).json()
    assert done["done"] and done["token"] and done["needsPhone"] is False
    db = SessionLocal(); u = db.scalar(select(M.User).where(M.User.email == "neha@example.com"))
    assert u.verified and u.email_verified and u.phone_verified and u.phone == "+919876543210"; db.close()


def test_codes_are_hashed_never_stored(client):
    r = signup(client)
    db = SessionLocal()
    rows = db.scalars(select(M.OtpRequest).where(M.OtpRequest.purpose.in_(["reg_email", "reg_phone"]))).all()
    assert rows and all(x.code_hash and r["email"]["demoCode"] not in x.code_hash and r["phone"]["demoCode"] not in x.code_hash for x in rows)
    db.close()


def test_wrong_code_then_lockout(client):
    signup(client)
    for i in range(4):
        assert client.post("/auth/register/verify", json={"email": "neha@example.com", "phoneCode": "000000"}).status_code == 400
    assert client.post("/auth/register/verify", json={"email": "neha@example.com", "phoneCode": "000000"}).status_code == 429


def test_expired_code(client):
    r = signup(client)
    db = SessionLocal(); db.execute(update(M.OtpRequest).where(M.OtpRequest.purpose == "reg_phone").values(expires_at=1)); db.commit(); db.close()
    assert client.post("/auth/register/verify", json={"email": "neha@example.com", "phoneCode": r["phone"]["demoCode"]}).status_code == 400


def test_resend_cooldown_and_new_code_supersedes(client):
    r = signup(client)
    assert client.post("/auth/otp/resend", json={"email": "neha@example.com", "channel": "sms"}).status_code == 429  # 30 s cooldown
    db = SessionLocal(); db.execute(update(M.OtpRequest).where(M.OtpRequest.purpose == "reg_phone").values(expires_at=M.OtpRequest.expires_at - 60_000)); db.commit(); db.close()
    again = client.post("/auth/otp/resend", json={"email": "neha@example.com", "channel": "sms"}).json()
    # 20 Dec: the code before a resend still works until its own end (a late SMS), and only once: the newer one closes with it
    assert client.post("/auth/register/verify", json={"email": "neha@example.com", "phoneCode": r["phone"]["demoCode"], "ticket": r["signupTicket"]}).json()["phoneVerified"] is True
    if r["phone"]["demoCode"] != again["demoCode"]:
        assert client.post("/auth/register/verify", json={"email": "neha@example.com", "phoneCode": again["demoCode"], "ticket": r["signupTicket"]}).status_code in (200, 400)


def test_three_codes_only_last_two_live_and_tries_shared(client):
    finish(client, "neha@example.com", signup(client))
    codes = []
    for _ in range(3):
        codes.append(client.post("/auth/otp/request", json={"identifier": "98765 43210"}).json()["demoCode"])
        db = SessionLocal(); db.execute(update(M.OtpRequest).where(M.OtpRequest.purpose == "login").values(at=M.OtpRequest.at - 60_000, expires_at=M.OtpRequest.expires_at - 60_000)); db.commit(); db.close()
    if len(set(codes)) < 3: return      # the same six digits twice by chance
    assert client.post("/auth/otp/verify", json={"identifier": "+919876543210", "code": codes[0]}).status_code == 400      # the third code back is closed
    for _ in range(1): assert client.post("/auth/otp/verify", json={"identifier": "+919876543210", "code": "000000" if "000000" not in codes else "111111"}).status_code == 400
    assert client.post("/auth/otp/verify", json={"identifier": "+919876543210", "code": codes[1]}).status_code == 200      # the late one still works
    assert client.post("/auth/otp/verify", json={"identifier": "+919876543210", "code": codes[2]}).status_code == 400      # and the newer closed with it


def test_duplicate_phone(client):
    finish(client, "neha@example.com", signup(client))
    r = client.post("/auth/register", json={"handle": "neha2", "name": "N", "email": "other@example.com", "phone": "+91 98765 43210", "birthDate": "1998-04-12"})
    assert r.status_code == 409


def test_pending_signup_does_not_squat_a_number(client):
    signup(client)  # never verified
    r = signup(client, handle="real", email="real@example.com")
    assert finish(client, "real@example.com", r).json()["done"]


def test_email_can_hold_several_accounts(client):
    finish(client, "neha@example.com", signup(client))
    r = signup(client, handle="neha.two", phone="9876500001")
    assert finish(client, "neha@example.com", r).json()["done"]


# ---------- login by phone or email ----------
def test_login_by_phone(client):
    finish(client, "neha@example.com", signup(client)); SENT.clear()
    s = client.post("/auth/otp/request", json={"identifier": "98765 43210"}).json()
    assert s["channel"] == "sms" and s["to"] == "+91 98•••••210" and SENT == [("sms", "+919876543210", s["demoCode"])]
    v = client.post("/auth/otp/verify", json={"identifier": "+919876543210", "code": s["demoCode"]})
    assert v.status_code == 200 and v.json()["token"]


def test_login_by_email_still_works_and_asks_for_phone(client):
    s = client.post("/auth/otp/request", json={"identifier": "riya@vibeloop.app"}).json()
    v = client.post("/auth/otp/verify", json={"identifier": "riya@vibeloop.app", "code": s["demoCode"]}).json()
    assert v["token"] and v["needsPhone"] is True and v["requirePhone"] is False


def test_unknown_phone_no_leak_no_send(client):
    a = client.post("/auth/otp/request", json={"identifier": "9000000001"}).json()
    finish(client, "neha@example.com", signup(client)); SENT.clear()
    b = client.post("/auth/otp/request", json={"identifier": "9876543210"}).json()
    assert set(a) == set(b) and a["sent"] and a["channel"] == "sms"
    assert client.post("/auth/otp/verify", json={"identifier": "9000000001", "code": a["demoCode"]}).status_code == 400
    assert SENT == [("sms", "+919876543210", b["demoCode"])]  # only the real account got a code


def test_unverified_phone_cannot_log_in(client):
    signup(client)  # phone never verified
    SENT.clear(); r = client.post("/auth/otp/request", json={"identifier": "9876543210"}).json()
    assert r["sent"] and SENT == []


def test_rate_limit_per_phone(client):
    codes = [client.post("/auth/otp/request", json={"identifier": "9000000002"}).status_code for _ in range(7)]
    assert codes[:5] == [200] * 5 and 429 in codes[5:]


def test_garbage_identifier(client):
    assert client.post("/auth/otp/request", json={"identifier": "12-34"}).status_code == 400


# ---------- add / change phone ----------
def test_add_phone_for_email_only_member(client, riya):
    s = client.post("/me/phone/start", headers=riya, json={"phone": "9123456780"}).json()
    assert s["channel"] == "sms" and SENT[-1][1] == "+919123456780"
    assert client.post("/me/phone/confirm", headers=riya, json={"code": "000000" if s["demoCode"] != "000000" else "111111"}).status_code == 400
    ok = client.post("/me/phone/confirm", headers=riya, json={"code": s["demoCode"]}).json()
    assert ok == {"phone": "+91 91•••••780", "phoneVerified": True}
    assert client.get("/me/contact", headers=riya).json()["phoneVerified"] is True


def test_cannot_take_someone_elses_verified_number(client, riya):
    finish(client, "neha@example.com", signup(client))
    assert client.post("/me/phone/start", headers=riya, json={"phone": "9876543210"}).status_code == 409


def test_admin_sees_masked_phone_and_flags(client, admin):
    finish(client, "neha@example.com", signup(client))
    db = SessionLocal(); uid = db.scalar(select(M.User.id).where(M.User.email == "neha@example.com")); db.close()
    d = client.get(f"/admin/users/{uid}", headers=admin).json()
    assert d["phone"] == "+91 98•••••210" and d["phoneVerified"] and d["emailVerified"]


# ---------- MSG91 provider (HTTP mocked) ----------
class _R:
    def __init__(self, code=200, body=None): self.status_code, self._b, self.text = code, body or {"type": "success"}, ""
    def json(self): return self._b


def test_msg91_sms_request_shape(monkeypatch):
    seen = {}
    def fake_post(url, params=None, headers=None, json=None, timeout=None):
        seen.update(url=url, params=params, headers=headers); return _R()
    monkeypatch.setattr(msg91.httpx, "post", fake_post)
    r = msg91.send_sms_otp({"authKey": "k", "smsTemplateId": "tpl"}, phone="+919876543210", code="123456")
    assert r["ok"] and seen["url"].endswith("/api/v5/otp") and seen["params"]["mobile"] == "919876543210"
    assert seen["params"]["template_id"] == "tpl" and seen["params"]["otp"] == "123456" and seen["headers"]["authkey"] == "k"


def test_msg91_sms_error_body(monkeypatch):
    monkeypatch.setattr(msg91.httpx, "post", lambda *a, **k: _R(200, {"type": "error", "message": "bad template"}))
    assert not msg91.send_sms_otp({"authKey": "k", "smsTemplateId": "tpl"}, phone="+919876543210", code="1")["ok"]


def test_msg91_email_uses_new_fields_and_old_fallback():
    assert msg91.email_template({"templateId": "old"}) == "old" and msg91.email_template({"emailTemplateId": "new", "templateId": "old"}) == "new"
    assert not msg91.fully_configured({"authKey": "k", "templateId": "t", "sender": "a@b.c"})  # no SMS template yet
    assert msg91.fully_configured({"authKey": "k", "emailTemplateId": "t", "emailSender": "a@b.c", "smsTemplateId": "s"})


def test_an_open_session_alone_cannot_put_a_phone_on_the_account(client, riya):
    """A number signs in by SMS: a token alone must not be enough to add one, and the person is told of every new number."""
    from app import ratelimit, seed
    from app.routes_recovery import payout_cooldown
    from tests.test_stepup import stale
    old = stale(riya); start = lambda h, p="9123456780": client.post("/me/phone/start", headers=h, json={"phone": p})  # noqa: E731
    r = start(old); assert r.status_code == 401 and r.json()["detail"]["code"] == "step_up_required" and r.json()["detail"]["scope"] == "phone_change" and not SENT
    tok = lambda scope: client.post("/me/step-up", headers=old, json={"scope": scope, "password": seed.DEMO_PASSWORD}).json()["stepUpToken"]  # noqa: E731
    assert start({**old, "X-Step-Up": tok("export")}).status_code == 401      # a confirmation for something else
    h = {**old, "X-Step-Up": tok("phone_change")}
    assert client.post("/me/phone/confirm", headers=old, json={"code": start(h).json()["demoCode"]}).status_code == 200
    with SessionLocal() as db:      # added, not changed
        assert not payout_cooldown(db, "usr_riya") and "Payouts" not in db.query(M.Notice).filter_by(user_id="usr_riya", title="A phone number was added").one().body
    ratelimit.limiter.reset()
    with SessionLocal() as db: db.execute(update(M.OtpRequest).values(expires_at=M.OtpRequest.expires_at - 60_000)); db.commit()
    assert client.post("/me/phone/confirm", headers=old, json={"code": start(h, "9123456781").json()["demoCode"]}).status_code == 200
    with SessionLocal() as db: assert payout_cooldown(db, "usr_riya") and db.query(M.Notice).filter_by(user_id="usr_riya", title="Your phone number changed").count() == 1


def test_require_phone_can_be_saved_and_is_asked_at_sign_in(client, admin):
    """It was auth.requirePhone: the config has no "auth" group, so the admin could never switch it on. Now access.requirePhone."""
    from tests.test_trust_safety import cfg
    from app.cache import cache
    from app import user_app as UA
    assert "auth.requirePhone" not in UA.BY_PATH and UA.BY_PATH["access.requirePhone"]["default"] is False
    assert client.put("/admin/config/base", json={"auth": {"requirePhone": True}}, headers=admin).status_code == 400      # the old name is still refused
    cfg(client, admin, {"access": {"requirePhone": True}}); cache.clear()
    s = client.post("/auth/otp/request", json={"identifier": "riya@vibeloop.app"}).json()
    v = client.post("/auth/otp/verify", json={"identifier": "riya@vibeloop.app", "code": s["demoCode"]}).json()
    assert v["needsPhone"] is True and v["requirePhone"] is True
    cfg(client, admin, {"access": {"requirePhone": False}}); cache.clear()
