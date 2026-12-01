"""A number proved on a sign-up that nobody finishes is freed after 7 days for whoever proves it again (vibeloop1). A finished account's never."""
import threading
import pytest
from app import models as M, auth_otp
from app.db import SessionLocal
from tests.test_signup_proof import HIM, ME, register, users, verify

PH, V2 = "9876543211", "owner2@example.com"
def held(days, verified=False):
    """A stranger's unfinished sign-up that proved PH, made `days` ago."""
    r = register(client_, HIM, phone=PH); uid = next(iter(users())); verify(client_, HIM, phoneCode=r["phone"]["demoCode"], ticket=r["signupTicket"])
    with SessionLocal() as db:
        u = db.get(M.User, uid); u.created_at = M.now_ms() - days * 86_400_000; u.verified = verified
        for r in db.query(M.OtpRequest).filter_by(user_id=uid, purpose="reg_phone"):
            if r.used_at: r.used_at = M.now_ms() - days * 86_400_000
        db.commit()
    return uid
client_ = None
@pytest.fixture(autouse=True)
def _c(client):
    global client_; client_ = client
def phone_of(uid):
    with SessionLocal() as db: u = db.get(M.User, uid); return u.phone, u.phone_verified
def take(email=V2):
    r = register(client_, ME, email=email, phone=PH); return verify(client_, ME, email=email, emailCode=r["email"]["demoCode"], phoneCode=r["phone"]["demoCode"])

def test_before_seven_days_it_stays():
    old = held(6)
    from tests.test_signup_proof import post
    r = post(client_, "/auth/register", ME, birthDate="1995-01-01", handle="newone1", name="N", email=V2, phone=PH); assert r.status_code == 409 and phone_of(old)[1] is True
def test_after_seven_days_it_goes_to_who_proves_it():
    old = held(8); x = take(); assert x.status_code == 200, x.text
    assert phone_of(old) == (None, False)
    with SessionLocal() as db: assert db.query(M.Audit).filter_by(action="auth.phone_freed").count() == 1
def test_a_finished_ones_number_never_goes():
    old = held(30, verified=True)
    from tests.test_signup_proof import post
    assert post(client_, "/auth/register", ME, birthDate="1995-01-01", handle="newone2", name="N", email=V2, phone=PH).status_code == 409 and phone_of(old) == ("+91" + PH, True)
def test_finished_meanwhile_counts():
    """Read again under its lock: finished after the first look, it keeps the number."""
    old = held(8)
    with SessionLocal() as db: db.get(M.User, old).verified = True; db.commit()
    with SessionLocal() as db: assert auth_otp.free_phone_from_pending(db, "+91" + PH) is False
def test_asking_for_a_code_takes_nothing():
    old = held(8)
    with SessionLocal() as db: assert auth_otp.free_phone_from_pending(db, "+91" + PH, take=False) is True; db.commit()
    assert phone_of(old) == ("+91" + PH, True)
@pytest.mark.skipif(not __import__("os").environ.get("DATABASE_URL", "").startswith("postgresql"), reason="row locks: Postgres only")
def test_two_at_once_one_gets_it():
    old = held(8); out = []; gate = threading.Barrier(2)
    def go(i):
        with SessionLocal() as db:
            gate.wait(10)
            try: ok = auth_otp.free_phone_from_pending(db, "+91" + PH)
            except Exception: ok = False
            out.append(ok); db.commit()
    ts = [threading.Thread(target=go, args=(i,)) for i in range(2)]; [t.start() for t in ts]; [t.join(30) for t in ts]
    assert sorted(out) == [True, True] and phone_of(old) == (None, False)      # the second finds it free already: nothing twice
    with SessionLocal() as db: assert db.query(M.Audit).filter_by(action="auth.phone_freed").count() == 1

def test_register_takes_it_after_its_rate_limit_with_its_own_words():
    old = held(8)
    from tests.test_signup_proof import post
    r = post(client_, "/auth/register", ME, birthDate="1995-01-01", handle="newone3", name="N", email=V2, phone=PH); assert r.status_code == 200, r.text
    assert phone_of(old) == (None, False)
    with SessionLocal() as db: assert db.query(M.Audit).filter_by(action="auth.phone_freed").one().detail.endswith("not yet proved")
def test_a_refused_register_takes_nothing(monkeypatch):
    from fastapi import HTTPException
    from app import routes_identity as RI
    old = held(8)
    def no(*a, **k): raise HTTPException(429, "slow down")
    monkeypatch.setattr(RI, "enforce", no)
    from tests.test_signup_proof import post
    assert post(client_, "/auth/register", ME, birthDate="1995-01-01", handle="newone4", name="N", email=V2, phone=PH).status_code == 429 and phone_of(old) == ("+91" + PH, True)

def test_made_long_ago_but_proved_today_stays():      # vibeloop3's P1
    old = held(0)
    with SessionLocal() as db: db.get(M.User, old).created_at = M.now_ms() - 30 * 86_400_000; db.commit()
    from tests.test_signup_proof import post
    assert post(client_, "/auth/register", ME, birthDate="1995-01-01", handle="newone5", name="N", email=V2, phone=PH).status_code == 409 and phone_of(old)[1] is True
def test_a_number_that_moved_away_is_free():      # P3
    old = held(30, verified=True)
    with SessionLocal() as db: u = db.get(M.User, old); probe = u.phone; u.phone = "+919876500001"; db.commit()
    with SessionLocal() as db: assert auth_otp.free_phone_from_pending(db, probe) is True
