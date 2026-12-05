"""No live SMS spending outside production: MSG91 sends nothing on staging/dev unless SMS_ON_STAGING=1, even with the plug enabled.
Production with no daily SMS total gets a warning at start; the value is never changed."""
import logging
import pytest
from app import auth_otp, config, connect
from app import routes_integrations
from app.providers import smtp


@pytest.fixture()
def tried(monkeypatch):
    got = []
    monkeypatch.setattr(routes_integrations, "get_config", lambda db, name: {"enabled": True} if name == "msg91" else None)
    monkeypatch.setattr(smtp, "config", lambda db: None)
    monkeypatch.setattr(connect, "run", lambda db, cap, purpose, attempt: got.append(sorted(attempt)) or {"ok": True})
    return got


def test_not_prod_sends_no_sms(tried, monkeypatch, caplog):
    monkeypatch.setattr(config, "IS_PROD", False); monkeypatch.delenv("SMS_ON_STAGING", raising=False)
    with caplog.at_level(logging.WARNING): auth_otp.deliver(None, "sms", "+919800000000", "A", "123456")
    assert tried == [] and "sms skipped (non-prod)" in caplog.text


def test_staging_may_send_when_asked(tried, monkeypatch):
    monkeypatch.setattr(config, "IS_PROD", False); monkeypatch.setenv("SMS_ON_STAGING", "1")
    auth_otp.deliver(None, "sms", "+919800000000", "A", "123456"); assert tried == [["msg91"]]


def test_production_sends(tried, monkeypatch):
    monkeypatch.setattr(config, "IS_PROD", True); monkeypatch.delenv("SMS_ON_STAGING", raising=False)
    auth_otp.deliver(None, "sms", "+919800000000", "A", "123456"); assert tried == [["msg91"]]


@pytest.mark.parametrize("cap,warned", [(0, True), (500, False)])
def test_production_without_a_daily_sms_total_warns(monkeypatch, caplog, cap, warned):
    import app.user_app as UA
    monkeypatch.setattr(config, "IS_PROD", True); monkeypatch.setattr(UA, "setting", lambda db, key, u=None: cap)
    with caplog.at_level(logging.WARNING): auth_otp.warn_no_sms_cap(None)
    assert ("no daily cap on sign-in SMS" in caplog.text) is warned


def test_every_paid_send_is_guarded():
    """Every place that sends through MSG91 asks paid_send_ok first (vibeloop3's read found the guardian code as a second door)."""
    import pathlib, re
    root = pathlib.Path(auth_otp.__file__).parent
    unguarded = [str(p.relative_to(root)) for p in root.rglob("*.py") if p.name != "msg91.py"
                 and re.search(r"msg91\.send_", (t := p.read_text())) and "paid_send_ok" not in t]
    assert unguarded == [], unguarded
