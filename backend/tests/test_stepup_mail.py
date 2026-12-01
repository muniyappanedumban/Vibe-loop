"""A step-up code by mail is offered, sent and taken only for an address that is proved."""
import pytest
from app import models as M, ratelimit, signup_proof as SP, stepup as U
from app.db import SessionLocal
from app.providers import smtp
from tests.test_own_email import UID, inn
from tests.test_signup_proof import made, phone_only

def user():
    db = SessionLocal(); return db, db.get(M.User, UID)
def ask(client, h, **b): ratelimit.limiter.reset(); return client.post("/me/step-up/code", headers=h, json={"scope": "export", **b})

def test_a_phone_only_account_gets_no_mail(client):
    phone_only(client); h = inn(client); db, u = user(); assert U.methods(db, u) == ["sms_code"]; db.close()
    assert ask(client, h, channel="email").status_code == 400 and ask(client, h).status_code == 400
    with SessionLocal() as db: assert db.query(M.OtpRequest).filter_by(user_id=UID, channel="email").count() == 0
def test_it_steps_up_by_sms(client):
    phone_only(client); h = inn(client); c = ask(client, h, channel="sms").json()["demoCode"]; ratelimit.limiter.reset()
    assert client.post("/me/step-up", headers=h, json={"scope": "export", "code": c, "channel": "sms"}).status_code == 200
def test_a_mailed_code_from_before_is_not_taken(client):
    phone_only(client); h = inn(client)
    with SessionLocal() as db: db.get(M.User, UID).email_verified = True; db.commit()
    c = ask(client, h, channel="email").json()["demoCode"]
    with SessionLocal() as db: db.get(M.User, UID).email_verified = False; db.commit()
    ratelimit.limiter.reset(); r = client.post("/me/step-up", headers=h, json={"scope": "export", "code": c, "channel": "email"}); assert r.status_code == 401 and r.json()["code"] == "step_up_wrong"
def test_other_ways_are_untouched(client):
    phone_only(client)
    with SessionLocal() as db: u = db.get(M.User, UID); u.password_hash, u.totp_secret = "hash", "x"; db.commit()
    db, u = user(); assert U.methods(db, u) == ["password", "totp", "sms_code"]; db.close()
def test_given_back_by_staff_gets_none_until_its_code_came_back(client):
    phone_only(client)
    with SessionLocal() as db: u = db.get(M.User, UID); u.phone, u.phone_verified = None, False; db.merge(M.KV(ns=SP.GIVEN_BACK, key=UID, value={})); db.commit()
    db, u = user(); assert U.methods(db, u) == []; u.email_verified = True; assert U.methods(db, u) == ["email_code"]; db.rollback(); db.close()
def test_a_proved_address_as_before(client, riya):
    made(client)
    with SessionLocal() as db: assert "email_code" in U.methods(db, db.query(M.User).filter_by(email="victim@example.com").one()) and "email_code" in U.methods(db, db.get(M.User, "usr_riya"))
@pytest.mark.parametrize("kind,said", [("own_email", True), ("", False), ("nonsense", False)])
def test_the_mail_says_what_its_code_is_for(monkeypatch, kind, said):
    got = []
    class S:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def send_message(self, m): got.append(m.get_content())
    monkeypatch.setattr(smtp, "connect", lambda cfg: S()); assert smtp.send_email_otp({"fromEmail": "a@b.co"}, to="x@y.co", name="N", code="123456", kind=kind)["ok"]
    assert ("give this code to nobody" in got[0]) is said and "123456" in got[0]
