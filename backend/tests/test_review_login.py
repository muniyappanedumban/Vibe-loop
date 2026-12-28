"""28 Dec: store reviewers sign in with the admin's auth.reviewPhone + auth.reviewCode: no SMS goes out and the fixed code works; everybody else is unchanged."""
from app import auth_otp, models as M, user_app
from app.cache import cache
from app.db import SessionLocal

REVIEW = "+919800000077"

def _settings(db, path, *a, **k):
    return {"auth.reviewPhone": "98000 00077", "auth.reviewCode": "246810"}.get(path)

def test_reviewer_number_gets_no_sms_and_the_fixed_code_works(client, riya, monkeypatch):
    cache.clear(); monkeypatch.setattr("app.config.DEMO_OTP", False); monkeypatch.setattr(user_app, "setting", _settings)
    sent = []
    monkeypatch.setattr(auth_otp, "deliver", lambda db, ch, to, *a, **k: sent.append(to) or True)
    with SessionLocal() as db:
        u = db.query(M.User).first(); assert u is not None
        out = auth_otp.issue(db, u, channel="sms", purpose="login", target=REVIEW, identifier=REVIEW, ip="10.9.8.7")
        assert out["sent"] is True and "demoCode" not in out and sent == []                      # nothing went out for the reviewer's number
        assert auth_otp.check(db, u, purpose="login", channel="sms", code="246810", ip="10.9.8.7")   # the fixed code opens it
        auth_otp.issue(db, u, channel="sms", purpose="login", target="+919800000078", identifier="+919800000078", ip="10.9.8.7")
        assert sent == ["+919800000078"]                                                           # anybody else still gets a real SMS
    cache.clear()

def test_off_when_the_admin_leaves_it_empty(client, monkeypatch):
    monkeypatch.setattr(user_app, "setting", lambda db, path, *a, **k: None)
    with SessionLocal() as db:
        assert auth_otp.review_login(db, REVIEW) is None
    monkeypatch.setattr(user_app, "setting", lambda db, path, *a, **k: {"auth.reviewPhone": "9800000077", "auth.reviewCode": "12"}.get(path))
    with SessionLocal() as db:
        assert auth_otp.review_login(db, REVIEW) is None          # a code that is not six digits is ignored
        assert auth_otp.review_login(db, "+919800000078") is None   # another number
