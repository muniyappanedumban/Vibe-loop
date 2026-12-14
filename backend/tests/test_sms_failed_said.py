"""14 Dec: a failed SMS used to be only logged, so the person read "sent" and waited. Now it is said, the same for a number with and without an account."""
import logging, pytest
from fastapi import HTTPException
from app import auth_otp, models as M, user_app
from app.cache import cache
from app.db import SessionLocal

def _issue(db, u, phone="+919800000001"):
    return auth_otp.issue(db, u, channel="sms", purpose="login", target=phone, identifier=phone, ip="10.9.8.7")

def test_failed_sms_is_said_and_the_same_for_unknown_numbers(client, riya, monkeypatch, caplog):
    cache.clear(); monkeypatch.setattr("app.config.DEMO_OTP", False); res = {"v": False}
    monkeypatch.setattr(auth_otp, "deliver", lambda db, ch, *a, **k: (auth_otp._sms_health(res["v"]), res["v"])[1])
    with SessionLocal() as db:
        u = db.query(M.User).first(); assert u is not None
        with pytest.raises(HTTPException) as e: _issue(db, u)
        assert e.value.status_code == 503 and e.value.detail == auth_otp.SMS_FAIL and "account" not in e.value.detail
        with pytest.raises(HTTPException) as e2: _issue(db, None, "+919800000002")          # no account: the same words while SMS is failing
        assert (e2.value.status_code, e2.value.detail) == (503, auth_otp.SMS_FAIL)
        res["v"] = True; assert _issue(db, u, "+919800000003")["sent"] is True              # one that goes out clears the mark
        assert _issue(db, None, "+919800000004")["sent"] is True
    cache.clear()
    with caplog.at_level(logging.ERROR, logger="vibeloop.otp"):
        for _ in range(auth_otp.FAIL_ALERT + 2): auth_otp._sms_health(False)
    assert sum("sign-in SMS is failing" in r.message for r in caplog.records) == 1          # staff are told once, not per SMS
    cache.clear()

def test_day_total_starts_at_3000_warns_at_80_and_says_so_when_used_up(client, monkeypatch, caplog):
    assert next(s for s in user_app.SETTINGS if s["path"] == "limits.smsPerDayTotal")["default"] == 3000
    from app.ratelimit import limiter
    cache.clear(); limiter.reset(); monkeypatch.setattr(user_app, "setting", lambda db, path, *a, **k: 5 if path == "limits.smsPerDayTotal" else None)
    with caplog.at_level(logging.ERROR, logger="vibeloop.otp"):
        for _ in range(5): auth_otp.sms_total(None)
        assert sum("80%" in r.getMessage() for r in caplog.records) == 1
        with pytest.raises(HTTPException) as e: auth_otp.sms_total(None)
    assert e.value.status_code == 429 and e.value.detail == auth_otp.SMS_DAY_FULL
    cache.clear(); limiter.reset()
