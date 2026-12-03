"""Many people share one network address (Indian mobile networks): its limits are its own, and the ones per account stay as they were."""
import pytest
from fastapi import HTTPException
from app import ratelimit as RL

@pytest.fixture(autouse=True)
def clean(): RL.limiter.reset(); yield; RL.limiter.reset()

def refused(f) -> bool:
    try: f(); return False
    except HTTPException as e: assert e.status_code == 429 and int(e.headers["Retry-After"]) > 0; return True

@pytest.mark.parametrize("bucket", sorted(RL.NET_LIMITS))
def test_one_person_is_limited_as_before_and_others_on_the_address_are_not(bucket):
    n = RL.LIMITS[bucket]; assert RL.NET_LIMITS[bucket] >= 10 * n
    assert [refused(lambda: RL.enforce(bucket, "one", ip="203.0.113.5")) for _ in range(n + 1)] == [False] * n + [True]
    assert not any(refused(lambda: RL.enforce(bucket, f"p{i}", ip="203.0.113.5")) for i in range(3 * n))

def test_an_address_still_has_an_end(monkeypatch):
    monkeypatch.setitem(RL.NET_LIMITS, "login", 4)
    assert [refused(lambda: RL.enforce("login", f"p{i}", ip="203.0.113.5")) for i in range(5)] == [False] * 4 + [True]
    assert not refused(lambda: RL.enforce("login", "x", ip="203.0.113.6"))

def test_an_account_name_never_counts_as_an_address(monkeypatch):
    monkeypatch.setitem(RL.NET_LIMITS, "login", 2)
    for _ in range(5): RL.enforce("login", "203.0.113.5")
    assert not refused(lambda: RL.enforce("login", "x", ip="203.0.113.5"))

def test_ipv6_counts_by_its_64(monkeypatch):
    assert RL.net("2001:db8:1:2:aaaa::1") == RL.net("2001:db8:1:2::ffff") != RL.net("2001:db8:1:3::1")
    assert RL.net("::ffff:203.0.113.5") == "203.0.113.5" == RL.net("203.0.113.5") and RL.net("pow:203.0.113.5") == "pow:203.0.113.5"

def test_sent_codes_a_day_sms_and_mail_apart(monkeypatch):
    monkeypatch.setitem(RL.NET_DAILY, "otp_send_sms", 1)
    RL.enforce_daily("otp_send_sms", ip="203.0.113.5"); assert refused(lambda: RL.enforce_daily("otp_send_sms", ip="203.0.113.5"))
    RL.enforce_daily("otp_send_email", ip="203.0.113.5")

def test_renewing_does_not_use_up_sign_ins():
    for i in range(400): RL.enforce("refresh", f"u{i}", ip="203.0.113.5")
    RL.enforce("login", "x", ip="203.0.113.5")
