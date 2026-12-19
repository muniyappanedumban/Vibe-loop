"""Many people share one network address (Indian mobile networks): its limits are its own, and the ones per account stay as they were."""
import pytest
from fastapi import HTTPException
from app import ratelimit as RL

@pytest.fixture(autouse=True)
def clean(): RL.limiter.reset(); yield; RL.limiter.reset()

def refused(f) -> bool:
    try: f(); return False
    except HTTPException as e: assert e.status_code == 429 and int(e.headers["Retry-After"]) > 0; return True

@pytest.mark.parametrize("bucket", sorted(set(RL.NET_LIMITS) & set(RL.LIMITS)))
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
    assert RL.net("::ffff:203.0.113.5") == "203.0.113.5" == RL.net("203.0.113.5")

def test_sent_codes_a_day_sms_and_mail_apart(monkeypatch):
    monkeypatch.setitem(RL.NET_DAILY, "otp_send_sms", 1)
    RL.enforce_daily("otp_send_sms", ip="203.0.113.5"); assert refused(lambda: RL.enforce_daily("otp_send_sms", ip="203.0.113.5"))
    RL.enforce_daily("otp_send_email", ip="203.0.113.5")

def test_renewing_does_not_use_up_sign_ins():
    for i in range(400): RL.enforce("refresh", f"u{i}", ip="203.0.113.5")
    RL.enforce("login", "x", ip="203.0.113.5")

def test_every_spelling_of_one_account_is_one_count(client):
    """vibeloop5: the address's own limit is high now, so "@riya" and "@@riya" must not be two accounts."""
    n = RL.LIMITS["login"]; got = [client.post("/auth/login", json={"email": "@" * (i + 1) + "riya", "password": "not-the-password"}).status_code for i in range(n + 1)]
    assert got == [401] * n + [429]
    n = RL.LIMITS["otp_request"]; got = [client.post("/auth/device-approve", json={"handle": "@" * i + "nobody_here"}).status_code for i in range(n + 1)]
    assert got == [200] * n + [429]

def test_one_number_is_one_count_however_it_is_typed():
    from app.auth_otp import one_name
    assert {one_name(x) for x in ("98765 43210", "+91 98765-43210", "09876543210", "9876543210")} == {"+919876543210"}
    assert one_name("riya") == one_name("@Riya") == "@riya" and one_name("A@B.in ") == "a@b.in" and one_name("12") == "12"

def test_a_number_gets_no_more_codes_through_several_sign_ups(client):
    from app.auth_otp import issue
    from app.db import SessionLocal
    n = RL.LIMITS["otp_request"]
    with SessionLocal() as db:
        go = lambda i: issue(db, None, channel="sms", purpose="login", target="+919876500001", identifier=f"p{i}@example.com", ip="203.0.113.5")
        assert [refused(lambda: go(i)) for i in range(n + 1)] == [False] * n + [True]

def test_address_only_limits_count_ipv6_by_its_64():
    for b in ("recovery", "pow", "password"):
        assert [refused(lambda: RL.enforce(b, ip=f"2001:db8:1:2::{i + 1:x}")) for i in range(RL.NET_LIMITS[b] + 1)][-1]

def test_sms_codes_are_counted_per_number_not_per_network(monkeypatch):
    """Owner 19 Dec: thousands of people share one carrier address; each phone number has its own day's codes."""
    monkeypatch.setitem(RL.DAILY, "otp_send_sms", 2); ip = "198.51.100.77"
    for n in range(30): RL.enforce_daily("otp_send_sms", f"+9198765{n:05d}", ip=ip)      # 30 numbers behind one address: all sent
    one = "+919000000001"; RL.enforce_daily("otp_send_sms", one, ip=ip); RL.enforce_daily("otp_send_sms", one, ip=ip)
    assert refused(lambda: RL.enforce_daily("otp_send_sms", one, ip=ip)) and RL.NET_DAILY["otp_send_sms"] >= 10_000
